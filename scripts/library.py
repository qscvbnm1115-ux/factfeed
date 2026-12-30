#!/usr/bin/env python3
"""Build data/library.json: timeless knowledge cards (Wikipedia's core topics, random articles, landmark papers).

Run by hand or occasionally; the live app also pulls random Wikipedia articles in the browser, so it never runs dry.
Wikipedia is asked for one page at a time and its Retry-After is honoured.
"""
import hashlib, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import enrich, fetch, money
OUT = Path(__file__).resolve().parent.parent / "data" / "library.json"
UA = "FactFeed/1.0 (personal news reader; python-urllib)"


def wiki(host, **q):
    q = {"format": "json", "formatversion": "2", "action": "query", **q}
    for k in range(8):
        try:
            r = urllib.request.Request(f"https://{host}/w/api.php?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
            time.sleep(0.4)
            return json.loads(urllib.request.urlopen(r, timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            wait = max(int(e.headers.get("Retry-After") or 1), 1) + k * 2
            print(f"  asked to wait {wait}s", file=sys.stderr, flush=True)
            time.sleep(wait)
    raise RuntimeError("Wikipedia kept rate limiting")


def cards(pages, imp, minlen):
    out = []
    for p in pages:
        x = re.sub(r"\s+", " ", p.get("extract") or "").strip()
        x = re.sub(r"（[^（）]{0,160}）|\([^()]{0,160}\)", "", x)   # pronunciations and foreign names slow the reading down
        pts, size = [], 0
        for s in (s.strip() for s in re.split(r"(?<=[。！？])", x)):
            if len(s) > 8 and size < 760:
                pts.append(s)
                size += len(s)
        if len(x) < minlen or not pts or re.search(r"消歧|可以指|可能指", x[:60]):
            continue
        out.append(dict(id=f"w{p['pageid']}", src="wiki", kind="知识", title=p.get("varianttitles", {}).get("zh-cn") or p["title"],
                        points=pts, **({"img": enrich.pic(p["thumbnail"]["source"])} if p.get("thumbnail") else {}),
                        link="https://zh.wikipedia.org/zh-cn/" + urllib.parse.quote(p["title"].replace(" ", "_")), imp=imp))
    return out


EX = dict(prop="extracts|info|pageimages", piprop="thumbnail", pithumbsize=800, pilimit=20, inprop="varianttitles", exintro=1, explaintext=1, exlimit=20, variant="zh-cn")


def linked(page, imp, most, save):
    """Every article a list page links to, as cards, 20 at a time; save() after each step so a stop loses nothing."""
    state = OUT.with_name("library_progress.json")   # where a stopped run left off
    try:
        done = json.loads(state.read_text())
    except Exception:
        done = {}
    if done.get(page) == "all":
        return
    cont, seen = done.get(page) or {}, 0
    while seen < most:
        r = wiki("zh.wikipedia.org", generator="links", titles=page, gplnamespace=0, gpllimit=20, redirects=1, **EX, **cont)
        pages = r.get("query", {}).get("pages", [])
        seen += len(pages)
        total = save(cards(pages, imp, 40))
        print(f"{page}: {seen} links, library {total}", file=sys.stderr, flush=True)
        cont = done[page] = r.get("continue") or "all"
        state.write_text(json.dumps(done))
        if cont == "all":
            break


def papers(n=200):
    """Landmark research: papers cited over 3,000 times, with the opening of their abstracts."""
    out = []
    for seed in range(1, 3):
        u = ("https://api.openalex.org/works?filter=has_abstract:true,cited_by_count:%3E3000,type:article,language:en&sample=100&per-page=100"
             f"&seed={seed}&select=id,doi,title,publication_year,cited_by_count,abstract_inverted_index,primary_topic")
        for w in json.loads(fetch.get(u, 40))["results"]:
            pos = sorted((i, k) for k, v in (w["abstract_inverted_index"] or {}).items() for i in v)
            txt = re.sub(r"^(abstract|background|summary)[:.\s]*", "", " ".join(k for _, k in pos), flags=re.I)
            pts = [x.strip() for x in re.split(r"(?<=[.])\s+(?=[A-Z])", fetch.clean(txt)) if len(x) > 30][:9]
            if not pts or not w["doi"] or not w["title"]:
                continue
            out.append(dict(id="p" + w["id"].rsplit("/", 1)[-1], src="paper", kind="研究", title=fetch.clean(w["title"]), points=[x[:600] for x in pts],
                            link=w["doi"], when=f"{w['publication_year']} 年", imp=5,
                            note=f"被引用约 {w['cited_by_count']:,} 次 · 领域：", field=(w.get("primary_topic") or {}).get("field", {}).get("display_name", "")))
    return list({c["id"]: c for c in out}.values())[:n]


TEXTS = """史記/卷001 史記/卷006 史記/卷007 史記/卷008 史記/卷047 史記/卷061 史記/卷086 史記/卷129 史記/卷130 論語/學而第一 論語/為政第二 論語/里仁第四
論語/述而第七 論語/子罕第九 孟子/梁惠王上 孟子/告子上 道德經 孫子兵法 莊子/逍遙遊 莊子/齊物論 莊子/養生主 莊子/秋水 荀子/勸學篇 荀子/天論篇 韓非子/五蠹 墨子/兼愛上
禮記/大學 禮記/中庸 禮記/禮運 春秋左氏傳/隱公 戰國策/卷04 漢書/卷056 漢書/卷061 三國志/卷35 三國志/卷01 資治通鑑/卷001 資治通鑑/卷192
出師表 蘭亭集序 桃花源記 師說 岳陽樓記 赤壁賦 後赤壁賦 醉翁亭記 滕王閣序 阿房宮賦 陋室銘 過秦論 諫逐客書 報任安書 洛神賦 天工開物 夢溪筆談/卷24 徐霞客遊記
大唐西域記/01 佛國記 本草綱目/序例上 紅樓夢/第001回 西遊記/第001回 三國演義/第001回 水滸傳/第001回 聊齋志異/第01卷 山海經/南山經 楚辭/離騷 詩經/關雎 長恨歌
中華民國臨時約法 清帝遜位詔書 開羅宣言 聯合國憲章 世界人權宣言 狂人日記 阿Q正傳 故鄉_(魯迅) 少年中國說 與妻書 論持久戰""".split()


def texts(save):
    """Original documents from Wikisource: the opening of the text itself, not somebody's account of it."""
    from opencc import OpenCC   # pip install opencc-python-reimplemented
    simp = OpenCC("t2s").convert
    for t in TEXTS:
        try:
            p = wiki("zh.wikisource.org", prop="extracts", exchars=420, explaintext=1, redirects=1, variant="zh-cn", titles=t)["query"]["pages"][0]
        except Exception as e:
            print(f"  skip {t}: {e}", file=sys.stderr, flush=True)
            continue
        x = simp(re.sub(r"=+[^=]{1,30}=+", " ", p.get("extract") or ""))
        ls = [l.strip() for l in x.split("\n") if len(l.strip()) > 14 and not re.search(r"维基|作者：|姊妹|版本|→|←|导航|公有领域", l)]
        pts = [s for s in re.split(r"(?<=[。！？；])", "".join(ls)) if len(s.strip()) > 5]
        if p.get("missing") or not pts:
            print(f"  no text: {t}", file=sys.stderr, flush=True)
            continue
        pack = [""]
        for s in pts:                       # two or three short classical sentences read as one point
            if len(pack[-1]) + len(s) > 75 and pack[-1]:
                pack.append("")
            pack[-1] += s.strip()
        n = save([dict(id=f"s{p['pageid']}", src="text", kind="原典", title="《" + re.sub(r" ?\([^)]*本\)", "", simp(p["title"])).replace("/", "·") + "》", points=pack[:3],
                       link="https://zh.wikisource.org/zh-cn/" + urllib.parse.quote(p["title"].replace(" ", "_")), imp=7, prov="一手",
                       note="原文开头，未经改写；点「看原文」读全篇。")])
        print(f"{t}: library {n}", file=sys.stderr, flush=True)


def books(save, known):
    """Public-domain books with free full text: the most downloaded, plus the Chinese shelf."""
    rows, need = [], []
    have = [i["id"][1:] for i in known if i["src"] == "book"]
    for q in ["?ids=" + ",".join(have[n:n + 32]) for n in range(0, len(have), 32)] or [f"?page={n}" for n in range(1, 11)] + [f"?languages=zh&page={n}" for n in range(1, 9)]:
        try:
            rows += json.loads(fetch.get("https://gutendex.com/books/" + q, 40))["results"]
        except Exception as e:
            print(f"  skip books {q}: {e}", file=sys.stderr, flush=True)
    cards_ = {}
    for b in rows:
        s = re.sub(r"\s*\(This is an automatically generated summary\.?\)", "", (b.get("summaries") or [""])[0])
        pts = [x.strip() for x in re.split(r"(?<=[.])\s+(?=[A-Z\"“])", s) if len(x) > 30][:12]
        if not pts or b.get("copyright") or SKIP.search(b["title"]) or b["languages"][0] not in ("zh", "en"):
            continue
        a = (b.get("authors") or [{}])[0]
        life = f"（{a['birth_year']}–{a['death_year']}）" if a.get("birth_year") and a.get("death_year") else ""
        cards_[b["id"]] = dict(id=f"b{b['id']}", src="book", kind="好书", title=b["title"], points=pts, link=f"https://www.gutenberg.org/ebooks/{b['id']}",
                               pub="古登堡 · " + (a.get("name") or "佚名"), img=f"https://www.gutenberg.org/cache/epub/{b['id']}/pg{b['id']}.cover.medium.jpg", imp=6, prov="原著全文", zh="zh" in b["languages"],
                               note=(f"作者 {a.get('name')}{life}。" if a.get("name") else "") + "公版书，可免费读全文。简介由古登堡计划自动生成。")
    zh = fetch.translate_lines([l for c in cards_.values() for l in ([] if c["zh"] else [c["title"]]) + c["points"]])
    for c in cards_.values():
        c["title_zh"] = c["title"] if c.pop("zh") else zh.get(c["title"], c["title"])
        c["points_zh"] = [zh.get(p, p) for p in c["points"]]
    print(f"books: library {save(cards_.values())}", file=sys.stderr, flush=True)


CLASSICS = """24226 23841 25606 24183 24229 25252 24111 25131 25125 23839 24178 7337 23864 24049 24059 7367 23833 24037 25517 23855 25142 23844 24098
25501 23873 25288 25225 7317 25273 23876 7406 23981 26920 25397 7376 7375 7217 24114 25192 25246 25362 24047 25399 24264 23962 23950 23863 51828 24032
25271 27166 25423 25332 25559 54433 7332 25385 25263 24228 30460 24041 25352 7420 25421 24050 25187""".split()
FICTION = set("24264 23962 23950 23863 51828 24032 25271 27166 25332 25246 25362".split())   # stories: original works, but not records of fact
SKIP = re.compile(r"肉蒲|國色天|豔異")


def classics(save, known, per=12):
    """Passages of the original text of Chinese classics (Project Gutenberg), in simplified characters."""
    from opencc import OpenCC
    simp = OpenCC("t2s").convert
    byid = {i["id"]: i for i in known}

    def one(bid):
        b = byid.get("b" + bid)
        if not b or SKIP.search(b["title"]):
            return []
        try:
            raw = fetch.get(f"https://www.gutenberg.org/cache/epub/{bid}/pg{bid}.txt", 60).decode("utf-8", "ignore")
        except Exception as e:
            print(f"  skip classic {bid}: {e}", file=sys.stderr, flush=True)
            return []
        body = re.split(r"\*\*\* ?END OF", re.split(r"\*\*\* ?START OF[^\n]*", raw)[-1])[0].replace("\r", "")
        paras = [simp(re.sub(r"\s+", "", x)).replace("．", "，") for x in re.split(r"\n\s*\n|\n(?=　　)", body)]
        paras = [x for x in paras if 70 < len(x) and x[-1] in "。！？」』”’" and not re.search(r"[A-Za-z]|[^\u0000-\uffff]|□|\?{2}|校注|版权", x) and x.count("。") > 1]
        title, out = simp(b["title"]), []
        for n in range(min(per, len(paras))):
            x = paras[n * len(paras) // min(per, len(paras))]
            pack = [""]
            for t in re.split(r"(?<=[。！？；])(?![」』”’])", x):
                if pack[-1] and len(pack[-1]) + len(t) > 70:
                    if len(pack) == 7:
                        break
                    pack.append("")
                pack[-1] += t
            pack = [k for k in pack if k and len(k) < 190]
            if not pack:
                continue
            head = re.split(r"[，。：；！？、「『“]", pack[0])
            head = "，".join(h for h in head[:2] if h)[:22]
            out.append(dict(id=f"c{bid}-{n}", src="text", kind="原典", title=f"《{title}》：{head}……", points=pack, link=b["link"], pub="《" + title + "》", imp=6.5,
                            prov="原著全文" if bid in FICTION else "一手", note="古籍原文选段，未经改写，非现代译文。电子本由志愿者录入，可能有错字。"))
        return out

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(one, CLASSICS):
            n = save(r)
    print(f"classics: library {n}", file=sys.stderr, flush=True)


MYTHS = ["List of common misconceptions about arts and culture", "List of common misconceptions about history", "List of common misconceptions about language learning",
         "List of common misconceptions about science, technology, and mathematics", "List of common misconceptions about the Middle Ages"]


def myths(save):
    """What nearly everyone believes and is wrong: one card per entry of Wikipedia's sourced lists, each phrased as the correction."""
    new = []
    for page in MYTHS:
        r = wiki("en.wikipedia.org", titles=page, redirects=1, prop="extracts", explaintext=1)
        sec = ""
        for l in (r["query"]["pages"][0].get("extract") or "").split("\n"):
            l = re.sub(r"\s+", " ", re.sub(r"\[[^\]]{1,12}\]", "", l)).strip()
            if h := re.fullmatch(r"=+ (.+?) =+", l):
                sec = h[1]
                if sec in ("See also", "References", "Notes", "Further reading", "External links", "Citations", "Sources", "Bibliography", "Explanatory notes"):
                    break
            elif sec and 70 < len(l) < 2200:
                ss = [x.strip() for x in re.split(r"(?<![ .][A-Z][.])(?<![DMS]r[.])(?<!St[.])(?<=[.!?])\s+(?=[A-Z\"“])", l) if x.strip()]
                new.append(dict(id="m" + hashlib.sha1(l[:80].encode()).hexdigest()[:10], src="myth", kind="破误解", title=ss[0][:260], points=ss[1:][:12] or ss, when=sec,
                                link="https://en.wikipedia.org/wiki/" + urllib.parse.quote(page.replace(" ", "_")) + "#" + urllib.parse.quote(sec.replace(" ", "_")), imp=7,
                                note="整理自维基百科的「常见误解」清单，每条在原页面都有出处。"))
    zh = fetch.translate_lines(list(dict.fromkeys(x for c in new for x in [c["title"], c["when"], *c["points"]])))
    new = [c for c in new if c["title"] in zh]
    for c in new:
        c["title_zh"], c["points_zh"], c["when"] = zh[c["title"]], [zh.get(p, p) for p in c["points"]], zh.get(c["when"], c["when"])
    print(f"myths: {len(new)} cards, library {save(new)}", file=sys.stderr, flush=True)


def longer(got, save_all):
    """Refresh short wiki cards in place with the full introduction and a picture."""
    ids = [i["id"][1:] for i in got.values() if i["src"] == "wiki" and "img" not in i and not i.get("full")]
    for n in range(0, len(ids), 20):
        r = wiki("zh.wikipedia.org", pageids="|".join(ids[n:n + 20]), **EX)
        for c in cards(r["query"]["pages"], 7, 40):
            got[c["id"]] = {**c, "imp": got[c["id"]]["imp"], "full": 1}
        print(f"longer: {n + 20}/{len(ids)}", file=sys.stderr, flush=True)
        save_all()


def main():
    """library.py [papers] [books] [classics] [texts] [core] [good]: which parts to add; everything already in the file is kept."""
    parts = sys.argv[1:] or ["papers", "books", "classics", "texts", "core", "good"]
    got = {i["id"]: i for i in json.loads(OUT.read_text(encoding="utf-8"))["items"]} if OUT.exists() else {}

    def save(new):
        for c in new:
            if len("".join(c["points"])) >= len("".join(got.get(c["id"], c)["points"])):   # never swap a long card for a short one
                got[c["id"]] = c
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(updated=int(time.time()), items=list(got.values())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(OUT)
        return len(got)

    if "longer" in parts:
        longer(got, lambda: save([]))
    if "papers" in parts:
        ps = papers()
        zh = fetch.translate_lines([l for c in ps for l in [c["title"], c["field"]] + c["points"]])
        for c in ps:
            if c["title"] in zh:
                c["title_zh"], c["points_zh"] = zh[c["title"]], [zh.get(p, p) for p in c["points"]]
            c["note"] += zh.get(c["field"], c["field"])
            del c["field"]
        print(f"papers: library {save(ps)}", file=sys.stderr, flush=True)
    if "books" in parts:
        books(save, list(got.values()))
    if "classics" in parts:
        classics(save, got.values())
    if "texts" in parts:
        texts(save)
    if "core" in parts:
        linked("Wikipedia:基礎條目", 7, 2000, save)
    if "myths" in parts:
        myths(save)
    if "minds" in parts:      # how thinking goes wrong, and questions nobody has answered
        for p in ("认知偏误列表", "悖論列表", "谬误列表", "未解決的物理學問題", "思想实验"):
            linked(p, 6.5, 260, save)
    if "money" in parts:
        have = {i["title"] for i in got.values()}
        want = [w for w in money.WIKI if w not in have]
        for n in range(0, len(want), 20):
            r = wiki("zh.wikipedia.org", titles="|".join(want[n:n + 20]), redirects=1, **EX)
            new = cards(r["query"].get("pages", []), 6.5, 40)
            for c in new:
                c.update(field="钱", full=1)
            print(f"money: {n + 20}/{len(want)}, library {save(new)}", file=sys.stderr, flush=True)
    if "good" in parts:
        linked("Wikipedia:典范条目", 5.5, 2000, save)
        linked("Wikipedia:优良条目", 5, 3000, save)


if __name__ == "__main__":
    main()
