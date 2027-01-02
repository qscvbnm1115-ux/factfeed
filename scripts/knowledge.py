"""How a knowledge card is made: from Wikipedia, a research paper (OpenAlex) or a voted answer (Stack Exchange), and how its formulas and translation are written down."""
import hashlib, html, json, re, sys, time, urllib.error, urllib.parse, urllib.request
import enrich
from disk import dump, load  # noqa: F401  (evolve.py reads and writes through here)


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


text = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()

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


ZH_SUB = {"心理与脑科学": "心理与头脑", "经济": "经济、商业和钱", "量化金融": "经济、商业和钱", "个人理财": "经济、商业和钱", "职场": "经济、商业和钱", "政治": "政治、法律和社会", "法律": "政治、法律和社会", "天文": "天文与太空", "航天": "天文与太空", "地球科学": "地球与环境",
          "可持续": "地球与环境", "人工智能": "计算机与人工智能", "计算机科学": "计算机与人工智能", "信息安全": "计算机与人工智能", "密码学": "计算机与人工智能", "量子计算": "计算机与人工智能", "统计": "数学", "谜题": "数学", "科学史": "历史", "工程": "工程与技术", "电子": "工程与技术",
          "航空": "工程与技术", "神话": "宗教与神话", "佛学": "宗教与神话", "基督教": "宗教与神话", "伊斯兰教": "宗教与神话", "犹太教": "宗教与神话", "印度教": "宗教与神话", "圣经解读": "宗教与神话", "文学": "艺术与文学", "电影": "艺术与文学", "科幻": "艺术与文学", "写作": "艺术与文学", "世界设定": "艺术与文学",
          "英语": "语言", "拉丁文": "语言", "语言学习": "语言", "人际关系": "心理与头脑", "医学": "医学与健康", "健身": "医学与健康", "学术界": "教育与传播", "教学": "教育与传播", "育儿": "日常生活", "烹饪": "日常生活", "园艺": "日常生活", "野外": "日常生活", "旅行": "日常生活", "生活技巧": "日常生活", "国际象棋": "日常生活"}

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


WIKI_UA = "FactFeed/1.0 (personal news reader; python-urllib)"

EX = dict(prop="extracts|info|pageimages", piprop="thumbnail", pithumbsize=800, pilimit=20, inprop="varianttitles", exintro=1, explaintext=1, exlimit=20, variant="zh-cn")


def wiki(host, **q):
    q = {"format": "json", "formatversion": "2", "action": "query", **q}
    for k in range(8):
        try:
            r = urllib.request.Request(f"https://{host}/w/api.php?" + urllib.parse.urlencode(q), headers={"User-Agent": WIKI_UA})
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
