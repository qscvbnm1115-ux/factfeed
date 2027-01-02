"""社交台: what every big platform is talking about right now, one list per platform -> data/social.json."""
import html, json, re, sys, urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HOTLISTS = {}      # platform -> [[title, link]], filled by sources.trends while it builds the digest cards
OWN = [("YouTube", ("tube", "tubezh")), ("PTT", ("ptt",)), ("Bluesky", ("skyp",)), ("Mastodon", ("toot",)), ("Truth Social（川普）", ("truth",)),
       ("Lemmy", ("lemmy",)), ("Hacker News", ("hn",))]
FIRST = ["推特 X 全球", "微博", "抖音", "B站", "YouTube", "谷歌热搜 台湾", "PTT", "知乎", "快手", "今日头条", "百度", "百度贴吧", "豆瓣", "谷歌热搜 美国", "谷歌热搜 日本", "谷歌热搜 香港", "Techmeme"]


def x_topics(page):
    """The newest hour of the public X trend list: topic, how many posts, and X's own search for it."""
    first = page[page.find("<ol"):].split("</ol>")[0]
    out = []
    for li in first.split("<li>")[1:]:
        a = re.search(r"<a href=\"?([^\" >]+)\"?[^>]*>(.*?)</a>", li)
        n = re.search(r"data-count=\"?(\d+)", li)
        if a:
            k = int(n.group(1)) if n else 0
            name = html.unescape(a.group(2))
            out.append([name, "https://x.com/search?q=" + urllib.parse.quote(name), f"{k / 1e4:.0f} 万条贴文" if k >= 1e4 else ""])
    return out[:50]


def google(raw):
    out, ns = [], "{https://trends.google.com/trending/rss}"
    for i in ET.fromstring(raw).iter("item"):
        t, n = (i.findtext("title") or "").strip(), i.find(ns + "news_item")
        said = (n.findtext(ns + "news_item_title") or "").strip() if n is not None else ""
        link = (n.findtext(ns + "news_item_url") or "") if n is not None else ""
        out.append([t, link if link.startswith("http") else "https://www.google.com/search?q=" + urllib.parse.quote(t),
                    "　".join(x for x in ((i.findtext(ns + "approx_traffic") or "") + " 次搜索", html.unescape(said)) if x)])
    return out


def techmeme(raw):
    return [[html.unescape(i.findtext("title") or ""), i.findtext("link") or ""] for i in ET.fromstring(raw).iter("item")]


def build(items, get, zh, path, now):
    jobs = [("推特 X 全球", "https://trends24.in/", lambda b: x_topics(b.decode("utf-8", "replace"))), ("Techmeme", "https://www.techmeme.com/feed.xml", techmeme)]
    jobs += [("谷歌热搜 " + n, "https://trends.google.com/trending/rss?geo=" + g, google) for n, g in (("台湾", "TW"), ("美国", "US"), ("日本", "JP"), ("香港", "HK"))]

    def one(j):
        try:
            return j[0], j[2](get(j[1]))
        except Exception as e:      # one platform down must not take the page with it
            print(f"  skip {j[0]}: {str(e)[:80]}", file=sys.stderr)
            return j[0], []
    with ThreadPoolExecutor(4) as ex:
        lists = dict(ex.map(one, jobs))
    need = [r[0] for r in lists["Techmeme"]]
    Z = zh(need) if need else {}
    lists["Techmeme"] = [[Z.get(r[0], r[0]), r[1]] for r in lists["Techmeme"]]
    lists.update(HOTLISTS)
    for name, ids in OWN:
        mine = sorted((i for i in items if i["src"] in ids), key=lambda i: -(i.get("imp") or 0))
        lists[name] = [[i.get("title_zh") or i["title"], i["link"], (i.get("pub") or "").split(" · ")[-1]] for i in mine[:60]]
    rank = {n: k for k, n in enumerate(FIRST)}
    out = [{"n": n, "r": [[r[0], html.unescape(str(r[1])), *r[2:]] for r in rows if r[0] and str(r[1]).startswith("http")][:60]} for n, rows in sorted(lists.items(), key=lambda x: rank.get(x[0], 99))]
    out = [x for x in out if x["r"]]
    path.write_text(json.dumps({"updated": now, "lists": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"social desk: {len(out)} platforms, {sum(len(x['r']) for x in out)} topics", file=sys.stderr)
