"""New media: YouTube, open social networks, forums, and the subjects this reader asked to see most (AI, GitHub, every discipline).

Popular alone is not enough. YouTube videos come only from a hand-picked list of channels (tubes.json), then the most watched go first;
Bluesky posts only from known reporters, scholars and institutions; forum posts are marked as unproven.
Reddit closed its feeds and X charges for every post, so neither is read here.
"""
import html, json, math, re, sys, time, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from disk import dump, load
import grown

TUBES = json.loads((Path(__file__).parent / "tubes.json").read_text(encoding="utf-8"))
TUBES += [c for c in grown.TUBES if c[2] not in {t[2] for t in TUBES}]
A, Y, M = "{http://www.w3.org/2005/Atom}", "{http://www.youtube.com/xml/schemas/2015}", "{http://search.yahoo.com/mrss/}"
AD = re.compile(r"https?:|www\.|@|#\w|sponsor|patreon|subscrib|follow us|instagram|facebook|twitter|tiktok|discord|merch|promo|% off|free trial|newsletter|podcast app|copyright|all rights|©|▀|---|===|\.com|music by|edited by|produced by|credits?:|director|supplied by|photography|contact details|animation|narrat|thanks to|welcome to|sources?:|chapters?:|timestamps?|"
                r"訂閱|订阅|追蹤|關注|关注|粉絲|粉丝|贊助|赞助|優惠|优惠|折扣|加入會員|加入会员|頻道會員|合作邀約|商務|商务|官網|字幕|按讚|点赞|小鈴鐺|版權|^\W*\d+:\d\d", re.I)
ms = lambda n: f"{n / 1e8:.1f} 亿" if n >= 1e8 else f"{n / 1e4:.0f} 万" if n >= 1e4 else f"{n:,} "
iso = lambda s: int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
strip = lambda s: re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<br ?/?>|</p>", "\n", s or "")))).strip()


def sentences(lines, most=10):
    out = []
    for l in lines:
        out += [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])|(?<=[。！？])", l) if len(x.strip()) > 8]
    return out[:most]


KEPT = Path(__file__).resolve().parent.parent / "data" / "pool.json"      # survives between runs


def youtube(get, now, each=18):
    """A few channels per run, those asked longest ago first; what the others had last time is kept. Asking all of them every time got us refused.
    From each channel: its two most watched videos of the last twelve days, and the best watched of its recent ones."""
    t0 = now.timestamp()

    pool = load(KEPT, {})
    pool = pool if isinstance(pool, dict) else {"pool": pool}
    known, refused = pool.get("tubes", {}), []

    def one(c):
        kind, name, cid = c
        if len(refused) >= 4:      # it wants a rest: leave the others for the next run
            return
        time.sleep(1)
        try:
            r = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", 20))
        except Exception as e:
            print(f"  skip channel {name}: {str(e)[:60]}", file=sys.stderr)
            refused.append(1)
            known[cid] = {"at": t0, "cards": known.get(cid, {}).get("cards", [])}
            return
        known[cid] = {"at": t0, "cards": cards(kind, name, r)}

    def cards(kind, name, r):
        vs, often = [], {}
        for e in r.iter(A + "entry"):         # lines a channel puts under every video say nothing about this one
            for l in {l.strip() for l in (e.findtext(f".//{M}description") or "").split("\n")}:
                often[l] = often.get(l, 0) + 1
        for e in r.iter(A + "entry"):
            s = e.find(f".//{M}statistics")
            title, link = re.sub(r"\s*\|\s*" + re.escape(name) + r"\s*$", "", re.sub(r"\s*@\w+|\s#\w+", "", e.findtext(A + "title") or "")), e.find(A + "link").get("href")
            lines = [l.strip() for l in (e.findtext(f".//{M}description") or "").split("\n")]
            ps = sentences([l for l in lines if len(l) > 25 and often[l] < 3 and not AD.search(l)])
            zh = bool(re.search(r"[\u4e00-\u9fff]", title))
            if "/shorts/" in link or sum(map(len, ps)) < (45 if zh else 110) or re.search(r"\blive\b|🔴|直播|#shorts", title, re.I):
                continue
            vs.append((int(s.get("views")) if s is not None else 0, iso(e.findtext(A + "published")), title, link, ps, e.findtext(Y + "videoId"), zh))
        vs.sort(reverse=True)
        pick = [v for v in vs if t0 - v[1] < 12 * 86400 and v[0] >= (1000 if kind == "一手官方" else 5000)][:2]
        pick += [v for v in vs if v not in pick and v[0] >= 20000][:1]
        first = kind == "一手官方"
        return [dict(src="tubezh" if v[6] else "tube", kind="视频", title=v[2], points=v[4], link=v[3], video=v[5], pub="YouTube · " + name, img=f"https://i.ytimg.com/vi/{v[5]}/hqdefault.jpg", t=v[1], prov="一手" if first else "",
                     imp=round(4.2 + min(2.8, max(0, math.log10(v[0] + 1) - 3.5)) + (.4 if first or kind in ("AI", "钱与经济") else 0), 1),
                     note=f"已播放 {ms(v[0])}次。{'' if v[6] else '英文影片，这里是中文简介。'}" + ("官方自己发的，带着官方立场。" if first else "频道是挑选过的，但观点属于作者自己。")) for v in pick]
    turn = sorted(TUBES, key=lambda c: known.get(c[2], {}).get("at", 0))[:each]
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(one, turn))
    ids = {c[2] for c in TUBES}
    pool["tubes"] = {k: v for k, v in known.items() if k in ids}
    dump(KEPT, pool)
    print(f"  youtube: asked {len(turn)} channels, {len(refused)} refused, {len(pool['tubes'])} of {len(ids)} known", file=sys.stderr)
    return [dict(c) for v in pool["tubes"].values() for c in v["cards"]]


def hackernews(get, now):
    """What programmers and founders argue about: the day's top stories with the comments under them."""
    d = json.loads(get("https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=40&numericFilters=points%3E120,created_at_i%3E" + str(int(now.timestamp()) - 2 * 86400), 20))

    def one(h):
        try:
            c = json.loads(get(f"https://hn.algolia.com/api/v1/items/{h['objectID']}", 20))
        except Exception:
            return None
        ps = []
        for x in c.get("children") or []:
            s = re.sub(r"\s+", " ", strip(x.get("text")))
            if len(s) > 140 and "http" not in s[:60]:
                ps.append(f"{x['author']}: " + (s if len(s) < 520 else s[:520].rsplit(". ", 1)[0] + "."))
            if len(ps) == 5:
                break
        if len(ps) < 2:
            return None
        return dict(src="hn", kind="社区", title=h["title"], points=ps, link=h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}", pub="Hacker News", t=h["created_at_i"], imp=round(5 + min(1.6, h["points"] / 600), 1),
                    note=f"{h['points']} 人推荐，{h.get('num_comments') or 0} 条讨论。上面是热门评论，是网友的看法，不是查证过的事实；点「看原文」读他们在讨论的文章。")
    with ThreadPoolExecutor(6) as ex:
        return [c for c in ex.map(one, d["hits"]) if c]


PEOPLE = """carlzimmer.com adamtooze.bsky.social hankgreen.bsky.social emollick.bsky.social garymarcus.bsky.social simonwillison.net astrokatie.com justinwolfers.bsky.social jasonfurman.bsky.social propublica.org bellingcat.com nature.com
science.org reuters.com apnews.com nytimes.com theguardian.com npr.org wsj.com bloomberg.com economist.com newscientist.com esa.int nobelprize.org kevinmkruse.bsky.social gabrielzucman.bsky.social ipcc.bsky.social katharinehayhoe.com
zekehausfather.com erictopol.bsky.social trishgreenhalgh.bsky.social hrw.org amnesty.org wired.com 404media.co theverge.com techcrunch.com ourworldindata.org maxroser.bsky.social schneier.com melaniemitchell.bsky.social
yoshuabengio.bsky.social jeffdean.bsky.social natolambert.bsky.social phillewis.bsky.social chinafile.bsky.social williamyang120.bsky.social chinadigitaltimes.net mcuban.bsky.social""".split()


def posts(get, now):
    """Well-read posts by known reporters, scholars and institutions on Bluesky, the open network many of them moved to from X."""
    def one(h):
        try:
            d = json.loads(get(f"https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor={h}&limit=40&filter=posts_no_replies", 15))
        except Exception as e:
            print(f"  skip bluesky {h}: {str(e)[:50]}", file=sys.stderr)
            return []
        out = []
        for f in d["feed"]:
            p = f["post"]
            r, likes, ext = p["record"], p.get("likeCount", 0), (p.get("embed") or {}).get("external") or {}
            t = re.sub(r"\s*https?://\S+|\s*\S+\.(?:com|org)/\S*", "", r.get("text", "")).strip()
            when = iso(r["createdAt"])
            if f.get("reason") or likes < 80 or now.timestamp() - when > 3 * 86400 or len(t) + len(ext.get("description", "")) < 130:
                continue
            ps = [x.strip() for x in t.split("\n") if len(x.strip()) > 2]
            head = sentences(ps[:1], 1)[0] if sentences(ps[:1], 1) else ps[0]
            rest = [x for x in sentences([" ".join(ps)]) if x != head]
            if ext.get("title"):
                rest += [f"Linked article: {ext['title']}. {ext.get('description', '')}".strip()]
            if rest:
                out.append(dict(src="skyp", kind="社区", title=head[:200], points=rest, link=f"https://bsky.app/profile/{h}/post/{p['uri'].split('/')[-1]}", pub="Bluesky · " + (p["author"].get("displayName") or h).strip(), t=when, prov="",
                                imp=round(4.6 + min(2, math.log10(likes) - 1.9), 1), **({"img": ext["thumb"]} if ext.get("thumb") else {}), note=f"{ms(likes)}人点赞。这是本人或该机构发的贴文，代表他们的说法。"))
        return sorted(out, key=lambda c: -c["imp"])[:3]
    with ThreadPoolExecutor(6) as ex:
        return [c for r in ex.map(one, PEOPLE) for c in r]


def toots(get, now):
    out = []
    for n in (0, 20):
        for r in json.loads(get(f"https://mastodon.social/api/v1/trends/statuses?limit=20&offset={n}", 20)):
            ps = [x.strip() for x in strip(re.sub(r'<a [^>]*href="(?![^"]*/tags/).*?</a>', "", r["content"], flags=re.S)).split("\n") if len(x.strip()) > 2]
            s = sentences([" ".join(ps)])
            if r.get("language") == "en" and not r.get("sensitive") and len(s) > 1 and sum(map(len, s)) > 160:
                out.append(dict(src="toot", kind="社区", title=s[0][:200], points=s[1:], link=r["url"], pub="Mastodon · " + (r["account"].get("display_name") or r["account"]["username"]), t=iso(r["created_at"]), imp=5.0,
                                note=f"{r['favourites_count']:,} 人点赞、{r['reblogs_count']:,} 次转发。网友自己的说法，没有查证过。"))
    return out


def lemmy(get, now):
    """Lemmy is the open forum that works like Reddit."""
    out = []
    for p in json.loads(get("https://lemmy.world/api/v3/post/list?sort=TopDay&limit=50&type_=All", 25))["posts"]:
        q, n = p["post"], p["counts"]
        s = sentences([x for x in strip(q.get("body") or q.get("embed_description")).split("\n") if "http" not in x])
        if q.get("nsfw") or p["community"].get("nsfw") or n["score"] < 120 or sum(map(len, s)) < 130:
            continue
        out.append(dict(src="lemmy", kind="社区", title=q["name"], points=s, link=q.get("url") if str(q.get("url")).startswith("http") and "image" not in str(q.get("url")) else q["ap_id"], pub="Lemmy · " + p["community"]["title"], t=iso(q["published"]), imp=round(4.8 + min(1, n["score"] / 2000), 1),
                        note=f"{n['score']:,} 人推荐，{n['comments']} 条讨论。网友贴的内容，没有查证过。"))
    return out


BOARDS = {"Stock": "股票", "Gossiping": "八卦", "Tech_Job": "科技业", "Soft_Job": "软件业", "Military": "军事", "HatePolitics": "政黑", "Salary": "职场", "Foreign_Inv": "海外投资", "creditcard": "信用卡", "MobileComm": "手机", "movie": "电影", "Lifeismoney": "省钱", "Fund": "基金"}


def ptt(get, now):
    def one(b):
        try:
            r = ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", get(f"https://www.ptt.cc/atom/{b}.xml", 20)))
        except Exception as e:
            print(f"  skip ptt {b}: {str(e)[:50]}", file=sys.stderr)
            return []
        out = []
        for e in r.iter(A + "entry"):
            title = (re.sub(r"\s*@\w+|\s#\w+", "", e.findtext(A + "title") or "")).strip()
            body = [x.strip() for x in strip(e.findtext(A + "content")).split("\n")]
            ps = [x for x in body if len(x) > 14 and not re.search(r"https?:|^[※:>\-=]|本人|本文|轉載|^(原文|來源|記者|媒體|發布|標題|新聞|作者|看板|時間)", x)][:12]
            if not re.match(r"\[(新聞|情報|心得|討論|爆卦|分享|標的|其他|評論|開箱|好雷|普雷|負雷|新資訊|資訊)", title) or sum(map(len, ps)) < 130:
                continue
            out.append(dict(src="ptt", kind="社区", title=re.sub(r"\s+", " ", title), points=ps, link=e.find(A + "link").get("href"), pub=f"PTT · {BOARDS[b]}版", t=iso(e.findtext(A + "published")), imp=5.2 if b in ("Stock", "Foreign_Inv") else 4.6, note="台湾网友在 PTT 发的文章，内容没有查证过。" + ("不是投资建议。" if b in ("Stock", "Foreign_Inv", "Fund") else "")))
        return out[:8]
    with ThreadPoolExecutor(4) as ex:
        return [c for r in ex.map(one, BOARDS) for c in r]


REPOS = """openai/codex anthropics/claude-code google-gemini/gemini-cli huggingface/transformers ggml-org/llama.cpp ollama/ollama vllm-project/vllm pytorch/pytorch langchain-ai/langchain microsoft/vscode zed-industries/zed neovim/neovim nodejs/node denoland/deno
oven-sh/bun python/cpython rust-lang/rust golang/go microsoft/TypeScript facebook/react vercel/next.js sveltejs/svelte vuejs/core kubernetes/kubernetes docker/compose godotengine/godot blender/blender home-assistant/core immich-app/immich
n8n-io/n8n comfyanonymous/ComfyUI open-webui/open-webui postgres/postgres redis/redis duckdb/duckdb electron/electron flutter/flutter obsidianmd/obsidian-releases yt-dlp/yt-dlp ffmpeg/ffmpeg bitcoin/bitcoin ethereum/go-ethereum""".split()


def releases(get, now):
    """What changed in the open-source projects most people depend on."""
    def one(r):
        try:
            x = ET.fromstring(get(f"https://github.com/{r}/releases.atom", 15))
        except Exception as e:
            print(f"  skip releases {r}: {str(e)[:60]}", file=sys.stderr)
            return None
        for e in x.iter(A + "entry"):
            title, t = (re.sub(r"\s*@\w+|\s#\w+", "", e.findtext(A + "title") or "")).strip(), iso(e.findtext(A + "updated"))
            if re.search(r"alpha|beta|\brc\b|rc\d|nightly|canary|preview|insider|-dev|^b\d+$", title, re.I):
                continue
            ps = [re.sub(r"\s*(?:\(?#\d+\)?|by @\S+|in https?://\S+|@\S+)", "", l).strip() for l in strip(re.sub(r"</li>|</h\d>", "\n", e.findtext(A + "content") or "")).split("\n")]
            ps = [p if p[-1:] in ".!?:" else p + "." for p in ps if len(p) > 30 and not re.search(r"https?:|sha256|checksum|full changelog|new contributors|first contribution", p, re.I)][:12]
            if now.timestamp() - t > 14 * 86400 or sum(map(len, ps)) < 150:
                return None
            n = r.split("/")[1]
            return dict(src="ghrel", kind="项目", title=f"{n} released {title}" if n.lower() not in title.lower() else f"New release: {title}", points=ps, link=e.find(A + "link").get("href"), pub="GitHub · " + r.split("/")[0], t=t, prov="一手", imp=5.6, note="项目团队自己写的更新说明。")
    with ThreadPoolExecutor(6) as ex:
        return [c for c in ex.map(one, REPOS) if c]


DAWN = {"AI 日报": "新闻", "全网观点": "观点", "GitHub 热门开源": "项目", "捡漏神器": "福利", "金融快讯": "新闻"}


def dawn(get, now):
    """fatefuldawn.com publishes its daily selection as plain text for programs (llms.txt): title, original link, source and a summary."""
    out, kind = [], None
    for l in get("https://fatefuldawn.com/llms.txt", 20).decode("utf-8", "ignore").split("\n"):
        if l.startswith("## "):
            kind = next((k for n, k in DAWN.items() if n in l), None)
        m = kind and re.match(r"- \[(.+?)\]\((https?://\S+?)\)（(.+?)）[：:]\s*(.{20,})", l)
        if m:
            out.append(dict(src="dawn", kind=kind, title=m[1], link=m[2], points=sentences([re.sub(r"\s*(\.\.\.|……)$", "……", m[4])]) or [m[4]], pub="天机资讯站 · " + m[3], t=int(now.timestamp()), imp=5.5, note="天机资讯站（fatefuldawn.com）整理的摘要，点「看原文」读最初的出处。"))
    return out


FEEDS = [  # id, name, lang, topic, url, hours kept, kind
    ("ailabs", "AI 公司官方", "en", "人工智能", "https://openai.com/news/rss.xml https://deepmind.google/blog/rss.xml https://blog.google/technology/ai/rss/ https://research.google/blog/rss/ https://huggingface.co/blog/feed.xml https://blogs.nvidia.com/feed/ https://www.microsoft.com/en-us/research/feed/", 480, "新闻"),
    ("aipress", "AI 媒体", "en", "人工智能", "https://the-decoder.com/feed/ https://www.technologyreview.com/feed/ https://techcrunch.com/category/artificial-intelligence/feed/ https://www.marktechpost.com/feed/", 168, "新闻"),
    ("ghblog", "GitHub 官方", "en", "开源", "https://github.blog/feed/ https://github.blog/changelog/feed/", 336, "新闻"),
    ("disc", "学科新闻", "en", "各学科", " ".join([f"https://phys.org/rss-feed/{x}-news/" for x in "physics chemistry biology space earth nanotech".split()] + [f"https://phys.org/rss-feed/science-news/{x}/" for x in ("social-sciences", "mathematics")]
      + [f"https://www.sciencedaily.com/rss/{x}.xml" for x in "mind_brain computers_math fossils_ruins matter_energy plants_animals health_medicine space_time earth_climate".split()]), 240, "新闻"),
    ("arxivmix", "arXiv 论文", "en", "经济·数学·社会·脑科学", "https://export.arxiv.org/api/query?search_query=cat:econ.GN+OR+cat:q-fin.GN+OR+cat:math.HO+OR+cat:physics.soc-ph+OR+cat:q-bio.NC&sortBy=submittedDate&sortOrder=descending&max_results=40", 480, "研究"),
    ("column", "独立作者专栏", "en", "深度长文", "https://www.noahpinion.blog/feed https://www.astralcodexten.com/feed https://adamtooze.substack.com/feed https://heathercoxrichardson.substack.com/feed https://www.experimental-history.com/feed https://www.construction-physics.com/feed "
      "https://www.chinatalk.media/feed https://www.oneusefulthing.org/feed https://simonwillison.net/atom/everything/ https://marginalrevolution.com/feed https://www.platformer.news/rss/ https://www.derekthompson.org/feed https://www.slowboring.com/feed", 720, "观点"),
    ("zhtech", "中文科技媒体", "zh", "科技与互联网", "https://www.ruanyifeng.com/blog/atom.xml https://www.ifanr.com/feed https://www.geekpark.net/rss https://www.leiphone.com/feed https://www.qbitai.com/feed https://www.tmtpost.com/rss.xml https://www.landiannews.com/feed https://www.appinn.com/feed/ https://www.iplaysoft.com/feed", 168, "新闻"),
    ("zhworld", "中文国际新闻", "zh", "世界", "https://www.chinanews.com.cn/rss/world.xml https://www.chinanews.com.cn/rss/finance.xml https://www.chinanews.com.cn/rss/it.xml https://www.rfi.fr/cn/rss https://rss.dw.com/xml/rss-chi-all https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", 72, "新闻"),
    ("selfhost", "开源新软件", "en", "开源", "https://selfh.st/rss/ https://openalternative.co/rss.xml", 480, "新闻"),
    ("freezh", "免费好东西", "zh", "限时免费", "https://free.com.tw/feed/ https://www.uscreditcardguide.com/zh/feed/ https://flyformiles.hk/feed/", 240, "福利"),
    ("freeen", "限时免费", "en", "限时免费", "https://www.giveawayoftheday.com/feed/ https://isthereanydeal.com/feeds/US/giveaways.rss https://gg.deals/us/news/freebies/feed/ https://sharewareonsale.com/feed", 120, "福利"),
    ("truth", "川普贴文存档", "en", "Truth Social 原文", "https://www.trumpstruth.org/feed", 96, "社区"),
]
CAPS = {"disc": 260, "column": 90, "aipress": 60, "ailabs": 70, "ghblog": 30, "arxivmix": 40, "truth": 25, "zhtech": 90, "zhworld": 90, "selfhost": 15, "freezh": 25, "freeen": 20}
AI_ZH = "人工智能 大模型 OpenAI ChatGPT Claude Anthropic Gemini DeepSeek 通义千问 智能体 英伟达 AI芯片 具身智能 人形机器人 AI监管 AI安全 AI应用 AI编程 AI医疗 AI教育 AI视频 AI失业 算力 数据中心".split()
AI_EN = ("OpenAI", "Anthropic Claude", "Google Gemini AI", "AI agents", "AI chips Nvidia", "AI regulation", "AI safety", "AI research breakthrough", "open source AI model", "AI jobs", "AI startup funding", "humanoid robot", "xAI Grok", "Meta AI", "AI data center", "AI coding")
GIT = ("GitHub", "GitHub open source project", "GitHub Copilot", "open source software release", "GitHub security vulnerability", "Linux kernel")
DISC_ZH = "数学 物理学 化学 生物学 天文学 地质学 古生物 考古 历史学 哲学 心理学 社会学 人类学 语言学 经济学 政治学 法学 教育学 脑科学 基因 免疫学 药理学 流行病学 材料科学 海洋学 气象学 生态学 植物学 动物学 昆虫 计算机科学 统计学 工程学 农学 营养学 精神医学 老年医学 公共卫生 航天 核聚变 量子 合成生物学".split()
MUST_AI = re.compile(r"(?<![A-Za-z])AI(?![a-z])|人工智[能慧]|大模型|模型|智能体|机器人|算力|芯片|晶片|OpenAI|ChatGPT|Claude|Anthropic|Gemini|DeepSeek|千问|英伟达|Nvidia|Grok|robot|artificial intelligence|data cent|machine learning", re.I)


def rss(bing):
    return [dict(id=i, name=n, lang=l, topic=t, feeds=u.split(), hours=h, kind=k, cap=CAPS[i]) for i, n, l, t, u, h, k in FEEDS] + [
        dict(id="aizh", name="AI 全网", lang="zh", topic="人工智能", kind="新闻", hours=96, cap=220, must=MUST_AI, feeds=[bing(w, "zh") for w in AI_ZH]),
        dict(id="aien", name="世界 AI", lang="en", topic="人工智能", kind="新闻", hours=96, cap=120, must=MUST_AI, feeds=[bing(w, "en") for w in AI_EN]),
        dict(id="giten", name="开源世界", lang="en", topic="GitHub 与开源", kind="新闻", hours=168, cap=40, must=re.compile(r"github|open.?source|linux|copilot", re.I), feeds=[bing(w, "en") for w in GIT]),
        dict(id="disczh", name="学科动态", lang="zh", topic="各学科", kind="新闻", hours=168, cap=220, feeds=[bing(w + " 研究 发现", "zh") for w in DISC_ZH])] + grown.rss(bing)


SOURCES = [dict(id="dawn", name="天机资讯站", lang="zh", topic="AI·开源·限免·金融"), dict(id="tube", name="YouTube", lang="en", topic="挑选过的频道"), dict(id="tubezh", name="YouTube 中文", lang="zh", topic="挑选过的频道"), dict(id="hn", name="Hacker News", lang="en", topic="程序员与创业者"), dict(id="skyp", name="Bluesky 名家", lang="en", topic="记者·学者·机构"),
           dict(id="toot", name="Mastodon 热帖", lang="en", topic="开放社交"), dict(id="lemmy", name="Lemmy", lang="en", topic="开放论坛"), dict(id="ptt", name="PTT", lang="zh", topic="台湾网友"), dict(id="ghrel", name="GitHub 新版本", lang="en", topic="开源更新"), dict(id="evo", name="进化日记", lang="zh", topic="这个 App 的成长")]
ALL = (youtube, hackernews, posts, toots, lemmy, ptt, releases, dawn, grown.diary)
UNPROVEN = {"hn", "toot", "lemmy", "ptt"}
