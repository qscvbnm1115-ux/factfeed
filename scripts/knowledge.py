#!/usr/bin/env python3
"""Build data/k/: everything humanity considers worth knowing, by subject.

The skeleton is Wikipedia's editors' graded list of about 50,000 vital topics. data/k/topics.json holds it (English title, Chinese title,
subject, level); data/k/N.json hold the cards, a few hundred per file, which the app loads a file at a time.
Every step saves as it goes, so it can be stopped and started again.   python3 knowledge.py skeleton | concepts | wiki | english | qa | sep | iep | textbooks | chinese | build   [minutes]
"""
import hashlib, html, json, re, sys, time, urllib.parse
from pathlib import Path
import enrich, fetch, library
K = Path(__file__).resolve().parent.parent / "data" / "k"
WORK = K.parent / "k_work"      # raw cards per source, not shipped
TOPICS = WORK / "topics.json"


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def dump(p, o):
    p.parent.mkdir(exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    t.replace(p)


def skeleton(minutes=60):
    """Topics from the graded list, then their Chinese names."""
    end, T = time.time() + minutes * 60, load(TOPICS, {})
    if not T:
        for c in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "others"]:
            r = library.wiki("en.wikipedia.org", titles=f"Wikipedia:Vital articles/data/{c}.json", prop="revisions", rvprop="content", rvslots="main")
            for title, v in json.loads(r["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]).items():
                for x in v if isinstance(v, list) else [v]:
                    if isinstance(x, dict) and x.get("level"):
                        T[title] = [int(x["level"]), x.get("topic", ""), x.get("section") or "", None]
            print(c, len(T), file=sys.stderr, flush=True)
        dump(TOPICS, T)
    todo = sorted((t for t, v in T.items() if v[3] is None), key=lambda t: T[t][0])
    for a in range(0, len(todo), 50):
        if time.time() > end:
            break
        batch, cont, got, back = todo[a:a + 50], {}, {}, {}
        while True:
            r = library.wiki("en.wikipedia.org", titles="|".join(batch), prop="langlinks", lllang="zh", lllimit=500, redirects=1, **cont)
            q = r.get("query", {})
            for x in q.get("normalized", []) + q.get("redirects", []):
                back[x["to"]] = back.get(x["from"], x["from"])
            for p in q.get("pages", []):
                for l in p.get("langlinks", []):
                    got[back.get(p["title"], p["title"])] = l["title"]
            if "continue" not in r:
                break
            cont = r["continue"]
        for t in batch:
            T[t][3] = got.get(t, "")
        if a % 1000 == 0:
            dump(TOPICS, T)
            print(f"names {a}/{len(todo)}", file=sys.stderr, flush=True)
    dump(TOPICS, T)
    print("topics", len(T), "with Chinese name", sum(bool(v[3]) for v in T.values()), file=sys.stderr, flush=True)


def wiki(minutes=60):
    """The opening of each topic's Chinese article."""
    end, T, C = time.time() + minutes * 60, load(TOPICS, {}), load(WORK / "wiki.json", {})
    todo = sorted((t for t, v in T.items() if v[3] and v[3] not in C), key=lambda t: (T[t][0], T[t][1] in ("People", "Geography")))
    print("to fetch", len(todo), file=sys.stderr, flush=True)
    for a in range(0, len(todo), 20):
        if time.time() > end:
            break
        batch = {T[t][3]: t for t in todo[a:a + 20]}
        r = library.wiki("zh.wikipedia.org", titles="|".join(batch), redirects=1, **library.EX)
        q, back = r.get("query", {}), {}
        for x in q.get("normalized", []) + q.get("converted", []) + q.get("redirects", []):
            back[x["to"]] = back.get(x["from"], x["from"])
        for zh in batch:
            C[zh] = None
        for p in q.get("pages", []):
            zh = back.get(p["title"], p["title"])
            for c in library.cards([p], 5, 60):
                if zh in batch:
                    C[zh] = {**c, "en": batch[zh]}
        if a % 400 == 0:
            dump(WORK / "wiki.json", C)
            print(f"wiki {a}/{len(todo)}, cards {sum(map(bool, C.values()))}", file=sys.stderr, flush=True)
    dump(WORK / "wiki.json", C)


# Ideas rather than things: laws, effects, paradoxes, biases, puzzles, methods, and the outline of every discipline
CONCEPTS = """List of eponymous laws|List of paradoxes|List of cognitive biases|List of fallacies|List of effects|List of thought experiments|List of psychological effects
List of philosophies|List of political ideologies|List of schools of philosophy|List of ethics topics|List of unsolved problems in philosophy|List of unsolved problems in physics
List of unsolved problems in mathematics|List of unsolved problems in biology|List of unsolved problems in neuroscience|List of unsolved problems in economics|List of unsolved problems in computer science
List of unsolved problems in astronomy|List of unsolved problems in chemistry|List of unsolved problems in medicine|List of unsolved problems in linguistics|List of theorems|List of mathematical proofs
List of scientific laws named after people|List of games in game theory|List of military strategies and concepts|List of military tactics|List of economic theories|Index of economics articles|List of recessions
List of logical symbols|List of rules of inference|List of political theorists|Power (social and political)|List of forms of government|List of propaganda techniques|Psychological manipulation|Persuasion
List of experiments|List of psychotherapies|List of religions and spiritual traditions|List of revolutions and rebellions|List of social movements|List of economic crises|List of stock market crashes and bear markets
List of emerging technologies|List of algorithms|List of data structures|List of particles|List of fields of doctoral studies in the United States|List of academic fields|Outline of academic disciplines
Outline of philosophy|Outline of logic|Outline of ethics|Outline of epistemology|Outline of aesthetics|Outline of metaphysics|Outline of mathematics|Outline of statistics|Outline of probability|Outline of geometry
Outline of algebra|Outline of calculus|Outline of physics|Outline of chemistry|Outline of biology|Outline of genetics|Outline of evolution|Outline of ecology|Outline of neuroscience|Outline of medicine|Outline of nutrition
Outline of astronomy|Outline of space exploration|Outline of Earth sciences|Outline of geology|Outline of geography|Outline of meteorology|Outline of oceanography|Outline of agriculture|Outline of engineering
Outline of computer science|Outline of artificial intelligence|Outline of machine learning|Outline of cryptography|Outline of energy|Outline of nuclear technology|Outline of robotics|Outline of architecture|Outline of design
Outline of psychology|Outline of thought|Outline of self|Outline of human intelligence|Outline of sociology|Outline of anthropology|Outline of archaeology|Outline of linguistics|Outline of history|Outline of ancient history
Outline of economics|Outline of finance|Outline of business|Outline of business management|Outline of marketing|Outline of entrepreneurship|Outline of accounting|Outline of political science|Outline of law|Outline of public affairs
Outline of military science and technology|Outline of war|Outline of peace|Outline of human rights|Outline of feminism|Outline of anarchism|Outline of Marxism|Outline of organized labour|Outline of communication|Outline of journalism
Outline of education|Outline of religion|Outline of Buddhism|Outline of Christianity|Outline of Islam|Outline of Hinduism|Outline of Taoism|Outline of Judaism|Outline of spirituality|Outline of literature|Outline of poetry
Outline of music|Outline of painting|Outline of film|Outline of theatre|Outline of photography|Outline of food preparation|Outline of sports|Outline of martial arts|Outline of games|Outline of human sexuality|Outline of relationships
Outline of futures studies|Outline of transhumanism|Outline of sustainability|Outline of classical studies|Outline of culture|Outline of ancient Rome|Outline of ancient Greece|Outline of ancient Egypt|Outline of ancient China""".replace("\n", "|").split("|")


def concepts(minutes=60):
    T, n, L = load(TOPICS, {}), 0, load(WORK / "concepts.json", {})
    for a in CONCEPTS:
        cont, links = {}, L.get(a, [])
        while a not in L:
            r = library.wiki("en.wikipedia.org", titles=a, redirects=1, prop="links", plnamespace=0, pllimit=500, **cont)
            links += [l["title"] for p in r.get("query", {}).get("pages", []) for l in p.get("links", [])]
            if "continue" not in r:
                break
            cont = r["continue"]
        if a not in L:
            L[a] = links
            dump(WORK / "concepts.json", L)
        new = [t for t in links if t not in T and not re.match(r"(List|Index|Outline|Timeline|Glossary|Lists|History) of|.*\(disambiguation\)|\d", t)]
        for t in new:
            T[t] = [4, "Concepts", re.sub(r"^(List|Index|Outline) of ", "", a), None]
        n += len(new)
        print(f"{a}: {len(new)} new", file=sys.stderr, flush=True)
    dump(TOPICS, T)
    print("concepts", n, file=sys.stderr, flush=True)


def keep(path, cards):
    dump(WORK / path, cards)


def paras(h):
    h = re.sub(r"<pre.*?</pre>|<blockquote>\s*</blockquote>|<img[^>]*>", " ", h, flags=re.S)
    out = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip() for x in re.split(r"</?(?:p|li|h\d|blockquote|br|hr)[^>]*>", h)]
    return [x for x in out if len(x) > 25 and x.count("$") < 5 and "\\begin" not in x and not re.match(r"(EDIT|Edit|UPDATE|Update)\b", x)]


def cut(ps, most):
    out, n = [], 0
    for p in ps:
        if n and n + len(p) > most:
            break
        if len(p) > most:
            p = p[:most].rsplit(". ", 1)[0] + "."
        out.append(p)
        n += len(p)
    return out


SITES = """philosophy:哲学 math:数学 mathoverflow.net:数学 physics:物理 chemistry:化学 biology:生物 psychology:心理与脑科学 economics:经济 history:历史 politics:政治 linguistics:语言 skeptics:求证
astronomy:天文 earthscience:地球科学 cs:计算机科学 cstheory:计算机科学 ai:人工智能 stats:统计 quant:量化金融 money:个人理财 law:法律 hsm:科学史 engineering:工程 electronics:电子 space:航天 aviation:航空
mythology:神话 literature:文学 buddhism:佛学 christianity:基督教 islam:伊斯兰教 judaism:犹太教 hinduism:印度教 hermeneutics:圣经解读 interpersonal:人际关系 parenting:育儿 workplace:职场 medicalsciences:医学
fitness:健身 music:音乐 movies:电影 cooking:烹饪 gardening:园艺 sustainability:可持续 outdoors:野外 travel:旅行 academia:学术界 matheducators:教学 languagelearning:语言学习 security:信息安全 crypto:密码学
quantumcomputing:量子计算 scifi:科幻 worldbuilding:世界设定 lifehacks:生活技巧 writing:写作 chess:国际象棋 puzzling:谜题 english:英语 latin:拉丁文 puzzling:谜题""".split()


SE = "https://api.stackexchange.com/2.3/questions?order=desc&sort=votes&pagesize={}&page={}&site={}&filter=" + urllib.parse.quote("!6VCjDpUj2ve9VZJWZ(pPVtwKi")


def asked(q, sub):
    best = max(q.get("answers") or [None], key=lambda a: a["score"] if a else 0)
    if not best or best["score"] < 5 or q["title"].count("$") > 2:
        return None
    ask, ans = cut(paras(q["body"]), 420), cut(paras(best["body"]), 1700)
    if sum(map(len, ans)) < 160:
        return None
    return dict(id="q" + hashlib.sha1(q["link"].encode()).hexdigest()[:10], src="qa", kind="问答", when=sub, title=html.unescape(q["title"]), points=ask[:2] + ["Best answer: " + ans[0], *ans[1:]],
                link=q["link"], imp=5, note=f"网友问答：{q['score']} 人赞同这个问题，{best['score']} 人赞同这个回答。是个人看法，不是权威定论。（CC BY-SA）")


def qa(minutes=60):
    """Questions people really asked, with the answer other readers voted best (Stack Exchange, CC BY-SA)."""
    C, end = load(WORK / "qa.json", {}), time.time() + minutes * 60
    seen = {k.split("|")[0] for k in C}
    for page in (1, 2):
        for s in dict.fromkeys(SITES):
            site, sub = s.split(":")
            if f"{site}#{page}" in seen or time.time() > end:
                continue
            for wait in (0, 30, 90):
                time.sleep(wait)
                try:
                    r = json.loads(fetch.get(SE.format(100, page, site), 30))
                    break
                except Exception as e:
                    r = {"items": []}
                    print(f"  {site} {str(e)[:60]}", file=sys.stderr, flush=True)
            for q in r["items"]:
                if c := asked(q, sub):
                    C[f"{site}#{page}|{q['link']}"] = c
            keep("qa.json", C)
            print(f"{site} p{page}: {len(C)} cards, quota {r.get('quota_remaining')}", file=sys.stderr, flush=True)
            if r.get("quota_remaining", 99) < 12:
                return
            time.sleep(max(4, r.get("backoff", 0)))


def pages(name, links, gap, minutes, src, kind, note, most=1500):
    """The opening of each entry, at the pace the site asks for."""
    C, end = load(WORK / f"{name}.json", {}), time.time() + minutes * 60
    todo, bad = [l for l in links if l[0] not in C], 0
    for n, (u, title, sub) in enumerate(todo):
        if time.time() > end or bad > 8:
            break
        try:
            ps = cut([p for p in enrich.article(fetch.get(u, 25).decode("utf-8", "ignore")) if p.count("$") < 5 and "\\(" not in p], most)
            C[u] = dict(id=name[0] + hashlib.sha1(u.encode()).hexdigest()[:10], src=src, kind=kind, when=sub, title=title, points=ps, link=u, imp=6, note=note) if sum(map(len, ps)) > 150 else None
            bad = 0
        except Exception as e:
            bad += 1
            print(f"  {u} {str(e)[:60]}", file=sys.stderr, flush=True)
        if n % 25 == 0:
            keep(f"{name}.json", C)
            print(f"{name} {n}/{len(todo)}, cards {sum(map(bool, C.values()))}", file=sys.stderr, flush=True)
        time.sleep(gap)
    keep(f"{name}.json", C)


text = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def sep(minutes=240):
    page = fetch.get("https://plato.stanford.edu/contents.html", 30).decode("utf-8", "ignore")
    L = {f"https://plato.stanford.edu/entries/{m[0]}/": text(m[1]) for m in re.findall(r'href="entries/([^"/]+)/"[^>]*>(.*?)</a>', page, re.S)}
    pages("sep", [(u, t, "哲学") for u, t in L.items()], 5, minutes, "sep", "哲学", "开头摘录，全文由专业学者撰写并经同行评审，点「看原文」可以读完整版。")


def iep(minutes=120):
    L = {}
    for c in "abcdefghijklmnopqrstuvwxyz":
        page = fetch.get(f"https://iep.utm.edu/{c}/", 30).decode("utf-8", "ignore")
        for u, t in re.findall(r'<a href="(https://iep\.utm\.edu/[a-z0-9-]{3,}/)"[^>]*>(.*?)</a>', page, re.S):
            L.setdefault(u, text(t))
        time.sleep(1)
    drop = {"home", "about", "eds", "submit", "volunteer", "contact"}
    pages("iep", [(u, t, "哲学") for u, t in L.items() if u.split("/")[-2] not in drop and len(t) > 2], 2, minutes, "iep", "哲学", "开头摘录，全文由专业学者撰写并经同行评审，点「看原文」可以读完整版。")


def textbooks(minutes=120):
    """Chapter summaries of OpenStax's free university textbooks (Creative Commons)."""
    B = json.loads(fetch.get("https://openstax.org/apps/cms/api/v2/pages/?type=books.Book&fields=title,book_state&limit=200&locale=en", 30))["items"]
    C, end = load(WORK / "books.json", {}), time.time() + minutes * 60
    for b in B:
        slug, done = b["meta"]["slug"], 0
        if b.get("book_state") != "live" or time.time() > end or f"{slug}#" in C:
            continue
        for ch in range(1, 45):
            got = None
            for end_page in (("summary", "key-concepts", "chapter-summary", "section-summary", "conclusion", "chapter-review") if not done else (done,)):
                u = f"https://openstax.org/books/{slug}/pages/{ch}-{end_page}"
                try:
                    got = fetch.get(u, 25).decode("utf-8", "ignore")
                    done = end_page
                    break
                except Exception:
                    time.sleep(.5)
            if not got:
                break
            body = re.search(r"<main.*?</main>", got, re.S)
            body = re.sub(r"<(script|style)\b.*?</\1>", " ", re.sub(r"<math\b.*?</math>", "¤", body[0] if body else "", flags=re.S), flags=re.S)
            parts = re.split(r"<h([2-4])[^>]*>(.*?)</h\1>", body, flags=re.S)       # text, level, heading, text, ...
            for h, t in zip(parts[2::3], parts[3::3]):
                h = re.sub(r"^\d+(\.\d+)*\s*", "", text(h))
                ps = cut([re.sub(r"\s*See (Example|Figure|Table)[^.]*\.", "", p) for p in paras(t) if "_" not in p and "¤" not in p], 2400)
                if len(h) > 3 and h.lower() not in ("summary", "key concepts", "key equations", "key terms", "chapter summary") and sum(map(len, ps)) > 170:
                    C[u + "#" + h] = dict(id="b" + hashlib.sha1((u + h).encode()).hexdigest()[:10], src="openstax", kind="课本", when=b["title"], title=h, points=ps, link=u, imp=6,
                                          note=f"大学课本《{b['title']}》第 {ch} 章重点（OpenStax，知识共享授权，整本可免费读）。")
            time.sleep(1)
        C[f"{slug}#"] = None
        keep("books.json", C)
        print(f"{slug}: {sum(map(bool, C.values()))} sections", file=sys.stderr, flush=True)


FIELD = {"Agricultural and Biological Sciences": "生物", "Arts and Humanities": "艺术与文学", "Environmental Science": "地球与环境", "Chemistry": "化学", "Social Sciences": "政治、法律和社会", "Earth and Planetary Sciences": "地球与环境", "Engineering": "工程与技术",
         "Biochemistry, Genetics and Molecular Biology": "生物", "Physics and Astronomy": "物理", "Business, Management and Accounting": "经济、商业和钱", "Economics, Econometrics and Finance": "经济、商业和钱", "Medicine": "医学与健康", "Dentistry": "医学与健康", "Psychology": "心理与头脑",
         "Computer Science": "计算机与人工智能", "Immunology and Microbiology": "生物", "Decision Sciences": "经济、商业和钱", "Health Professions": "医学与健康", "Nursing": "医学与健康", "Neuroscience": "心理与头脑", "Materials Science": "工程与技术", "Chemical Engineering": "化学",
         "Pharmacology, Toxicology and Pharmaceutics": "医学与健康", "Energy": "工程与技术", "Mathematics": "数学", "Veterinary": "生物",
         # and the narrower ones that belong elsewhere
         "Music": "音乐", "History": "历史", "Classics": "历史", "Archeology": "历史", "Archeology (arts and humanities)": "历史", "Museology": "历史", "Conservation": "历史", "History and Philosophy of Science": "历史", "Religious studies": "宗教与神话", "Philosophy": "哲学",
         "Language and Linguistics": "语言", "Linguistics and Language": "语言", "Education": "教育与传播", "Library and Information Sciences": "教育与传播", "Communication": "教育与传播", "Geography, Planning and Development": "地理", "Astronomy and Astrophysics": "天文与太空", "Space and Planetary Science": "天文与太空"}


PAPER = "&select=id,doi,display_name,publication_year,cited_by_count,abstract_inverted_index,primary_location"


def paper(w, t):
    """One paper of an OpenAlex topic as a card made of its own abstract."""
    sub = t["subfield"]["display_name"]
    s = " ".join(x for _, x in sorted((i, x) for x, v in w["abstract_inverted_index"].items() for i in v))
    s = re.sub(r"^\s*(Abstract|ABSTRACT|Summary)\b[:.\s]*", "", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s))))
    title = text(w["display_name"] or "")
    if not w["doi"] or not 300 < len(s) or "\\" in s or len(title) < 12 or re.match(r"(Correction|Erratum|Editorial|Index|Contents|Preface|Book Review)", title):
        return None
    ps = [""]
    for x in re.split(r"(?<=[a-z0-9)\]%][.?!]) (?=[A-Z])", s):
        if ps[-1] and len(ps[-1]) + len(x) > 380:
            ps.append("")
        ps[-1] = (ps[-1] + " " + x).strip()
    j = ((w["primary_location"] or {}).get("source") or {}).get("display_name") or ""
    return dict(id="v" + hashlib.sha1(w["id"].encode()).hexdigest()[:10], src="review", kind="综述", when=sub, tag=FIELD.get(sub) or FIELD.get(t["field"]["display_name"], "概念"), title=title, points=cut(ps, 2200), link=w["doi"], imp=6,
                note=f"论文摘要，{w['publication_year']} 年发表{'于 ' + j if j else ''}，被其他论文引用 {w['cited_by_count']:,} 次，全文免费。引用多代表影响大，不等于已是定论，有些结论可能已被更新。")


def reviews(minutes=110, each=3):
    """OpenAlex sorts all of the world's research into some 4,500 topics: for every one, the review papers other scientists cite most."""
    g = lambda u: json.loads(fetch.get("https://api.openalex.org/" + u, 40))
    C, end, bad, n = load(WORK / "reviews.json", {}), time.time() + minutes * 60, 0, 0
    T = [t for p in range(1, 24) for t in g(f"topics?per-page=200&page={p}")["results"]]
    for t in T:
        k = t["id"].split("/")[-1]
        if k in C:
            continue
        if time.time() > end or bad > 5:
            break
        try:
            L = []
            for kind in ("type:review,", ""):
                L += g(f"works?filter=primary_topic.id:{k},{kind}is_oa:true,has_abstract:true,is_retracted:false,language:en&sort=cited_by_count:desc&per-page={each * 2}"
                       + PAPER)["results"]
                if len(L) >= each:
                    break
            got = {}
            for w in L:
                if c := paper(w, t):
                    got[w["id"]] = c
            C[k] = list(got.values())[:each]
            bad = 0
        except Exception as e:
            bad += 1
            print(f"  {k} {str(e)[:80]}", file=sys.stderr, flush=True)
            time.sleep(20 * bad)
        n += 1
        if n % 50 == 0:
            keep("reviews.json", C)
            print(f"reviews {len(C)}/{len(T)}, cards {sum(map(len, C.values()))}", file=sys.stderr, flush=True)
        time.sleep(.25)
    keep("reviews.json", C)
    print(f"reviews {len(C)}/{len(T)}, cards {sum(map(len, C.values()))}", file=sys.stderr, flush=True)


def cards(name):
    C = load(WORK / f"{name}.json", {}).values()
    if name != "reviews":
        return [c for c in C if c]
    out = [c for v in C if v for c in v if int(re.search(r"引用 ([\d,]+) 次", c["note"])[1].replace(",", "")) >= 20]      # hardly cited: not yet weighed by anyone
    for c in out:
        c["points"][0] = re.sub(r"^\W*(?:Abstract|ABSTRACT|Summary)\b[:.\s]*", "", c["points"][0]) or c["points"][0]
    return out


def english(minutes=60):
    """Topics with no Chinese article: the English opening, translated later."""
    end, T, C = time.time() + minutes * 60, load(TOPICS, {}), load(WORK / "english.json", {})
    todo = sorted((t for t, v in T.items() if v[3] == "" and t not in C), key=lambda t: T[t][0])
    ex = {**library.EX}
    ex.pop("variant"), ex.update(prop="extracts|info|pageimages", inprop="url")
    for a in range(0, len(todo), 20):
        if time.time() > end:
            break
        r = library.wiki("en.wikipedia.org", titles="|".join(todo[a:a + 20]), redirects=1, **ex)
        q, back = r.get("query", {}), {}
        for x in q.get("normalized", []) + q.get("redirects", []):
            back[x["to"]] = back.get(x["from"], x["from"])
        for t in todo[a:a + 20]:
            C[t] = None
        for p in q.get("pages", []):
            ps = cut(fetch.sentences(re.sub(r"\s+", " ", re.sub(r"\([^()]{0,160}\)", "", p.get("extract") or ""))), 1300)
            if sum(map(len, ps)) > 160 and "may refer to" not in ps[0]:
                C[back.get(p["title"], p["title"])] = dict(id=f"e{p['pageid']}", src="wikien", kind="知识", title=p["title"], points=ps, link=p.get("fullurl"), imp=5, en=back.get(p["title"], p["title"]),
                                                           **({"img": enrich.pic(p["thumbnail"]["source"])} if p.get("thumbnail") else {}))
        if a % 400 == 0:
            keep("english.json", C)
            print(f"english {a}/{len(todo)}, cards {sum(map(bool, C.values()))}", file=sys.stderr, flush=True)
    keep("english.json", C)


def chinese(minutes=30):
    """Translate what the English sources gave; finished lines are kept, so this can run again and again."""
    Z, end = load(WORK / "zh.json", {}), time.time() + minutes * 60
    for name in ("sep", "iep", "books", "qa", "reviews", "english"):
        cs = cards(name)
        need = list(dict.fromkeys(x for c in cs for x in [c["title"], *c["points"], *([c["when"]] if name == "reviews" else [])] if x not in Z))
        for a in range(0, len(need), 1500):
            if time.time() > end:
                break
            Z.update(fetch.translate_lines(need[a:a + 1500], budget=max(5, end - time.time())))
            dump(WORK / "zh.json", Z)
            print(f"{name}: {min(a + 1500, len(need))}/{len(need)} lines, {len(Z)} in all", file=sys.stderr, flush=True)


TAGS = {"Mathematics": "数学", "Physics": "物理", "Chemistry": "化学", "Space": "天文与太空", "Earth_and_environment": "地球与环境", "Biology": "生物", "Medicine_&_Health": "医学与健康", "Computing": "计算机与人工智能", "Engineering": "工程与技术",
        "Technology": "工程与技术", "Philosophy_and_religion": "宗教与神话", "Linguistics": "语言", "Literature": "艺术与文学", "Books": "艺术与文学", "Visual_arts*": "艺术与文学", "Visual_arts": "艺术与文学", "Performing_arts": "艺术与文学", "Films": "艺术与文学", "Music": "音乐",
        "Food_and_drink": "日常生活", "Sports": "日常生活", "Video_games": "日常生活", "Business_and_economics": "经济、商业和钱", "Education": "教育与传播", "History": "历史", "Military_and_warfare": "军事与战略", "Politics_and_government": "政治、法律和社会", "Society": "政治、法律和社会",
        "Transportation": "工程与技术", "Architecture": "艺术与文学", "Fashion": "日常生活", "Libraries_&_Information": "教育与传播", "Television": "艺术与文学", "Software": "计算机与人工智能", "Internet_culture": "计算机与人工智能"}


def bulk(most=16000):
    """Turn what wikidump.py sifted from Wikipedia's own bulk files into cards. Topics off the graded list get in when many languages wrote about them."""
    import gzip
    D = WORK / "bulk"
    W, C, extra = load(D / "want.json", {}), {}, []
    pic = {}
    for l in gzip.open(D / "pp.sql.gz", "rt", encoding="utf-8", errors="ignore"):
        if m := re.match(r"\((\d+),'page_image_free','((?:[^'\\]|\\.)*)'", l):
            if m[1] in W:
                pic[m[1]] = re.sub(r"\\(.)", r"\1", m[2])
    simple = lambda t: t.translate(fetch.T2S)
    for f in sorted(D.glob("out-*.jsonl")):
        for l in f.open(encoding="utf-8"):
            pid, title, text_, tags, cats, links = json.loads(l)
            pid = str(pid)
            en, langs, *more = W[pid]
            top = max(((v, k.split(".")[-1]) for k, v in tags.items() if not k.startswith("Geography") and k.split(".")[-1] in TAGS), default=(0, ""))
            if more and ("Culture.Biography.Biography*" in tags or any(k.startswith("Culture.Biography") for k in tags) or top[0] < 500 or top[1] in ("Sports", "Transportation") or re.search(r"州|縣|县|市鎮|市镇|機場|机场|国旗|國旗|国歌|國歌|国家足球|各年|\d年", simple(title + (cats or [""])[0]))
                         or re.match(r"[\d\s年月日公元前世纪紀-]+$|\w+语$", title)):
                continue
            x = re.sub(r"[（(][^（）()]{0,8}(?:語|语|文|拼音|IPA|英|法|德|拉丁)[^（）()]*(?:\([^()]*\)[^（）()]*)*[）)]", "", simple(text_))
            for c in library.cards([dict(pageid=pid, title=title, extract=x)], 5, 60 if not more else 90):
                c["title"] = simple(title)
                if n := pic.get(pid):
                    h, q = hashlib.md5(n.encode()).hexdigest(), urllib.parse.quote(n)
                    if re.search(r"\.(jpe?g|png|webp)$", n, re.I):
                        c["img"] = f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/960px-{q}"
                c["link"] = "https://zh.wikipedia.org/zh-cn/" + urllib.parse.quote(title.replace(" ", "_"))
                c["en"] = en
                if top[0] >= 500:
                    c["tag"] = TAGS[top[1]]
                if more:
                    extra.append((langs, title, c))
                else:
                    C[title] = c
    extra.sort(key=lambda x: -x[0])
    C.update((t, c) for _, t, c in extra[:most])
    dump(WORK / "wiki.json", C)
    print("wiki cards", len(C), "of them off the list", min(len(extra), most), "of", len(extra), file=sys.stderr)


SUBJECT = [(r"philosoph|ethic|logic(?!al warfare)|metaphys|epistem|aesthet", "哲学"), (r"relig|abraham|buddh|christ|islam|hindu|judais|tao|spiritual|mytholog|bible|theolog", "宗教与神话"),
           (r"math|precalc|algebra|geometr|calculus|theorem|statistic|probab|number|trigonom", "数学"), (r"physics|mechanic|particle|electromagn|thermo", "物理"), (r"chemi|element|compound", "化学"),
           (r"astronom|stellar|constellation|physical cosmolog|spaceflight|space|star|planet|galax|cosmo|celestial", "天文与太空"), (r"earth sc|hydrolog|oceanic|coastal|landform|sediment|crystallo|glaci|volcan|geolog|meteor|ocean|climat|weather|mineral|environment|sustainab", "地球与环境"),
           (r"lifespan|psycholog|emotion|perception|mental|personality|cognit|psychotherap|bias|manipul|persua|thought|human intelligence|self$|neurosc|interpersonal", "心理与头脑"), (r"medic|health|disease|drug|anatom|nurs|pharma|nutrition|surg", "医学与健康"),
           (r"comput|algorithm|data struct|artificial|machine learn|cryptog|software|programming|internet|information", "计算机与人工智能"), (r"militar|war(?!e)|weapon|strateg|tactic|peace", "军事与战略"),
           (r"microeconom|macroeconom|employment|bank|currenc|common trades|economi|financ|business|account|market|trade|entrepren|management|money|recession|stock|invest|industr", "经济、商业和钱"), (r"politic|law|government|public|rights|power|propagand|revolution|movement|feminis|anarch|marx|labour|ideolog|societ|social|sociolog", "政治、法律和社会"),
           (r"histor|ancient|empire|dynast|archaeo|classical|war", "历史"), (r"linguist|language|grammar|writing sys|alphabet", "语言"), (r"music|instrument|song|opera", "音乐"),
           (r"paint|art|architect|design|photograph|film|theat|liter|novel|poet|fiction|sculpt|dance|book|comic|video game", "艺术与文学"), (r"engineer|technolog|energy|transport|robot|manufactur|tool|material|aviation|electronic", "工程与技术"),
           (r"biolog|plant|animal|mammal|bird|fish|insect|evolution|genetic|ecolog|organism|microb|fung|reptile|cell", "生物"), (r"cuisine|confection|toys|furniture|interior|dogs|entertainment|other individual sports|team sports|combat sport|food|cook|drink|sport|game|cloth|household|everyday|famil|parent|martial|fitness|garden|travel|sexual|relation|recreation", "日常生活"), (r"educat|academ|journal|communic", "教育与传播")]
ZH_SUB = {"心理与脑科学": "心理与头脑", "经济": "经济、商业和钱", "量化金融": "经济、商业和钱", "个人理财": "经济、商业和钱", "职场": "经济、商业和钱", "政治": "政治、法律和社会", "法律": "政治、法律和社会", "天文": "天文与太空", "航天": "天文与太空", "地球科学": "地球与环境",
          "可持续": "地球与环境", "人工智能": "计算机与人工智能", "计算机科学": "计算机与人工智能", "信息安全": "计算机与人工智能", "密码学": "计算机与人工智能", "量子计算": "计算机与人工智能", "统计": "数学", "谜题": "数学", "科学史": "历史", "工程": "工程与技术", "电子": "工程与技术",
          "航空": "工程与技术", "神话": "宗教与神话", "佛学": "宗教与神话", "基督教": "宗教与神话", "伊斯兰教": "宗教与神话", "犹太教": "宗教与神话", "印度教": "宗教与神话", "圣经解读": "宗教与神话", "文学": "艺术与文学", "电影": "艺术与文学", "科幻": "艺术与文学", "写作": "艺术与文学", "世界设定": "艺术与文学",
          "英语": "语言", "拉丁文": "语言", "语言学习": "语言", "人际关系": "心理与头脑", "医学": "医学与健康", "健身": "医学与健康", "学术界": "教育与传播", "教学": "教育与传播", "育儿": "日常生活", "烹饪": "日常生活", "园艺": "日常生活", "野外": "日常生活", "旅行": "日常生活", "生活技巧": "日常生活", "国际象棋": "日常生活"}
TOPIC = {"People": "人物", "Geography": "地理", "History": "历史", "Arts": "艺术与文学", "Philosophy and religion": "哲学", "Everyday life": "日常生活", "Society and social sciences": "政治、法律和社会", "Biology and health sciences": "生物",
         "Physical sciences": "物理", "Technology": "工程与技术", "Mathematics": "数学"}


FIX = {"心理学": "心理与头脑", "情绪": "心理与头脑", "情感": "心理与头脑", "心智": "心理与头脑", "意识": "心理与头脑", "思想": "心理与头脑", "研究": "教育与传播", "书写": "语言", "语言": "语言", "海": "地球与环境", "战争": "军事与战略", "经济学": "经济、商业和钱", "贸易": "经济、商业和钱"}


def subject(topic, section="", tag=None):
    if topic in ("People", "Geography", "Mathematics"):
        return TOPIC[topic]
    for t in ("" if section in TOPIC else section, topic if topic not in TOPIC else ""):
        for r, name in SUBJECT:
            if t and re.search(r"\b(?:" + r + ")", t, re.I):
                return name
    return tag or TOPIC.get(topic, "概念")


NAMES = {"wiki": "维基百科", "wikien": "英文维基百科", "sep": "斯坦福哲学百科", "iep": "网络哲学百科", "openstax": "大学课本", "qa": "网友问答", "review": "学术综述"}


SIGN = dict(zip("alpha beta gamma delta epsilon varepsilon theta lambda mu nu pi rho sigma tau phi varphi psi omega eta zeta xi kappa chi Gamma Delta Theta Lambda Pi Sigma Phi Psi Omega".split(), "αβγδεεθλμνπρστφφψωηζξκχΓΔΘΛΠΣΦΨΩ"))
SIGN |= {"times": "×", "cdot": "·", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠", "approx": "≈", "sim": "~", "equiv": "≡", "pm": "±", "infty": "∞", "in": "∈", "notin": "∉", "subset": "⊂", "subseteq": "⊆", "cup": "∪", "cap": "∩", "to": "→", "rightarrow": "→", "longrightarrow": "→", "mapsto": "↦", "Rightarrow": "⇒", "implies": "⇒", "iff": "⇔", "leftrightarrow": "↔", "forall": "∀", "exists": "∃", "partial": "∂", "nabla": "∇", "sum": "∑", "prod": "∏", "int": "∫", "ldots": "…", "dots": "…", "cdots": "…", "circ": "°", "hbar": "ℏ", "ell": "ℓ", "langle": "⟨", "rangle": "⟩", "otimes": "⊗", "oplus": "⊕", "emptyset": "∅", "neg": "¬", "land": "∧", "lor": "∨", "wedge": "∧", "vee": "∨", "mid": "|", "propto": "∝", "quad": " ", "qquad": " ", "left": "", "right": "", "displaystyle": "", "textstyle": "", "big": "", "Big": "", "bigl": "", "bigr": ""}
UP, LOW = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ"), str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")


def tex(m):
    """A formula written in LaTeX, as plain characters a phone can show."""
    s = m if isinstance(m, str) else next(g for g in m.groups() if g is not None)
    for _ in range(4):
        s = re.sub(r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", s)
        s = re.sub(r"\\(?:math\w+|text\w*|operatorname|ce|pu|bm|boldsymbol|overline|bar|hat|vec|tilde|mbox)\s*\{([^{}]*)\}", r"\1", s)
        s = re.sub(r"\^\{([^{}]*)\}", lambda k: k[1].translate(UP) if re.fullmatch(r"[\d+\-n]+", k[1]) else f"^({k[1]})", s)
        s = re.sub(r"_\{([^{}]*)\}", lambda k: k[1].translate(LOW) if re.fullmatch(r"[\d+\-]+", k[1]) else f"_{k[1]}", s)
    s = re.sub(r"\^([\dn])", lambda k: k[1].translate(UP), s)
    s = re.sub(r"_(\d)", lambda k: k[1].translate(LOW), s)
    s = re.sub(r"\\([A-Za-z]+)\s?", lambda k: SIGN.get(k[1], k[1] + " "), s)
    return re.sub(r"\s+", " ", re.sub(r"\\[,;:! ]|\\\\|[{}&]|\\", " ", s)).strip()


def plain(s):
    """Wikipedia says each formula twice, once in letters and once in code: drop the code. Elsewhere, turn it into characters."""
    out, i = "", 0
    while (a := re.compile(r"\s*\{\\(?:display|text|script)style").search(s, i)):
        d, b = 0, s.index("{", a.start())
        for b in range(b, len(s)):
            d += {"{": 1, "}": -1}.get(s[b], 0)
            if not d:
                break
        out, i = out + s[i:a.start()], b + 1
    s = out + s[i:]
    s = re.sub(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)", tex, s, flags=re.S)
    return re.sub(r"\$([^$\n]*[\\^_{][^$\n]*|[A-Za-z][^$\s\u4e00-\u9fff]{0,12}|[^$\n\u4e00-\u9fff]{1,40}[=<>+][^$\n\u4e00-\u9fff]{1,40})\$", tex, s)


def say(c, Z):
    """Puts a card into Chinese with the finished translations; False while some line is still missing."""
    zh = [Z.get(p) for p in c["points"]]
    if not re.search("[\u4e00-\u9fff]", Z.get(c["title"], "")) or not all(zh):
        return False
    c["note"] = (c.get("note") or "") + f"中文是机器翻译，原题：{c['title']}"
    c["title"], c["points"] = Z[c["title"]], [re.sub(r"^最佳(?:答案|回答|答复)\s*[:：]\s*", "最受认可的回答：", p) for p in zh]
    return True


def build(per=160):
    """Everything collected so far, mixed and cut into files the phone loads one at a time."""
    import random
    rnd, T, Z, by = random.Random(7), load(TOPICS, {}), load(WORK / "zh.json", {}), {}
    seen = set()
    for name in ("wiki", "sep", "iep", "books", "qa", "reviews", "english"):
        for c in cards(name):
            if c["id"] in seen:
                continue
            c = dict(c)
            if name != "wiki":
                if not say(c, Z):
                    continue
            c["title"], c["points"] = plain(c["title"]), [q for q in map(plain, c["points"]) if q.strip()]
            if not c["points"]:
                continue
            v = T.get(c.pop("en", None))
            c["sub"] = ZH_SUB.get(c["when"], c["when"]) if name in ("qa", "sep", "iep") else subject(c["when"]) if name == "books" else subject(v[1], v[2], c.get("tag")) if v else c.get("tag", "概念")
            c.pop("tag", None)
            c["sub"] = FIX.get(c["title"], c["sub"])
            c["when"], c["pub"] = c["when"] if name == "qa" else Z.get(c["when"], c["sub"]).replace("小动物", "小动物医学") if name == "reviews" else c["sub"], NAMES[c["src"]]
            c["imp"] = {1: 7, 2: 7, 3: 6.5, 4: 6}.get(v[0], 5) if v else c["imp"]
            seen.add(c["id"])
            by.setdefault(c["sub"], []).append(c)
    # deal the subjects out like cards, each file getting its share of every one, the most essential first
    slots = []
    mix = {}
    for cs in by.values():
        for c in cs:
            mix.setdefault((c["sub"], c["src"]), []).append(c)          # and of every source
    for cs in mix.values():
        cs.sort(key=lambda c: -c["imp"] + rnd.random() * 1.5)
        slots += [((n + rnd.random()) / len(cs), c) for n, c in enumerate(cs)]
    out = [c for _, c in sorted(slots, key=lambda x: x[0])]
    files = [out[a:a + per] for a in range(0, len(out), per)]
    old = load(K / "meta.json", {})              # what evolve.py has added since is kept, after the rest
    more = [c for n in old.get("grown", []) for c in load(K / f"{n}.json", []) if c["id"] not in seen]
    extra = [more[a:a + per] for a in range(0, len(more), per)]
    for c in more:
        by.setdefault(c["sub"], []).append(c)
    files, out = files + extra, out + more
    for f in K.glob("*.json"):
        f.unlink()
    for n, f in enumerate(files):
        dump(K / f"{n}.json", f)
    dump(K / "index.json", [[f"{c['title']}\t{c['sub']}\t{c['pub']}" for c in f] for f in files])
    dump(K / "meta.json", {"n": len(files), "cards": len(out), "grown": list(range(len(files) - len(extra), len(files))), "subs": {k: len(v) for k, v in sorted(by.items(), key=lambda x: -len(x[1]))}})
    print(len(out), "cards in", len(files), "files", {k: len(v) for k, v in by.items()}, file=sys.stderr)


if __name__ == "__main__":
    globals()[sys.argv[1]](*map(int, sys.argv[2:3]))
