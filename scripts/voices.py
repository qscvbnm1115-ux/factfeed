"""One story, many countries: finds the day's biggest stories, searches each in fourteen languages, and lays the headlines side by side."""
import json, math, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import local

PLACES = [("美国", "en", "en-us", "US"), ("英国", "en", "en-gb", "GB"), ("中国大陆", "zh-CN", "zh-cn", "CN"), ("台湾", "zh-TW", "zh-tw", "TW"), ("日本", "ja", "ja-jp", "JP"), ("韩国", "ko", "ko-kr", "KR"),
          ("俄罗斯", "ru", "ru-ru", "RU"), ("乌克兰", "uk", "uk-ua", "UA"), ("阿拉伯世界", "ar", "ar-sa", "SA"), ("伊朗", "fa", "fa-ir", "IR"), ("以色列", "iw", "he-il", "IL"), ("土耳其", "tr", "tr-tr", "TR"),
          ("法国", "fr", "fr-fr", "FR"), ("德国", "de", "de-de", "DE"), ("拉丁美洲", "es", "es-mx", "MX"), ("巴西", "pt", "pt-br", "BR"), ("印度", "hi", "hi-in", "IN"), ("印尼", "id", "id-id", "ID")]
STOP = set("""the and for with from that this have has had was were are will would could should after before over under into about amid says said say than more most new news live update updates what why how who when where
first last year years day days week month two three four five dies died dead killed kills people man woman its his her their our your you not but out off all can may one top best report reports against between during been being
latest today watch video photos opinion analysis world here there they just now get gets set make makes take takes back down still also amid across around per via while big high low plan plans calls call hit hits""".split())
words = lambda t: {re.sub(r"(?<=[a-z]{3}[^s])s$", "", w) for w in re.findall(r"[a-z][a-z'’-]{2,}", re.sub(r"\s+[-|–]\s+[^-|–]{2,40}$", "", t).lower().replace("’s", "").replace("'s", "")) if w not in STOP}


def stories(items, now, most):
    """The headlines most separate publishers share, each reduced to the three words that name it."""
    E = [(i, words(i["title"])) for i in items if re.match(r"[\x00-\x7f‘’“”–—é]+$", i["title"]) and i.get("t") and now.timestamp() - i["t"] < 40 * 3600 and i.get("kind") in (None, "新闻") and not i["src"].startswith(("sec", "money", "lo-"))]
    df = {}
    for _, w in E:
        for k in w:
            df[k] = df.get(k, 0) + 1
    idf = {k: math.log(len(E) / v) for k, v in df.items()}
    at = {}
    for n, (_, w) in enumerate(E):
        for k in w:
            at.setdefault(k, []).append(n)
    used, out = set(), []
    for _ in range(most * 3):
        best = None
        for n, (i, w) in enumerate(E):
            if n in used:
                continue
            near = {}
            for k in w:
                if df[k] < len(E) * .12:
                    for m in at[k]:
                        near.setdefault(m, set()).add(k)
            group = [m for m, ks in near.items() if len(ks) >= 2 and m not in used]
            pubs = {E[m][0].get("pub") or E[m][0]["src"] for m in group}
            if len(pubs) >= 3 and (best is None or len(pubs) > best[0]):
                best = (len(pubs), n, group)
        if not best:
            break
        _, n, group = best
        count = {k: sum(k in E[m][1] for m in group) for k in E[n][1]}
        key = sorted(count, key=lambda k: -count[k] * min(idf[k], 4))[:3]
        used |= set(group)
        if not any(len(set(key) & set(o["key"])) >= 2 for o in out):
            head = max((E[m][0] for m in group), key=lambda i: (len(set(key) & words(i["title"])), i.get("imp", 5)))
            title = head["title"].lower()
            out.append({"key": sorted(key, key=title.find), "head": head, "ids": [E[m][0]["id"] for m in group]})
        if len(out) >= most:
            break
    return out


def run(items, now, get, parse, fix=lambda en, zh: zh, most=12):
    try:
        return _run(items, now, get, parse, fix, most)
    except Exception as e:
        print(f"  skip voices: {type(e).__name__} {str(e)[:100]}", file=sys.stderr)
        return []


def _run(items, now, get, parse, fix, most):
    S, t0 = stories(items, now, most), time.time()

    def tr(lines, to, frm="auto"):
        u = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={frm}&tl={to}&dt=t"
        for _ in range(3):
            try:
                out = "".join(x[0] for x in json.loads(get(u, 15, ("q=" + urllib.parse.quote("\n".join(lines))).encode()))[0] if x and x[0]).split("\n")
                return [o.strip() for o in out] if len(out) == len(lines) else [""] * len(lines)
            except Exception:
                time.sleep(2)
        return [""] * len(lines)

    def place(p):
        name, lang, sl, cc = p
        qs, found = [" ".join(s["key"]) for s in S], {}
        if lang != "en":
            qs = tr(qs, lang, "en")
        for n, q in enumerate(qs):
            if not q or time.time() - t0 > 100:
                continue
            try:
                rows = parse(get(local.url(q, sl, cc), 15), None)
            except Exception:
                continue
            found[n] = [r for r in rows if r["date"] and (now - r["date"]).total_seconds() < 5 * 86400][:6]
        flat = [(n, r) for n, rs in found.items() for r in rs]
        text = [re.sub(r"\s+", " ", x)[:300] for _, r in flat for x in (r["title"], r["summary"] or "-")]
        en = [x for a in range(0, len(text), 30) for x in (text[a:a + 30] if lang == "en" else tr(text[a:a + 30], "en"))]
        keep, seen = [], set()
        for k, (n, r) in enumerate(flat):
            both = (en[2 * k] + " " + en[2 * k + 1]).lower()
            if sum(w[:5] in both for w in S[n]["key"]) >= min(2, len(S[n]["key"])) and sum(x == n for x, *_ in keep) < 2 and (n, r.get("pub")) not in seen:
                seen.add((n, r.get("pub")))
                keep.append((n, r, text[2 * k], text[2 * k + 1], both))
        lines = [x for _, _, a, b, _ in keep for x in (a, b)]
        zh = [x for a in range(0, len(lines), 30) for x in tr(lines[a:a + 30], "zh-CN")]
        zh = [fix(keep[k // 2][4] + " " + S[keep[k // 2][0]]["head"]["title"], x) for k, x in enumerate(zh)]      # "strike" against Cuba is no labour strike
        return name, [(n, [name, r.get("pub") or "", zh[2 * k], "" if zh[2 * k + 1] in ("-", "") else zh[2 * k + 1], r["link"]]) for k, (n, r, *_) in enumerate(keep) if zh[2 * k]]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(place, PLACES))
    heads, out = [fix(s["head"]["title"], z) for s, z in zip(S, tr([s["head"]["title"] for s in S], "zh-CN"))], []
    for n, s in enumerate(S):
        V = [v for _, vs in got for m, v in vs if m == n]
        have = list(dict.fromkeys(v[0] for v in V))
        if len(have) < 4 or not heads[n]:
            continue
        none = [p[0] for p in PLACES if p[0] not in have]
        out.append(dict(src="voices", kind="各国怎么说", title=f"{heads[n]}——{len(have)} 个地方的媒体怎么说", points=[f"{v[0]}：{v[2]}" for v in V][:8], voices=V, imp=round(min(9.4, 7.6 + len(have) / 10), 1), t=s["head"]["t"], prov="报道",
                        link=s["head"]["link"], pub="多国媒体", note="各地说法都是机器翻译的标题和摘要，点每一段可以看原文。" + (f"用当地语言搜过，但没找到相关报道的：{'、'.join(none)}。没搜到不等于没人报。" if none else ""), rel=s["ids"][:4]))
    print(f"[voices] {len(out)} stories in {time.time() - t0:.0f}s: " + "; ".join(" ".join(s["key"]) for s in S), file=sys.stderr)
    return out
