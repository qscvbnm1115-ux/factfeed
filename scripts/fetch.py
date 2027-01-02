#!/usr/bin/env python3
"""Fetch fact-first news from the sources in the reading guide and write data/feed.json.

Standard library only, so it runs on GitHub Actions with no install step.
Each source lists candidate feeds; the first ones that answer are used.
Items whose title marks them as opinion or analysis are dropped (the 篩選原則).
"""
import email.utils, gzip, hashlib, math, html, json, os, re, sys, time, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

UA = "Mozilla/5.0 (compatible; FactFeedBot/1.0)"
OUT = Path(__file__).resolve().parent.parent / "data" / "feed.json"
PER_SOURCE = 120         # per source, after filtering
MAX_AGE_H = 72

# Bing News RSS carries each article's lead (the "重点") and a link to the original page.
# It returns ~10 results per page, so every outlet gets several sections x pages, newest first.
EN_SECTIONS = ["", "world", "business", "markets", "economy", "technology", "politics", "China", "Asia", "Europe", "Middle East"]
ZH_SECTIONS = ["", "经济", "国际", "社会", "科技", "政策", "发布"]
PAGES = (1, 11, 21)


def bing(site, lang="en", words="", first=1):
    q = f"site:{site} {words}".strip()
    mkt = "&setlang=zh-cn" if lang == "zh" else "&setlang=en-us"
    return ("https://www.bing.com/news/search?format=rss&qft=sortbydate%3d%221%22&first=" + str(first)
            + "&q=" + urllib.parse.quote(q) + mkt)


def bsections(site, lang="en", sections=None):
    secs = sections if sections is not None else (ZH_SECTIONS if lang == "zh" else EN_SECTIONS)
    return [bing(site, lang, w, f) for w in secs for f in PAGES]


def bing_web(words, lang):
    return ("https://www.bing.com/news/search?format=rss&qft=interval%3d%227%22&q=" + urllib.parse.quote(words)
            + {"zh": "&setlang=zh-cn", "tw": "&setlang=zh-tw"}.get(lang, "&setlang=en-us"))


CNA = "https://feeds.feedburner.com/rsscna/"
SOURCES = [
    dict(id="cna", name="中央社", lang="zh", topic="國內／兩岸", feeds=[
        CNA + k for k in ("politics", "mainland", "intworld", "finance", "social", "technology",
                          "lifehealth", "local", "culture", "sport")]),
    dict(id="reuters", name="Reuters", lang="en", topic="全球", feeds=bsections("reuters.com")),
    dict(id="ap", name="AP", lang="en", topic="全球", feeds=bsections("apnews.com")),
    dict(id="xinhua", name="新华网", lang="zh", topic="官方通稿", feeds=bsections("news.cn", "zh")),
    dict(id="cls", name="财联社", lang="zh", topic="财经快讯", feeds=
         bsections("cls.cn", "zh", ["", "A股", "港股", "美股", "公告", "央行", "经济"])),
    dict(id="bloomberg", name="Bloomberg", lang="en", topic="市场", feeds=[
        "https://feeds.bloomberg.com/" + k + "/news.rss" for k in ("markets", "economics", "politics", "technology")]
        + bsections("bloomberg.com", sections=["", "markets", "economy", "technology", "politics", "China", "Asia"])),
    dict(id="snopes", name="Snopes", lang="en", topic="谣言核查", feeds=[
        "https://www.snopes.com/feed/", "https://www.snopes.com/fact-check/feed/"]
        + bsections("snopes.com", sections=["", "fact check"])),
    dict(id="politifact", name="PolitiFact", lang="en", topic="言论查核", feeds=[
        "https://www.politifact.com/rss/all/"] + bsections("politifact.com", sections=["", "fact-check"])),
    dict(id="horizon", name="Horizon", lang="zh", topic="AI 科技日报", feeds=["horizon:"]),
    dict(id="stats", name="国家统计局", lang="zh", topic="统计数据", feeds=[
        "stats:https://www.stats.gov.cn/sj/zxfb/", "stats:https://www.stats.gov.cn/sj/zxfb/index_1.html"]),
]
import enrich, grown
import desk
from disk import dump, load as read
import sources as more  # noqa: E402  (world media, whole-web search, forecasts, trends)
import local, voices
SOURCES += more.rss(bing_web)
TIER = {"reuters": 5.5, "ap": 5.5, "cna": 5, "xinhua": 5, "bloomberg": 5, "cls": 4.5, "stats": 5.5,
        "snopes": 5, "politifact": 5, "horizon": 5, "webzh": 4, "weben": 4, "twweb": 4.5, "labour": 5, "labouren": 5, "parl": 5, "parlen": 5, "leaders": 5, "leadersen": 5, "udn": 5, "ltn": 5, "futzh": 4.5, "futen": 4.5, "sspai": 3.5, "ithome": 4}
BIG = re.compile(r"(地震|海嘯|海啸|颱風|台风|爆炸|空襲|空袭|戰爭|战争|停火|死亡|遇難|遇难|罹難|選舉|选举|總統|总统|央行|降息|升息|加息|"
                 r"關稅|关税|制裁|失業|失业|股市|崩|暴跌|政變|政变|導彈|导弹|核|疫情|"
                 r"earthquake|tsunami|typhoon|hurricane|explosion|strike|war\b|ceasefire|killed|dead|election|president|"
                 r"central bank|rate cut|rate hike|tariff|sanction|inflation|unemployment|missile|nuclear|coup|outbreak)", re.I)

FORECAST = re.compile(r"预测|预计|预期|展望|前景|趋势|未来|有望|或将|料将|将达|民调|看涨|看跌|forecast|outlook|predict|project(?:ed|ion)|expect|"
                      r"poll|future|by 20[3-9]\d|will ", re.I)
WEB = (*local.LANGS, "money", "moneytw", "moneyen", "webzh", "weben", "futzh", "futen", "sweep", "twweb", "labour", "labouren", "parl", "parlen", "evwzh", "evwen", "leaders", "leadersen", *(f"tw{n:02d}" for n in range(22)))   # cards from many publishers: show the publisher, not the query
OPINION = re.compile(
    r"(分析|評論|评论|觀點|观点|社論|社论|專欄|专栏|解讀|解读|時評|时评|快評|快评|深度|"
    r"\bopinion\b|\banalysis\b|\bcommentary\b|\bcolumn\b|\beditorial\b|breakingviews|"
    r"\bexplainer\b|\bpodcast\b|\bvideo\b|\bquiz\b|\bview:)", re.I)
SUBJECTIVE = ["由此可見", "由此可见", "顯然", "显然", "應該", "应该", "恐怕", "或將", "或将",
              "obviously", "clearly", "should", "likely", "may", "could"]
NUM = re.compile(r"(?:[$¥€£]\s?)?\d[\d,.]*\s?(?:%|％|億|亿|萬|万|兆|元|美元|人民幣|人民币|"
                 r"bln|billion|million|mln|trillion|percent|bps|個百分點|个百分点|名|人|起|架|艘)")


def get(url, timeout=20, form=None):
    head = {"User-Agent": UA, "Accept": "*/*"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(url, headers=head, data=form)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
    return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b


def clean(s):
    s = s or ""
    while (n := html.unescape(re.sub(r"</?[A-Za-z!][^>]*>", " ", s))) != s:      # some feeds escape their escapes
        s = n
    s = re.sub(r"\*\*|__|(?:^|\s)#{1,4}\s|(?:^|\s)>\s|^\s*原标题[：:]|正文内容\s", " ", s)     # markdown and page furniture
    return re.sub(r"\s+", " ", s).strip()


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        d = None
        for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                d = datetime.strptime(s.replace(".000", ""), f)
                break
            except ValueError:
                pass
    if d and d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def tag(e):
    return e.tag.rsplit("}", 1)[-1]


def child(e, name):
    for c in e:
        if tag(c) == name:
            return c
    return None


def text(e, name):
    c = child(e, name)
    return (c.text or "") if c is not None else ""


def parse_feed(raw, src):
    root = ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", raw))
    out = []
    for it in root.iter():
        t = tag(it)
        if t not in ("item", "entry"):
            continue
        title = clean(text(it, "title"))
        link = text(it, "link").strip()
        if not link:
            l = child(it, "link")
            link = l.get("href", "") if l is not None else ""
        desc = text(it, "description") or text(it, "summary") or text(it, "encoded") or text(it, "content")
        date = parse_date(text(it, "pubDate") or text(it, "published") or text(it, "updated") or text(it, "date"))
        if "bing.com/news/apiclick" in link:
            u = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url")
            link = u[0] if u else link
        if not re.match(r"https?://", link) or re.search(r"/video/|/videos?/|/podcasts?/|/live/", link):
            continue
        is_gnews = "news.google.com" in link
        if is_gnews:
            # "Headline - Reuters": drop the outlet suffix; the description only repeats the title
            title = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", title)
            desc = ""
        img = ""
        for e in it.iter():            # media:thumbnail, media:content, enclosure, <image>, News:Image
            n = tag(e)
            if n in ("thumbnail", "enclosure") or (n == "content" and e.get("url")):
                if n == "thumbnail" or "image" in (e.get("type") or e.get("medium") or "image"):
                    img = e.get("url") or img
            elif n == "ImageMaxWidth" and (e.text or "").isdigit() and int(e.text) < 420:
                img = ""             # a logo or a thumbnail, not a photo
            elif n.lower() == "image" and (e.text or "").strip().startswith("http"):
                img = e.text.strip()
        out.append(dict(title=title, link=link, summary=clean(clean(desc)), date=date, pub=clean(text(it, "Source")), img=enrich.pic(img)))
    return out


def parse_cls(raw):
    data = json.loads(raw)
    rows = (data.get("data") or {}).get("roll_data") or []
    out = []
    for r in rows:
        content = clean(r.get("content") or r.get("brief") or "")
        title = clean(r.get("title") or "")
        m = re.match(r"^【([^】]{4,80})】(.*)$", content)
        if not title and m:
            title, content = m.group(1), m.group(2)
        if not title:
            title = content[:48] + ("…" if len(content) > 48 else "")
        ts = r.get("ctime")
        out.append(dict(title=title, summary=content,
                        link=r.get("shareurl") or f"https://www.cls.cn/detail/{r.get('id')}",
                        date=datetime.fromtimestamp(ts, timezone.utc) if ts else None))
    return out


def parse_stats(raw, base):
    page = raw.decode("utf-8", "ignore")
    out = []
    for href, title in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*title=["']([^"']+)["']""", page):
        d = re.search(r"/(\d{4})(\d{2})/t(\d{4})(\d{2})(\d{2})_", href)
        if not d:
            continue  # navigation link, not a release
        date = datetime(int(d.group(3)), int(d.group(4)), int(d.group(5)), tzinfo=timezone.utc)
        out.append(dict(title=clean(title), summary="", link=urllib.parse.urljoin(base, href), date=date))
    return out


HORIZON_RAW = "https://raw.githubusercontent.com/Thysrael/Horizon/gh-pages/_posts/{}-summary-zh.md"


def fetch_horizon(now):
    """Items from Horizon's daily Chinese briefing (github.com/Thysrael/Horizon, MIT).

    Each '### [title](link) ⭐️ 9.0/10' block becomes one card; its 「背景」「影响」「社区讨论」
    paragraphs are kept apart from the summary because they are AI interpretation, not reported fact.
    """
    from datetime import timedelta
    out = []
    for back in range(7):
        day = (now - timedelta(days=back)).strftime("%Y-%m-%d")
        try:
            md = get(HORIZON_RAW.format(day)).decode("utf-8", "ignore")
        except Exception:
            continue
        date = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        for block in re.split(r"\n(?=### \[)", md)[1:]:
            m = re.match(r"### \[(.+?)\]\((\S+?)\)\s*⭐️\s*([\d.]+)/10", block)
            if not m:
                continue
            body = block.split("<details>")[0]
            paras = [p.strip() for p in re.split(r"\n\s*\n", body)[1:] if p.strip() and p.strip() != "---"]
            summary = next((p for p in paras if not p.startswith(("**「", "**标签"))
                            and not re.search(r"\d+月\d+日 \d{2}:\d{2}", p)), "")
            ai = {}
            for p in paras[1:]:
                k = re.match(r"\*\*「(.+?)」\*\*\s*(.+)", p, re.S)
                if k:
                    ai[k.group(1)] = clean(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", k.group(2)))[:500]
            origin = next((clean(re.sub(r"\[([^\]]+)\]\([^)]+\)", "", p)).strip(" ·") for p in paras[:3]
                           if re.search(r"\d+月\d+日 \d{2}:\d{2}", p)), "")
            origin = origin.replace("\\_", "_")
            tags = re.findall(r"`#([^`]+)`", block)
            t = re.search(r"(\d+)月(\d+)日 (\d{2}):(\d{2})", origin)
            when = date
            if t:
                try:
                    when = datetime(date.year, int(t.group(1)), int(t.group(2)), int(t.group(3)), int(t.group(4)),
                                    tzinfo=timezone(timedelta(hours=8)))
                    if when > now + timedelta(days=1):      # the line gives no year: in January, December was last year
                        when = when.replace(year=when.year - 1)
                except ValueError:
                    pass
            out.append(dict(title=clean(m.group(1)), link=m.group(2), summary=clean(summary), date=when,
                            score=float(m.group(3)), ai=ai, tags=tags[:5], origin=origin))
    return out


def stats_lead(item):
    """A release's own first paragraphs, so statistics cards carry their key figures too."""
    try:
        page = get(item["link"], 15).decode("utf-8", "ignore")
    except Exception:
        return
    page = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    paras = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S)]
    paras = [p for p in paras if not re.search(r"[{};]\s*$|^\.|text-align", p)]
    paras = [p for p in paras if len(p) > 25 and not re.search(r"版权|ICP|地址：|电话|附件|责任编辑", p)]
    item["summary"] = " ".join(paras[:4])


def tidy(t):
    t = re.sub(r"^\d{1,2}:\d{2}(:\d{2})?\s*", "", t)          # CLS clock stamp
    t = re.sub(r"^财联社\d{1,2}月\d{1,2}日电[，,]\s*", "", t)   # CLS dateline
    return t.strip()


def junk(t):
    """Navigation links and page titles that fallback feeds sometimes return."""
    if re.search(r"Profile and Biography|Company Profile|Stock Price|Stock Quote|\bQuote\b|Bloomberg Markets$|"
                 r"【海报】|投教|直播回放|^图集|招聘|优惠码|折扣|特价|包邮|到手价|现价\s*[$¥￥\d]|\d+\s*ml\s*[×x*]\s*\d|promo code|coupon|best deals", t, re.I):
        return True
    return (len(t) < 8 or t.startswith(("-", "–")) or re.search(r"\bPage \d+|第\s*\d+\s*页|^首页|^Home\b", t, re.I)
            or re.fullmatch(r"[\w\s]{0,6}(PolitiFact|Snopes|国家统计局)[\w\s]{0,6}", t))


def sentences(s):
    parts = re.split(r"(?<=[。！？!?；;؟।۔])\s*|(?<![ .][A-Z][.])(?<!Mr[.])(?<!Dr[.])(?<!St[.])(?<!Mrs[.])(?<=[.])\s+(?=[A-Z\"“])", s)
    return [p.strip() for p in parts if len(p.strip()) > 8]


def outline(item):
    """Turn a summary into the outline card: up to six key lines plus the numbers in it."""
    s = re.sub(r"\s*(\.\.\.|…)$", "…", re.sub(r"\s*The post .{5,200} (?:first )?appeared first on .*$|\s*The post .{5,200} first appeared on .*$", "", item["summary"]))
    if s.startswith(item["title"]):
        s = s[len(item["title"]):].strip(" ：:-—")
    pts = []
    for p in sentences(s):
        if p == item["title"] or p in pts:
            continue
        pts.append(p if len(p) <= 420 else p[:418] + "…")
        if len(pts) == 6:
            break
    nums = []
    for n in NUM.findall(item["title"] + " " + s):
        n = n.strip()
        if n not in nums and not re.fullmatch(r"\d{1,2}\s?(?:名|人|起)", n):
            nums.append(n)
    subj = sorted({w for w in SUBJECTIVE if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])",
                                                      item["title"] + " " + s, re.I)})
    return pts, nums[:4], subj


LIMITED = []


def translate(lines):
    """Any language -> Simplified Chinese via Google Translate's public endpoint; one request per item."""
    q = "\n".join(l.replace("\n", " ") for l in lines)
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=zh-CN&dt=t"
    form = ("q=" + urllib.parse.quote(q)).encode()     # in the body: Hindi or Arabic would make the address too long
    for attempt in range(4):
        if LIMITED:
            return None
        try:
            time.sleep(0.15)
            seg = json.loads(get(url, 15, form))[0]
            out = "".join(x[0] for x in seg if x and x[0]).split("\n")
            return [o.strip() for o in out] if len(out) == len(lines) else None
        except Exception as e:
            if getattr(e, "code", 0) == 429:      # asked to slow down: stop for the rest of this run, the next one picks up what is left
                if not LIMITED:
                    print("  translator asks us to slow down; leaving the rest for the next run", file=sys.stderr)
                LIMITED.append(1)
                return None
            if attempt == 3:
                print(f"  translator: {str(e)[:80]}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    return None


CACHE = OUT.parent / "translations.json"   # kept between runs by actions/cache


def fix_zh(en, zh):
    """Google renders a military "strike" as 罢工 (labour strike)."""
    if re.search(r"\bLLMs?\b", en):         # the degree, to the translator; the language model, in this feed
        zh = re.sub(r"法学硕士(?:学位)?|法學碩士", "大模型", zh)
    if re.search(r"\bagent(?:s|ic)?\b", en, re.I) and re.search(r"\bAI\b|LLM|model", en):
        zh = re.sub(r"(AI|人工智能)\s*(?:代理商|代理人|代理|特工)", "AI 智能体", zh)
    if "前锋" in zh and re.search(r"\bstrikers\b", en, re.I) and not re.search(r"goal|club|football|soccer|league|transfer|cup\b", en, re.I):
        zh = zh.replace("前锋", "罢工工人")
    if "罢工" in zh and re.search(r"\bstrikes?\b", en, re.I) and not re.search(r"union|worker|labou?r|walkout|staff|pay\b|wage|bandh", en, re.I) \
            and re.search(r"military|missile|drone|air|bomb|attack|Cuba|Iran|Israel|Ukrain|Russia|Gaza|Pentagon|troops", en, re.I):
        return zh.replace("大罢工", "袭击").replace("罢工", "袭击")
    return zh


def translate_lines(need, budget=600):
    """{line: Chinese}. Stops starting new batches once the time budget is spent; the next run picks up the rest."""
    batches, cur, size = [], [], 0
    for l in need:
        if cur and (size + len(l) > 3500 or len(cur) >= 40):
            batches.append(cur); cur, size = [], 0
        cur.append(l); size += len(l) + 1
    if cur:
        batches.append(cur)
    t0, refused = time.time(), []

    def work(batch):
        if time.time() - t0 > budget or LIMITED or len(refused) >= 4:      # four refusals in a row: the translator wants a rest, the next run picks up what is left
            return []
        zh = translate(batch)
        if zh is None and not translate(["Good morning."]):      # not a line count out of step, but no answer at all
            refused.append(1)
            return []
        refused.clear()
        if zh is None and len(batch) > 1:  # line count got out of step: fall back to halves
            mid = len(batch) // 2
            return work(batch[:mid]) + work(batch[mid:])
        return list(zip(batch, zh)) if zh else []

    from concurrent.futures import ThreadPoolExecutor
    out = {}
    with ThreadPoolExecutor(3) as ex:
        for pairs in ex.map(work, batches):
            out.update((en, fix_zh(en, zh)) for en, zh in pairs)
    return out


def add_translations(items, langs, prune=True):
    """Translate English cards in batches; lines already translated in earlier runs come from the cache."""
    cache = {k: v for k, v in read(CACHE, {}).items() if v}
    todo = [i for i in items if langs[i["src"]] != "zh"]
    todo.sort(key=lambda i: -(i.get("imp") or TIER.get(i["src"], 5)))
    lines = lambda i: [i["title"], *i["points"], *i.get("body", [])]
    need, t0 = {}, time.time()
    for i in todo:
        for l in lines(i):
            if l not in cache:
                need.setdefault(langs[i["src"]], {})[l] = 1
    for lang in sorted(need, key=lambda g: g != "en"):      # one language per request, or the automatic detection mixes them up
        cache.update((k, v) for k, v in translate_lines(list(need[lang]), budget=max(0, 230 - (time.time() - t0))).items() if v)
    need = [l for g in need.values() for l in g]
    for i in todo:
        if i["title"] in cache:
            i["title_zh"] = fix_zh(i["title"], cache[i["title"]])
            i["points_zh"] = [fix_zh(p, cache.get(p, p)) for p in i["points"]]
        if i.get("body"):
            i["body_zh"] = [fix_zh(p, cache[p]) for p in i["body"] if p in cache]
            if len(i["body_zh"]) < len(i["body"]) * 0.6:
                del i["body_zh"], i["body"]      # not translated yet: the next run picks it up
    keep = {l for i in todo for l in lines(i)} if prune else cache.keys()
    dump(CACHE, {k: v for k, v in cache.items() if k in keep})
    print(f"translated {sum('title_zh' in i for i in todo)}/{len(todo)} English items "
          f"({len(need)} new lines)", file=sys.stderr)


# generic words that show up in every day's headlines and say nothing about which story is hot
STOP = set("""特朗 朗普 安全 公司 政府 人工 智能 工智 增长 经济 企业 科技 支持 事件 月日 市场 上涨 下跌 持续 关系 报告 数据 投资
机构 美国 中国 国家 全国 发展 表示 宣布 今年 明年 新闻 国际 全球 美元 亿元 万元 年月 发布 进行 推进 加强 工作 问题 部门 合作
以来 首次 计划 项目 行业 产业 服务 社会 管理 建设 系统 平台 技术 研究 政策 主席 总统 官员 领导 会议 会谈 方面 地区 城市 当地 造成 死亡 袭击 大利 尼亚 利亚 地利 发生 警方 调查 致命 最高 正在
指数 股价 收盘 开盘 价格 交易 资金 银行 金融 证券 基金 股票 公告 业绩 同比 环比 一个 这个 他们 我们 可能 已经 需要 认为 继续
面临 遭到 之后 之前 因为 由于 最新 重要 主要 相关 有关 情况 方式 成为 提供 获得 达到 超过 不会 没有 消息 媒体 报道 记者 网友
视频 照片 图片 文章 第一 网络 增加 加值 值占 比重 占比 重为 使用 普对 朗普 世界 今天 昨天 周一 周二 周三 周四 周五 周六 周日 国内 全面 高质 质量 文化 人民 公布 举行""".split())


def heat(items):
    """Topic heat: for each card, how many different sources carry its most widely shared headline word."""
    def bigrams(t):
        h = re.sub(r"[^\u4e00-\u9fff]", "", t)
        return {h[k:k + 2] for k in range(len(h) - 1)} - STOP
    grams = [bigrams(i.get("title_zh") or i["title"]) for i in items]
    srcs, cnt = {}, {}
    for i, g in zip(items, grams):
        if i["src"] in WEB or i.get("kind") not in (None, "新闻"):
            continue   # only news outlets count, or any common word would look hot
        for b in g:
            srcs.setdefault(b, set()).add(i["src"])
            cnt[b] = cnt.get(b, 0) + 1
    for i, g in zip(items, grams):
        best = max((b for b in g if b in srcs), key=lambda b: (len(srcs[b]), cnt[b]), default=None)
        if best and len(srcs[best]) >= 8 and i.get("kind") in (None, "新闻", "核查"):
            i["heat"], i["hot"] = len(srcs[best]), best


def tokens(title):
    t = title.lower()
    words = {w for w in re.findall(r"[a-z][a-z'-]{3,}", t)} - {
        "says", "said", "with", "from", "that", "this", "after", "over", "will", "have", "amid", "into", "more"}
    han = re.sub(r"[^\u4e00-\u9fff]", "", t)
    return words | {han[i:i + 2] for i in range(len(han) - 1)}


T2S = str.maketrans(*(Path(__file__).resolve().parent.parent / "data" / "t2s.txt").read_text(encoding="utf-8").split("\n"))


def family(i, name):
    """One newsroom under several feed names counts once."""
    n = name.lower()
    for k, v in (("bbc", "bbc"), ("德国之声", "dw"), ("dw", "dw"), ("reuters", "reuters"), ("路透", "reuters"), ("associated press", "ap"), ("ap news", "ap"),
                 ("bloomberg", "bloomberg"), ("彭博", "bloomberg"), ("新华", "xinhua"), ("中央社", "cna"), ("财联社", "cls"), ("abc news", "abc")):
        if n.startswith(k):
            return v
    return n if i.get("pub") else i["src"]


def cross_check(items, names):
    """驗證原則: name the other outlets reporting the same story, and fold near-identical web copies into one card."""
    once, uniq = set(), []            # several searches return the same article: keep the first, most specific group
    for i in items:
        if i["link"] in once or (i["src"] in WEB and i["title"] in once):
            continue
        once |= {i["link"], i["title"]}
        uniq.append(i)
    items = uniq
    toks = [tokens((i.get("title_zh") or i["title"]).translate(T2S)) for i in items]   # compare in simplified Chinese so all languages meet
    who = [i.get("pub") or names[i["src"]] for i in items]
    fam = [family(i, w) for i, w in zip(items, who)]
    cited = [more.cites(i) for i in items]
    index = {}
    for n, t in enumerate(toks):
        if items[n]["src"] not in ("hot", "otd", "poly", "launch"):
            for k in t:
                index.setdefault(k, []).append(n)
    gone = set()
    order = sorted(range(len(items)), key=lambda n: items[n]["src"] in WEB)   # original outlets keep their card
    also = [set() for _ in items]
    for a in order:
        if a in gone or items[a]["src"] in ("hot", "otd", "poly", "launch"):
            continue
        common = {}
        for k in toks[a]:
            if len(index[k]) < 400:
                for b in index[k]:
                    common[b] = common.get(b, 0) + 1
        for b, inter in common.items():
            lo, hi = sorted((len(toks[a]), len(toks[b])))
            if b == a or b in gone or fam[a] == fam[b] or inter < 4 or inter / lo < 0.6 or inter / hi < 0.4:
                continue
            # a copy of the same agency's copy is not a second witness
            if inter / hi < 0.9 and not (fam[a] in cited[b] or fam[b] in cited[a] or cited[a] & cited[b]):
                also[a].add(who[b])
            if (inter / hi >= 0.6 and items[b]["src"] in WEB) or inter / hi >= 0.9:
                gone.add(b)
    # 见伪: point a story at the fact-check about the same claim (looser match, worded as "looked into a related claim")
    checks = [n for n, i in enumerate(items) if i["src"] in ("snopes", "politifact") and n not in gone]
    for a, i in enumerate(items):
        if i["src"] in ("snopes", "politifact", "poly", "launch", "otd") or i.get("kind") in ("项目", "研究"):
            continue
        best = max(checks, key=lambda c: len(toks[a] & toks[c]), default=None)
        if best is not None and len(toks[a] & toks[best]) >= 4 and len(toks[a] & toks[best]) >= 0.45 * min(len(toks[a]), len(toks[best])):
            c = items[best]
            i["check"] = dict(title=c.get("title_zh") or c["title"], link=c["link"], by=who[best])
    for i, names_ in zip(items, also):
        i["also"] = sorted(names_)
    return [i for n, i in enumerate(items) if n not in gone]


POOL = OUT.parent / "pool.json"


def pooled(items, now, days=5, most=5000):
    """Whole-web finds from earlier runs, so the feed keeps growing instead of only showing the latest search page."""
    saved = read(POOL, {})
    saved = saved if isinstance(saved, dict) else {"pool": saved}      # older runs saved only the list
    old = saved.get("pool", [])
    have, t = {i["link"] for i in items}, now.timestamp()
    keep = [i for i in old if i["link"] not in have and t - (i.get("t") or 0) < days * 86400]
    pool = [i for i in items if i["src"] in WEB] + keep
    pool.sort(key=lambda i: -(i.get("t") or 0))
    pool = pool[:most]
    dump(POOL, saved | {"pool": pool})
    back = {i["link"] for i in pool}
    print(f"pool: {len(pool)} whole-web items, {len(keep)} from earlier runs", file=sys.stderr)
    return [i for i in keep if i["link"] in back]


def related(items):
    """rel[]: up to four other cards on the same story or subject, judged by the rarer words two headlines share."""
    toks = [tokens((i.get("title_zh") or i["title"]).translate(T2S)) for i in items]
    index = {}
    for n, t in enumerate(toks):
        for k in t:
            index.setdefault(k, []).append(n)
    weight = {k: math.log(len(items) / len(v)) for k, v in index.items()}
    for a, i in enumerate(items):
        score = {}
        for k in toks[a]:
            if len(index[k]) < 250:
                for b in index[k]:
                    if b != a and items[b]["title"] != i["title"]:
                        score.setdefault(b, []).append(weight[k])
        best = sorted(((sum(w), b) for b, w in score.items() if len(w) >= 2 and sum(w) > 9), reverse=True)[:4]
        if best and not i.get("rel"):
            i["rel"] = [items[b]["id"] for _, b in best]


SHARDS = 192


def write_feed(items, sources):
    """feed.json carries what the list and search need; the long text sits in data/b/N.json and loads as the reader gets near."""
    shelf, slim = [{} for _ in range(SHARDS)], []
    for i in items:
        s = int(hashlib.sha1(i["id"].encode()).hexdigest()[:4], 16) % SHARDS
        body = i.get("body_zh") or i.get("body")
        orig = {"b": body, "o": i["points"] if i.get("title_zh") else None, "ai": i.get("ai"), "from": i.get("origin"), "links": i.get("links")}
        shelf[s][i["id"]] = {k: v for k, v in orig.items() if v}
        j = {k: v for k, v in i.items() if k not in ("summary", "body", "body_zh", "points_zh", "ai", "origin", "links", "subj") and v not in (None, [], "", False)}
        j["points"] = i.get("points_zh") or i["points"]
        if body:
            j["n"] = sum(map(len, body))
            if i.get("dup"):
                j["points"] = j["points"][:2]     # the long text holds the rest
        j["s"] = s
        slim.append(j)
    for n, o in enumerate(shelf):
        dump(OUT.parent / "b" / f"{n}.json", o)
    feed = dict(updated=int(time.time()), sources=sources, items=slim)
    try:
        before = json.loads(get(LIVE, 60))      # what phones hold now
    except Exception:
        before = dict(updated=0, items=[])
    dump(OUT, feed)
    dump(OUT.parent / "delta.json", delta(before, feed))
    dump(OUT.parent / "first.json", feed | {"items": [i | {"long": shelf[i["s"]][i["id"]]} for i in front(slim)]})
    dump(OUT.parent / "version.json", dict(updated=feed["updated"], app=hashlib.sha1((OUT.parent.parent / "index.html").read_bytes()).hexdigest()[:10]))


LIVE = "https://{}.github.io/{}/data/feed.json".format(*grown.REPO.split("/"))


def delta(old, new):
    """What a phone holding the previous feed needs to have the new one: new cards, and those that changed (prices), not counting weight, heat and neighbours, which shift a little every time."""
    body = lambda i: {k: v for k, v in i.items() if k not in ("imp", "rel", "heat", "hot")}
    a = {i["id"]: body(i) for i in old["items"]}
    return dict(new, **{"from": old["updated"], "gone": sorted(a.keys() - {i["id"] for i in new["items"]}), "items": [i for i in new["items"] if a.get(i["id"]) != body(i)]})


def front(items, most=40):
    """The first screens, small enough to arrive at once: the day's weightiest stories worth reading, two per source at most."""
    n, out = {}, []
    for i in sorted(items, key=lambda i: -(i.get("imp") or 0) - bool(i.get("img")) - (i.get("n", 0) > 200)):
        if len(out) < most and n.get(i["src"], 0) < 2 and i["src"] not in ("launch", "poly") and time.time() - (i.get("t") or 0) < 2 * 86400:
            n[i["src"]] = n.get(i["src"], 0) + 1
            out.append(i)
    return out


def sound(items, now):
    """The last gate before publishing. Whatever the sources sent, this is what the app may rely on."""
    out, ids, links = [], set(), set()
    for i in items:
        for k in ("title", "title_zh", "points", "points_zh"):
            if i.get(k):
                i[k] = clean(i[k]) if isinstance(i[k], str) else [x for x in map(clean, i[k]) if x]
        if len(i["title"]) > 300:
            i["title"] = i["title"][:280] + "……"
        if len(i.get("title_zh") or "") > 300:
            i["title_zh"] = i["title_zh"][:160] + "……"
        twice = i["link"] in links and i["src"] != "voices"      # a round-up of voices points at the story it is about
        if not i["title"] or not i["points"] or i["id"] in ids or twice or not re.match("https?://", i["link"]):
            continue
        ids.add(i["id"])
        if i["src"] != "voices":
            links.add(i["link"])
        if i.get("t") and i["src"] != "launch":
            i["t"] = min(i["t"], now)
        i["imp"] = max(0, min(10, i.get("imp", 5)))
        out.append(i)
    for i in out:
        if "rel" in i:
            i["rel"] = [r for r in i["rel"] if r in ids and r != i["id"]]
    return out


def main():
    now = datetime.now(timezone.utc)
    items, status = [], {}

    def load(f):
        kind, url = (f.split(":", 1) if f.split(":", 1)[0] in ("cls", "stats", "horizon") else ("rss", f))
        try:
            if kind == "horizon":
                return f, fetch_horizon(now)
            raw = get(url)
            if kind == "rss" and "bing.com" in url:
                try:
                    return f, parse_feed(raw, None)
                except ET.ParseError:   # Bing now and then answers with a truncated or HTML page: ask once more
                    time.sleep(1)
                    raw = get(url)
            return f, parse_cls(raw) if kind == "cls" else parse_stats(raw, url) if kind == "stats" else parse_feed(raw, None)
        except Exception as e:  # one dead feed must not stop the rest
            print(f"  skip {url[:90]} -> {type(e).__name__}: {str(e)[:80]}", file=sys.stderr)
            return f, []

    from concurrent.futures import ThreadPoolExecutor
    t0, aside = time.time(), ThreadPoolExecutor(1)
    apis = aside.submit(more.apis, get, now)      # meanwhile; waited for before pool.json is touched, which both use
    with ThreadPoolExecutor(12) as ex:
        fetched = dict(ex.map(load, [f for src in SOURCES if src["id"] not in grown.ASLEEP for f in src["feeds"]]))
    print(f"fetched {len(fetched)} feeds in {time.time() - t0:.0f}s", file=sys.stderr)

    for src in SOURCES:
        got, seen, seen_sum = [], set(), set()
        for f in src["feeds"]:
            rows = fetched.get(f)
            if not rows:
                continue
            for r in rows:
                if r["summary"] and r["summary"] in seen_sum:
                    continue  # same article listed twice (e.g. video page and story page)
                r["title"] = tidy(r["title"])
                r["summary"] = re.sub(r"^（中央社[^）]{0,24}）", "", r["summary"]).strip()
                if junk(r["title"]):
                    continue
                if src.get("must") and not src["must"].search(r["title"]):
                    continue
                opinion = bool(OPINION.search(r["title"]) or re.search(r"[?？]\s*$", r["title"]))
                if "kind" in src:
                    if src["kind"] == "预测" and not FORECAST.search(r["title"]):
                        src_kind = "新闻"   # the search matched, but the story is not itself a forecast
                    else:
                        src_kind = src["kind"]
                    if re.search(r"现价|指导价|优惠码|Subscribe & Save|coupon", r["summary"], re.I):
                        continue
                    r["kind"] = "观点" if opinion and src_kind == "新闻" else src_kind
                    opinion = False
                elif src["id"] not in ("snopes", "politifact") and re.search(r"[?？]\s*$", r["title"]):
                    continue  # question headlines are explainers and analysis, not reports
                if not r["title"] or r["title"] in seen or ("kind" not in src and opinion and OPINION.search(r["title"])):
                    continue
                limit = src["hours"] if "hours" in src else 24 * 45 if src["id"] == "stats" else 24 * 8 if src["id"] == "horizon" else MAX_AGE_H
                if r["date"] and (now - r["date"]).total_seconds() > limit * 3600:
                    continue
                seen.add(r["title"])
                if r["summary"]:
                    seen_sum.add(r["summary"])
                got.append(r)
        if src["id"] == "horizon":
            got.sort(key=lambda r: (r["date"].date(), r["score"]), reverse=True)
        else:
          got.sort(key=lambda r: r["date"] or datetime(1970, 1, 1, tzinfo=timezone.utc), reverse=True)
        if src["id"] == "stats":
            with ThreadPoolExecutor(8) as ex:
                list(ex.map(stats_lead, got))
        if src["id"] == "fed":   # this feed repeats the headline as its summary
            got = got[:15]
            with ThreadPoolExecutor(6) as ex:
                list(ex.map(stats_lead, got))
        # 只留有重点的: a card without key points is just a headline, which the reader asked to drop
        got = [r for r in got if outline(r)[0]][:src.get("cap", PER_SOURCE)]
        status[src["id"]] = len(got)
        print(f"[{src['id']}] {len(got)} items", file=sys.stderr)
        for r in got:
            pts, nums, subj = outline(r)
            items.append(dict(
                id=src["id"] + "-" + hashlib.sha1((r["link"] or r["title"]).encode()).hexdigest()[:10],
                src=src["id"], title=r["title"], link=r["link"], summary=r["summary"][:900],
                points=pts, nums=nums, subj=subj,
                t=int(r["date"].timestamp()) if r["date"] else None,
                kind=r.get("kind") or ("核查" if src["id"] in ("snopes", "politifact") else "新闻"),
                **({"img": r["img"]} if r.get("img") else {}),
                **({"pub": r["pub"]} if r.get("pub") and src["id"] in WEB else {}),
                **({k: r[k] for k in ("score", "ai", "tags", "origin")} if "score" in r else {})))

    extra = apis.result()
    items += pooled(items, now)
    for c in extra:
        c["id"] = c["src"] + "-" + hashlib.sha1((c["link"] + c["title"]).encode()).hexdigest()[:10]
        items.append({"nums": [], "subj": [], **c})
        status[c["src"]] = status.get(c["src"], 0) + 1
    all_sources = SOURCES + more.API_SOURCES

    t0 = time.time()
    add_translations(items, {s["id"]: s["lang"] for s in all_sources}, prune=False)
    print(f"translation took {time.time() - t0:.0f}s", file=sys.stderr)

    items = cross_check(items, {x["id"]: x["name"] for x in all_sources})

    heat(items)

    # 重要度 0-10: source weight, independent confirmation, hard numbers, major-event words
    for i in items:
        if more.DEBUNK.search(i["title"]):
            i["kind"] = "核查"
        i["prov"] = more.provenance(i)
        if i["src"] in more.OFFICIAL:
            i["note"] = "官方原文：能证明「官方是这么说的」，也带着官方立场。"
        if "imp" in i:
            continue  # API cards bring their own weight
        if "score" in i:
            i["imp"] = round(i["score"] - 1, 1)  # Horizon's tech rubric runs about a point above ours
            continue
        imp = TIER.get(i["src"], 5) + min(3.6, 1.2 * len(i["also"])) + (0.5 if i["nums"] else 0)
        imp += min(2.5, 0.5 * (i.get("heat", 0) - 3)) if i.get("heat") else 0
        imp += 1.5 if BIG.search(i["title"] + " " + " ".join(i["points"][:1])) else 0
        # first-hand up, unproven down
        imp += {"一手": 1.0, "转述": -0.5, "匿名": -0.7, "未证实": -2.0}.get(i["prov"], 0)
        if i["src"] == "stats" or i["src"] in more.OFFICIAL:
            imp = min(imp, 7.0 if i["src"] == "wh" else 7.5)  # routine releases: important, but not front-page every time
        i["imp"] = round(imp if imp <= 7 else 7 + 3 * (1 - math.exp(-(imp - 7) / 3)), 1)   # squeeze the top so 10s stay rare

    said = aside.submit(voices.run, list(items), now, get, parse_feed, fix_zh)      # while the article pages are read
    enrich.run(items, get)
    for c in said.result():
        c["id"] = "voices-" + hashlib.sha1(c["link"].encode()).hexdigest()[:10]
        items.append({"nums": [], "subj": [], "also": [], **c})
        status["voices"] = status.get("voices", 0) + 1
    sources = [dict(id=s["id"], name=s["name"], lang=s["lang"], topic=s["topic"], n=status.get(s["id"], 0)) for s in all_sources]
    add_translations(items, {s["id"]: s["lang"] for s in all_sources})
    items = [i for i in items if i["src"] not in local.LANGS or i.get("title_zh")]
    for i in items:
        if i["src"] in local.LANGS:
            i["from_lang"] = local.LANGS[i["src"]]
    items = sound(items, int(now.timestamp()))
    related(items)
    write_feed(items, sources)
    desk.build(items, get, lambda ls: translate_lines(ls, 60), OUT.parent / "social.json", int(now.timestamp()))
    print(f"wrote {len(items)} items to {OUT}", file=sys.stderr)
    if not items:
        sys.exit(1)


if __name__ == "__main__":
    main()
