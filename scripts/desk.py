"""社交台: what every big platform is talking about right now, one list per platform -> data/social.json."""
import html, re, sys, urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from disk import dump, load

KEPT = Path(__file__).resolve().parent.parent / "data" / "pool.json"      # survives between runs: when each topic was first seen
HOTLISTS = {}      # platform -> [[title, link]], filled by sources.trends while it builds the digest cards
OWN = [("YouTube", ("tube", "tubezh")), ("PTT", ("ptt",)), ("Bluesky", ("skyp",)), ("Mastodon", ("toot",)), ("Truth Social（川普）", ("truth",)),
       ("Lemmy", ("lemmy",)), ("Hacker News", ("hn",))]
FIRST = ["多平台同时在热", "推特 X 全球", "微博", "抖音", "B站", "YouTube", "谷歌热搜 台湾", "PTT", "知乎", "快手", "今日头条", "百度", "百度贴吧", "豆瓣", "谷歌热搜 美国", "谷歌热搜 日本", "谷歌热搜 香港", "Techmeme"]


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


def together(lists, seen, now):
    """What several platforms talk about at the same moment, and for how long. Titles differ, so two count as one topic when they share most of their word pairs."""
    groups, grams = [], lambda t: {h[k:k + 2] for h in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z]{2,}|\d+", t) for k in range(max(1, len(h) - 1))}
    for name, rows in lists.items():
        for r in rows:
            g, start = grams(r[0]), seen.setdefault(r[0], now)
            hit = max((x for x in groups if len(g & x["g"]) >= 4), key=lambda x: len(g & x["g"]), default=None)
            if hit and len(g & hit["g"]) >= .5 * min(len(g), len(hit["g"])):
                hit["who"].setdefault(name, 1); hit["at"] = min(hit["at"], start)
            else:
                groups.append(dict(g=g, r=r, who={name: 1}, at=start))
    for t in [t for t, at in seen.items() if now - at > 3 * 86400]:
        del seen[t]
    out = []
    for x in sorted((x for x in groups if len(x["who"]) >= 3), key=lambda x: -len(x["who"])):
        w, h = list(x["who"]), (now - x["at"]) // 3600
        out.append([x["r"][0], x["r"][1], f"{'、'.join(w[:4])}{' 等' if len(w) > 4 else ''} {len(w)} 个平台同时在热" + (f"，已经 {h} 小时" if h else "")])
    return out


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
    kept = load(KEPT, {})
    lists["多平台同时在热"] = together({k: v for k, v in lists.items() if k != "Techmeme" and not k.startswith("推特")}, kept.setdefault("hot", {}), now)
    dump(KEPT, kept)
    for name, ids in OWN:
        mine = sorted((i for i in items if i["src"] in ids), key=lambda i: -(i.get("imp") or 0))
        lists[name] = [[i.get("title_zh") or i["title"], i["link"], (i.get("pub") or "").split(" · ")[-1]] for i in mine[:60]]
    rank = {n: k for k, n in enumerate(FIRST)}
    out = [{"n": n, "r": [[r[0], html.unescape(str(r[1])), *r[2:]] for r in rows if r[0] and str(r[1]).startswith("http")][:60]} for n, rows in sorted(lists.items(), key=lambda x: rank.get(x[0], 99))]
    out = [x for x in out if x["r"]]
    dump(path, {"updated": now, "lists": out})
    print(f"social desk: {len(out)} platforms, {sum(len(x['r']) for x in out)} topics", file=sys.stderr)
