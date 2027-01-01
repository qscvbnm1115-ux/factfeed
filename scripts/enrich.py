"""Give every card something to read: a longer excerpt and a picture from the original page.

Excerpts stay well short of the article (about 700 Chinese characters) and always sit above a link to the original.
Pages already read come from data/articles.json, so each run only visits new links.
"""
import html, json, re, sys, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "data" / "articles.json"
ZH_MAX, EN_MAX = 720, 1900
BOILER = re.compile(
    r"版权|版權|著作權|未經授權|未经授权|责任编辑|責任編輯|编辑[:：]|記者爆料|延伸閱讀|延伸阅读|相关阅读|相關新聞|更多新聞|更多報導|點我|点击|下載.{0,6}APP|下载.{0,8}客户端|加入.{0,8}(好友|LINE|Telegram)|"
    r"訂閱|订阅|扫码|掃碼|關注我們|关注我们|來源[:：]|来源[:：]|圖／|图源|圖／|（圖|▲|▼|ICP|備案|备案|廣告|广告合作|不得轉載|转载|本文来自|作者[:：]|原標題|原标题|免责声明|免責聲明|投資有風險|"
    r"cookie|subscribe|newsletter|sign up|log in|all rights reserved|©|copyright|advertisement|read more|click here|follow us|share this|related (?:stories|articles)|"
    r"your browser|javascript|terms of (?:use|service)|privacy policy|getty images|photo:|image:|contributed to this report|reporting by|editing by|whatsapp|download the app|this article was", re.I)


def decode(b):
    m = re.search(rb"charset=[\"']?([\w-]+)", b[:3000], re.I)
    enc = (m.group(1).decode() if m else "utf-8").lower()
    return b.decode({"gb2312": "gb18030", "gbk": "gb18030"}.get(enc, enc) if enc.isascii() else "utf-8", "ignore")


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", s)))).strip()


def picture(page, url):
    for pat in (r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::url)?|twitter:image)["\'][^>]*content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image|twitter:image)["\']'):
        m = re.search(pat, page, re.I)
        if m:
            return pic(urllib.parse.urljoin(url, html.unescape(m.group(1)).strip()))
    return ""


def pic(u):
    """Only real https photos: no logos, placeholders or tracking pixels."""
    u = (u or "").strip().replace("http://", "https://", 1)
    if not u.startswith("https://") or re.search(r"logo|noimg|no_image|default|placeholder|blank|favicon|avatar|\.svg|sprite|share[-_]?(?:img|image|icon)|fb_image", u, re.I):
        return ""
    u = re.sub(r"(ichef\.bbci\.co\.uk/ace/standard)/\d+/", r"\1/800/", u)
    if "bing.com/th?id=" in u:
        u = re.sub(r"&(?:w|h|c|rs|qlt)=[^&]*", "", u)     # a fixed size makes Bing add white borders
    return u[:600]


def paragraphs(page):
    """The article's own opening paragraphs, up to the excerpt limit."""
    page = re.sub(r"<!--.*?-->|<(script|style|nav|footer|aside|figure|figcaption|form|noscript|button|header)\b[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    best = []
    for area in re.findall(r"<article\b[^>]*>(.*?)</article>", page, re.S | re.I)[:3] + re.findall(r"<main\b[^>]*>(.*?)</main>", page, re.S | re.I)[:1] + [page]:
        got = [text(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", area, re.S | re.I)]
        got = keep(got)
        if sum(map(len, got)) > sum(map(len, best)) * 1.6:
            best = got
        if sum(map(len, best)) > 350:
            break
    return best


def keep(ps):
    out, size = [], 0
    for p in ps:
        zh = len(re.findall(r"[\u4e00-\u9fff]", p)) > len(p) * 0.3
        if len(p) < (16 if zh else 50) or BOILER.search(p) or p in out or not re.search(r"[。！？.!?」”\"…）)]$", p):
            continue
        cap = ZH_MAX if zh else EN_MAX
        if size + len(p) > cap:
            if size < cap * 0.5:       # one very long paragraph: end on a full sentence
                cut = p[:cap - size]
                k = max(cut.rfind(c) for c in ("。", "！", "？", ". "))
                if k > 60:
                    out.append(cut[:k + 1])
            break
        out.append(p)
        size += len(p)
    return out


def article(page):
    for m in re.finditer(r'"articleBody"\s*:\s*("(?:[^"\\]|\\.)*")', page):
        try:
            t = html.unescape(re.sub(r"<[^>]+>", "\n", json.loads(m.group(1), strict=False)))
        except ValueError:
            continue
        ps = [x.strip() for x in re.split(r"\n+", t) if x.strip()]
        if len(ps) < 3:                # one block of text: break it into readable paragraphs
            ps, cur = [], ""
            for s in re.split(r"(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z\"“])", t):
                cur += s if re.search(r"[\u4e00-\u9fff]", s) else s + " "
                if len(cur) > (110 if re.search(r"[\u4e00-\u9fff]", cur) else 320):
                    ps.append(cur.strip()); cur = ""
            ps.append(cur.strip())
        ps = keep(ps)
        if sum(map(len, ps)) > 160:
            return ps
    return paragraphs(page)


def readme(md):
    md = re.sub(r"```.*?```|<!--.*?-->", " ", md, flags=re.S)
    ps = []
    for b in re.split(r"\n\s*\n", md):
        b = b.strip()
        if not b or b[0] in "#|<![>`" or re.match(r"[-*+=]{3}", b):
            continue
        b = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>", " ", b)
        b = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", b)
        lines = [re.sub(r"[*_`]", "", re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "· ", l)).strip() for l in b.split("\n")]
        ps += [x if x[-1:] in ".!?。" else x + "." for x in ([" ".join(lines)] if not lines[0].startswith("·") else lines[:6]) if len(x) > 40]
    return keep(ps)[:8]


def run(items, get, budget=170, most=5000):
    """Sets body[] (excerpt) and img on items. Never raises: a page that cannot be read just keeps its feed summary."""
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    skip = {"voices", "pod", "rules", "poly", "quake", "launch", "hot", "bsky", "otd", "stats", "mkt", "twco", "tube", "tubezh", "hn", "skyp", "toot", "lemmy", "ptt", "ghrel", "truth"}
    todo = [i for i in sorted(items, key=lambda i: -i.get("imp", 5)) if i["src"] not in skip and i["link"] not in cache][:most]
    t0, gates, lock = time.time(), {}, threading.Lock()

    def one(i):
        u = i["link"]
        host = urllib.parse.urlsplit(u).netloc
        with lock:
            gate = gates.setdefault(host, [threading.Semaphore(3), 0])
        if time.time() - t0 > budget or gate[1] >= 6:     # give up on a site after six failures in a row
            return
        with gate[0]:
            if time.time() - t0 > budget or gate[1] >= 6:
                return
            try:
                if i["src"] == "github":
                    raw = get("https://raw.githubusercontent.com/" + u.split("github.com/")[1] + "/HEAD/README.md", 10).decode("utf-8", "ignore")
                    cache[u] = {"b": readme(raw)}
                    return
                page = decode(get(u, 10)[:3_000_000])
                cache[u] = {"b": article(page), "p": picture(page, u)}
                gate[1] = 0
            except Exception as e:
                gate[1] += 1
                if getattr(e, "code", 0) in (401, 403, 404, 410, 451):
                    cache[u] = {}
    with ThreadPoolExecutor(32) as ex:
        list(ex.map(one, todo))
    n = 0
    for i in items:
        c = cache.get(i["link"]) or {}
        b = c.get("b") or []
        have = sum(map(len, i["points"]))
        if sum(map(len, b)) > max(140, have * 0.9):
            i["body"] = b
            n += 1
            flat = re.sub(r"\W", "", "".join(b))
            i["dup"] = any(re.sub(r"\W", "", p)[:24] in flat for p in i["points"])
        if c.get("p") and not i.get("img"):
            i["img"] = c["p"]
    live = {i["link"] for i in items}
    CACHE.write_text(json.dumps({k: v for k, v in cache.items() if k in live}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"excerpts: {n}/{len(items)} cards, {sum(bool(i.get('img')) for i in items)} pictures, visited {len(todo)} pages in {time.time() - t0:.0f}s", file=sys.stderr)
