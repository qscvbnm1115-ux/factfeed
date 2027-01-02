#!/usr/bin/env python3
"""The daily evolution: once a day, with nobody at the wheel, the app grows a little in every direction.

  grow     new knowledge for every subject (encyclopedia, the next most-cited papers, the next best-voted answers)
  seek     find new writers, sites and video channels that many people vouch for, and take them in on trial
  follow   search the whole web for what people looked up most yesterday
  judge    keep what delivers, drop what went silent, rest dead sources and try them again later
  check    refuse to save anything that would leave the library smaller or broken
  diary    write down what changed; grown.py turns it into a card

Everything it has learnt is in data/evolve.json, so each day starts where the last one ended. Nothing about the reader is sent or stored here.
"""
import collections, hashlib, html, json, re, sys, time, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import fetch, grown, knowledge as kn, social

WAIT = grown.STATE.with_name("evolve_wait.json")      # cards not yet in Chinese
DATA = Path(__file__).resolve().parent.parent / "data"
STATE, K, PER = grown.STATE, DATA / "k", 160
NOW = datetime.now(timezone.utc)
DAY = (NOW + timedelta(hours=8)).strftime("%Y-%m-%d")
LIVE = "https://{}.github.io/{}/data/feed.json".format(*grown.REPO.split("/"))
get = lambda u, t=20: fetch.get(u, t)
js = lambda u, t=25: json.loads(get(u, t))
log = lambda *a: print(*a, file=sys.stderr, flush=True)
def calm(u):
    """Ask again after as long as the site says, at most three times."""
    for n in range(4):
        try:
            return js(u)
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == 3:
                raise
            time.sleep(min(120, max(int(e.headers.get("Retry-After") or 20), 5)))


host = lambda u: re.sub(r"^(www|m|amp)\.", "", urllib.parse.urlsplit(u).netloc.lower())
MAXFEEDS, MAXTUBES, TRIAL = 200, 120, 7

# never taken in, however popular: known for made-up or reckless stories, state organs posing as news, shops, walls, and big platforms with no feed of their own
NEVER = re.compile(r"(^|\.)(infowars|naturalnews|breitbart|zerohedge|thegatewaypundit|dailymail|thesun|nypost|express|mirror|dailystar|theepochtimes|epochtimes|ntdtv|secretchina|aboluowang|rt|sputniknews|sputnikglobe|globalresearch|beforeitsnews|"
                   r"worldnewsdailyreport|theonion|babylonbee|newsmax|oann|westernjournal|dailywire|rense|kknews|"
                   r"youtube|youtu|twitter|x|t|reddit|facebook|instagram|tiktok|linkedin|pinterest|amazon|ebay|google|bing|msn|yahoo|apple|wikipedia|wikimedia|github|gitlab|archive|imgur|discord|telegram|medium|ycombinator|"
                   r"nytimes|wsj|ft|bloomberg|reuters|theatlantic|newyorker|washingtonpost|theguardian|theverge|apnews|indianexpress|thehindu|indiatimes|historyextra)\.\w+(\.\w+)?$|\.(gov|mil)(\.\w+)?$|sex|porn|casino|bet\d|coupon", re.I)
LOOSE = re.compile(r"PowerfulJRE|Joe Rogan|Tucker Carlson|Alex Jones|InfoWars|Russell Brand|Candace Owens|PragerU|Gaia|Ancient Aliens|Dr\.? Mercola|Epoch|NTD|RT$|CGTN|Sputnik", re.I)      # popular, but careless with facts or a state's own voice
CLICKBAIT = re.compile(r"you won.t believe|shocking|震惊|必看|速看|hot deals?|% off|coupon|best .{3,30} deals|horoscope|lottery numbers", re.I)


def attempt(f, *a):
    """One direction failing for a day must not stop the others."""
    t = time.time()
    try:
        r = f(*a)
        log(f"[{f.__name__}] done in {time.time() - t:.0f}s")
        return r
    except Exception as e:
        log(f"[{f.__name__}] FAILED {type(e).__name__}: {str(e)[:160]}")
        return None


# ---- grow ------------------------------------------------------------------

def encyclopedia(S, lib, each=10):
    """For every subject: what its articles link to most often and the library does not have yet."""
    by, out, ids, titles = {}, [], lib["ids"], lib["titles"]
    for c in lib["cards"]:
        if c["src"] == "wiki":
            by.setdefault(c["sub"], []).append(urllib.parse.unquote(c["link"].rsplit("/", 1)[-1]).replace("_", " "))
    day, end = NOW.toordinal(), time.time() + 900
    for sub, ts in sorted(by.items(), key=lambda x: hashlib.sha1((DAY + x[0]).encode()).hexdigest()):      # a different order every day, in case time runs out
        if time.time() > end:
            break
        step = max(1, len(ts) // 50)
        seeds = [ts[(n * step + day * 7) % len(ts)] for n in range(min(50, len(ts)))]
        try:
            n, cont = collections.Counter(), {}
            for _ in range(3):
                r = kn.wiki("zh.wikipedia.org", titles="|".join(dict.fromkeys(seeds)), prop="links", plnamespace=0, pllimit=500, **cont)
                n.update(l["title"] for p in r["query"]["pages"] for l in p.get("links", []))
                if "continue" not in r:
                    break
                cont = r["continue"]
            want = [t for t, _ in n.most_common(900) if t not in titles and not re.match(r"\d+|.*(列表|年表|消歧义)|.{1}$|[A-Za-z]{1,4}$|(国际标准|ISBN|ISSN|PMID)", t)][:60]
            got = []
            for a in range(0, len(want), 20):
                got += kn.cards(kn.wiki("zh.wikipedia.org", titles="|".join(want[a:a + 20]), **kn.EX)["query"]["pages"], 6, 140)
            fresh = [c for c in got if c["id"] not in ids and c["title"] not in titles][:each]
        except Exception as e:
            log(f"  {sub}: {str(e)[:80]}")
            continue
        for c in fresh:
            c.update(sub=sub, when=sub, pub="维基百科")
            ids.add(c["id"]); titles.add(c["title"])
        out += fresh
    return out


def papers(S, lib, topics=160):
    """The next topics in line: what scientists of the last three years cite most, one newer paper and one further down the all-time list."""
    at, T, out = S["ptr"].get("papers", 0), [], []
    for p in range(1, 24):
        T += js(f"https://api.openalex.org/topics?per-page=200&page={p}")["results"]
    for n in range(at, at + topics):
        t, lap = T[n % len(T)], n // len(T)
        k = t["id"].split("/")[-1]
        base = f"works?filter=primary_topic.id:{k},is_oa:true,has_abstract:true,is_retracted:false,language:en"
        try:
            new = js("https://api.openalex.org/" + base + f",from_publication_date:{NOW.year - 3}-01-01&sort=cited_by_count:desc&per-page=12{kn.PAPER}")["results"]
            old = js("https://api.openalex.org/" + base + f"&sort=cited_by_count:desc&per-page=12&page={1 + lap}{kn.PAPER}")["results"]
        except Exception as e:
            log(f"  {k}: {str(e)[:60]}")
            continue
        for L in (new, old):
            for w in L:
                c = kn.paper(w, t) if w["cited_by_count"] >= 20 else None
                if c and c["id"] not in lib["ids"]:
                    lib["ids"].add(c["id"]); out.append(c)
                    break
        time.sleep(.2)
    S["ptr"]["papers"] = at + topics
    return out


def answers(S, lib, sites=12):
    """The next best-voted questions, a dozen communities a day."""
    at, P, out = S["ptr"].get("site", 0), S["ptr"].setdefault("qa", {}), []
    L = list(dict.fromkeys(kn.SITES))
    for n in range(at, at + sites):
        site, sub = L[n % len(L)].split(":")
        page = P.get(site, 9)               # pages of 25; the first eight are in the library already
        try:
            r = js(kn.SE.format(25, page, site))
        except Exception as e:
            log(f"  {site}: {str(e)[:60]}")
            continue
        for q in r["items"]:
            c = kn.asked(q, sub)
            if c and c["id"] not in lib["ids"]:
                lib["ids"].add(c["id"]); out.append(c)
        P[site] = page + 1 if page < 25 else 9      # page 25 is as deep as a visitor without a key may go
        if r.get("quota_remaining", 99) < 12:
            break
        time.sleep(max(3, r.get("backoff", 0)))
    S["ptr"]["site"] = at + sites
    return out


def queue(cards, saved):
    """Cards still to be translated, kept for the next run; never the ones already in the library."""
    kn.dump(WAIT, [c for c in cards if c["id"] not in saved])


def chinese(cards, seconds=900):
    """Translate. Returns the finished cards and those still waiting: some days the translator ignores the machine we run on, and another run will do better."""
    need = list(dict.fromkeys(x for c in cards if c["src"] != "wiki" for x in (c["title"], *c["points"], *([c["when"]] if c["src"] == "review" else []))))
    Z, out, wait = {}, [], []
    if need and fetch.translate(["Good morning."]):
        Z = fetch.translate_lines(need, budget=seconds)
    log(f"  translated {len(Z)} of {len(need)} lines")
    for c in cards:
        if c["src"] != "wiki":
            if not kn.say(c, Z):
                wait.append(c)
                continue
            c["pub"] = kn.NAMES[c["src"]]
            c["sub"] = c.pop("tag", None) or kn.ZH_SUB.get(c["when"], c["when"])
            if c["src"] == "review":
                c["when"] = Z.get(c["when"], c["sub"])
        c["title"], c["points"] = kn.plain(c["title"]), [p for p in map(kn.plain, c["points"]) if p.strip()]
        if c["title"] and sum(map(len, c["points"])) >= 60:
            out.append(c)
    return out, wait


# ---- seek ------------------------------------------------------------------

def probe(h, home=None):
    """Does this site publish a feed worth reading? Returns (score, row) or None."""
    page = enrich_decode(get(home or f"https://{h}/", 15))[:400000]
    feeds = [html.unescape(re.search(r'href=["\']?([^"\'\s>]+)', t)[1]) for t in re.findall(r"<link[^>]+>", page) if re.search(r"application/(rss|atom)\+xml", t) and "href" in t and not re.search(r"comments?", t, re.I)]
    for u in [urllib.parse.urljoin(home or f"https://{h}/", f) for f in feeds[:2]] or [f"https://{h}/feed"]:
        try:
            rows = fetch.parse_feed(get(u, 15), None)
        except Exception:
            continue
        new = [r for r in rows if r["date"] and NOW - r["date"] < timedelta(days=45)]
        size = sorted(len(r["summary"]) for r in rows)[len(rows) // 2] if rows else 0
        if len(rows) < 5 or len(new) < 2 or size < 110 or sum(bool(CLICKBAIT.search(r["title"])) for r in rows) > len(rows) * .1:
            continue
        txt = " ".join(r["title"] + r["summary"][:200] for r in rows[:10])
        zh, en = len(re.findall(r"[\u4e00-\u9fff]", txt)), len(re.findall(r"[A-Za-z]", txt))
        if zh < 100 and (en < 400 or not re.search(r"\b(the|and|of)\b", txt)):
            continue            # neither Chinese nor English: the reader would get it untranslated
        name = re.search(r'property=["\']og:site_name["\'][^>]*content=["\']([^"\']{2,40})', page) or re.search(r"<title[^>]*>([^<|–—·-]{2,40})", page)
        return dict(url=u, name=html.unescape(name[1]).strip() if name else h, lang="zh" if zh > en / 2 else "en", size=size, fresh=len(new))
    return None


def enrich_decode(b):
    import enrich
    return enrich.decode(b)


def known():
    return {host(f) for s in fetch.SOURCES for f in s["feeds"]} | {host(u) for _, _, _, _, u, _, _ in social.FEEDS for u in u.split()}


def seek_sites(S, live, most=8):
    """Who do readers vouch for? Sites behind highly voted stories of one past month, and outlets other newsrooms confirmed today."""
    vote, why, stories = collections.Counter(), {}, collections.Counter()
    back = S["ptr"].get("hn", 0)
    hi = int(NOW.timestamp()) - back * 30 * 86400
    for page in range(5):
        for h in js(f"https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=100&page={page}&numericFilters=points%3E150,created_at_i%3E{hi - 30 * 86400},created_at_i%3C{hi}")["hits"]:
            if h.get("url"):
                vote[host(h["url"])] += h["points"] / 300; stories[host(h["url"])] += 1; why[host(h["url"])] = "读者票选"
    S["ptr"]["hn"] = (back + 1) % 60
    for i in live.get("items", []):
        if i["src"] in ("masto", "lemmy") or (i.get("also") and i["src"] in ("sweep", "webzh", "weben", "twweb", "money", "moneyen", "moneytw", "aizh", "aien", "disczh")):
            h = host(i["link"]); vote[h] += .5; stories[h] += 1; why.setdefault(h, "别家证实过它的报道" if i.get("also") else "社交网络热传")
    have = known() | {host(f["url"]) for f in S["feeds"]} | set(S["dropped"])
    ok = [h for h, n in vote.most_common(600) if stories[h] >= 3 and n >= 1 and h and h not in have and not NEVER.search(h)]      # one lucky story is not enough
    a, b = [h for h in ok if why[h] == "读者票选"][:30], [h for h in ok if why[h] != "读者票选"][:30]
    cand = [h for n in range(30) for L in (b, a) for h in L[n:n + 1]]          # newsrooms and readers' favourites in turn

    def one(h):
        try:
            return h, probe(h)
        except Exception:
            return h, None
    added = []
    with ThreadPoolExecutor(8) as ex:
        for h, r in ex.map(one, cand):
            if not r:
                S["dropped"][h] = DAY       # asked once; not asked again for a while
            elif len(added) < most:
                r.update(since=DAY, zero=0, ok=False, why=why[h], kind="观点" if why[h] == "读者票选" else "新闻")
                added.append(r)
    S["feeds"] += added
    log(f"  looked at {len(cand)} sites, took {len(added)}")
    return added


def seek_tubes(S, most=5):
    """Channels behind the best-voted videos of all time, page by page."""
    p = S["ptr"].get("video", 0)
    hits = js(f"https://hn.algolia.com/api/v1/search?query=youtube.com&restrictSearchableAttributes=url&tags=story&hitsPerPage=40&page={p}&numericFilters=points%3E100")["hits"]
    S["ptr"]["video"] = p + 1 if hits else 0
    have, added, tried = {c[2] for c in social.TUBES} | set(S["dropped"]), [], {c[1] for c in social.TUBES}
    for h in hits:
        v = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", h.get("url") or "")
        if not v or len(added) >= most:
            continue
        try:
            who = js("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={v[1]}", safe=""))     # the public way to ask whose video it is
            name = who["author_name"]
            if name in tried or LOOSE.search(name):
                continue
            tried.add(name)
            cid = re.search(r'"externalId":"(UC[\w-]{22})"', get(who["author_url"]).decode("utf-8", "ignore"))[1]
            if cid in have:
                continue
            have.add(cid)
            x = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}").decode("utf-8", "ignore")
            told = sum(len(re.sub(r'https?:\S+|[#@]\S+', '', html.unescape(d))) > 250 for d in re.findall(r'<media:description>(.*?)</media:description>', x, re.S))      # a channel that explains its videos, not one lucky advert
            views, days = sorted(map(int, re.findall(r'statistics views="(\d+)"', x))), re.findall(r"<published>(\S+?)</published>", x)[1:]
            if len(views) < 5 or told < 5 or views[len(views) // 2] < 30000 or not days or NOW.timestamp() - social.iso(max(days)) > 60 * 86400:
                S["dropped"][cid] = DAY
                continue
            added.append(dict(kind="自动发现", name=name, cid=cid, since=DAY, zero=0))
        except Exception as e:
            log(f"  video {v[1]}: {str(e)[:60]}")
        time.sleep(1)
    S["tubes"] += added
    return added


# ---- follow ----------------------------------------------------------------

def words(S):
    """What people looked up most yesterday, minus what is searched every day anyway."""
    usual, out = " ".join(u for s in fetch.SOURCES for f in s["feeds"] for u in [urllib.parse.unquote(f)]), []
    for lang in ("zh", "en"):
        for back in (1, 2):
            d = NOW - timedelta(days=back)
            try:
                top = calm(f"https://{lang}.wikipedia.org/api/rest_v1/feed/featured/{d:%Y/%m/%d}").get("mostread", {}).get("articles", [])
            except Exception as e:
                log(f"  most read {lang}: {str(e)[:60]}")
                continue
            if top:
                break
        else:
            continue
        for a in top[:45]:
            w = re.sub(r"\s*[（(].*", "", (a.get("titles") or {}).get("normalized") or a["title"]).replace("_", " ")
            if len(w) > 1 and w not in usual and not re.search(r"^\d|^(Main Page|Special|Wikipedia)|列表|^List of|^Deaths in|^[A-Za-z]+$|sex|porn|色情|成人", w, re.I):
                out.append([w, lang])
    S["words"] = [dict(w=w, lang=l) for w, l in out[:60]]
    return S["words"]


# ---- judge -----------------------------------------------------------------

def judge(S, live):
    """After a week on trial a site stays only if it kept delivering; whatever is silent for long goes, or rests and is tried again."""
    n = {s["id"]: s.get("n", 0) for s in live.get("sources", [])}
    if len(n) < 50:                 # no live report to judge by
        return dict(kept=[], gone=[], asleep=[], awake=[])
    seen = collections.Counter(i["src"] for i in live["items"])
    tubes = {i.get("pub", "")[10:] for i in live["items"] if i["src"] in ("tube", "tubezh")}
    kept, gone, asleep, awake = [], [], [], []
    for f in S["feeds"]:
        if f["since"] == DAY:
            continue
        f["zero"] = 0 if seen.get(grown.feed_id(f["url"])) else f["zero"] + 1
        age = (datetime.fromisoformat(DAY) - datetime.fromisoformat(f["since"])).days
        if not f["ok"] and age >= TRIAL and f["zero"] < 3:
            f["ok"] = True; kept.append(f["name"])
    for L, limit, key in ((S["feeds"], 5, "url"), (S["tubes"], 45, "cid")):
        if L is S["tubes"] and tubes:      # none at all means the platform is down, not that every channel fell silent
            for t in L:
                t["zero"] = 0 if t["name"] in tubes else t["zero"] + 1
        for f in [f for f in L if f["zero"] >= limit]:
            L.remove(f); gone.append(f["name"]); S["dropped"][host(f["url"]) if key == "url" else f["cid"]] = DAY
    for L, most in ((S["feeds"], MAXFEEDS), (S["tubes"], MAXTUBES)):      # full: the newest and the silent make room first
        while len(L) > most:
            f = max(L, key=lambda f: (f["zero"], not f.get("ok"), f["since"])); L.remove(f); gone.append(f["name"])
    mine = {s["id"] for s in fetch.SOURCES if not s["id"].startswith("ev")}
    for i in mine & set(n):         # built-in sources: two silent weeks and it rests, then gets another chance
        if i in S["asleep"]:
            if (datetime.fromisoformat(DAY) - datetime.fromisoformat(S["asleep"][i])).days >= 14:
                del S["asleep"][i]; S["silent"][i] = 7; awake.append(i)
        else:
            S["silent"][i] = 0 if n[i] else S["silent"].get(i, 0) + 1
            if S["silent"][i] >= 14:
                S["asleep"][i] = DAY; asleep.append(i)
    S["silent"] = {k: v for k, v in S["silent"].items() if v}
    old = (datetime.fromisoformat(DAY) - timedelta(days=180)).strftime("%Y-%m-%d")
    S["dropped"] = {k: v for k, v in S["dropped"].items() if v > old}
    return dict(kept=kept, gone=gone, asleep=asleep, awake=awake)


# ---- save ------------------------------------------------------------------

def load_library():
    meta, index = kn.load(K / "meta.json", {}), kn.load(K / "index.json", [])
    cards = [c for n in range(meta["n"]) for c in kn.load(K / f"{n}.json", [])]
    return dict(meta=meta, index=index, cards=cards, ids={c["id"] for c in cards}, titles={c["title"] for c in cards})


def save_library(lib, new):
    """Add the new cards as new files. Checked first: on any doubt nothing is written."""
    meta, index = lib["meta"], lib["index"]
    good = [c for c in new if all(c.get(k) for k in ("id", "src", "kind", "title", "points", "link", "sub", "when", "pub", "imp")) and re.search("[\u4e00-\u9fff]", c["title"] + c["points"][0])]
    assert len(good) >= len(new) * .9, f"only {len(good)} of {len(new)} new cards are sound"
    assert len(index) == meta["n"] and len(lib["cards"]) == meta["cards"] == sum(map(len, index)), "library and index disagree"
    good.sort(key=lambda c: hashlib.sha1(c["id"].encode()).hexdigest())      # every file a mix of everything
    first, subs = meta["n"], collections.Counter(meta["subs"])
    for a in range(0, len(good), PER):
        f = good[a:a + PER]
        kn.dump(K / f"{meta['n']}.json", f)
        index.append([f"{c['title']}\t{c['sub']}\t{c['pub']}" for c in f])
        meta["n"] += 1
    subs.update(c["sub"] for c in good)
    meta.update(cards=meta["cards"] + len(good), grown=meta.get("grown", []) + list(range(first, meta["n"])), new=list(range(first, meta["n"])), subs=dict(subs.most_common()))
    kn.dump(K / "index.json", index)
    kn.dump(K / "meta.json", meta)
    return good


def main():
    S = {"feeds": [], "tubes": [], "words": [], "dropped": {}, "silent": {}, "asleep": {}, "ptr": {}, "log": [], **kn.load(STATE, {})}
    lib = load_library()
    lib["saved"] = set(lib["ids"])
    waiting = [c for c in kn.load(WAIT, []) if c["id"] not in lib["saved"]]      # a run may have stopped between saving them and crossing them off
    lib["ids"] |= {c["id"] for c in waiting}
    if S["log"] and S["log"][-1]["day"] == DAY and "--again" not in sys.argv:      # today's round is done: only finish what was left untranslated
        if not waiting:
            return log("already evolved today")
        new, rest = chinese(waiting, 1500)
        if new:
            new, d = save_library(lib, new), S["log"][-1]
            subs, src = collections.Counter(dict(d["subs"])), collections.Counter(dict(d["src"]))
            subs.update(c["sub"] for c in new); src.update(c["pub"] for c in new)
            d.update(cards=d["cards"] + len(new), total=lib["meta"]["cards"], subs=subs.most_common(), src=src.most_common())
            kn.dump(STATE, S)
        queue(rest, lib["saved"] | {c["id"] for c in new})
        return log(f"finished {len(new)} cards that were waiting, {len(rest)} still are")
    before = lib["meta"]["cards"]
    live = attempt(js, LIVE, 60) or {}
    verdict = attempt(judge, S, live) or dict(kept=[], gone=[], asleep=[], awake=[])
    sites, tubes = attempt(seek_sites, S, live) or [], attempt(seek_tubes, S) or []
    raw = []
    for f in (encyclopedia, papers, answers):
        raw += attempt(f, S, lib) or []
    hot = attempt(words, S) or []
    ready, rest = chinese(waiting + raw)
    new = save_library(lib, ready) if ready else []
    queue(rest, lib["saved"] | {c["id"] for c in new})
    by = collections.Counter(c["sub"] for c in new)
    L = live.get("items", [])
    need = [i for i in L if not re.search("[\u4e00-\u9fff]", i["title"]) or i.get("title_zh")]
    S["days"] = S.get("days", 0) + 1
    S["log"] = (S["log"] + [dict(day=DAY, t=int(NOW.timestamp()), cards=len(new), total=before + len(new), subs=by.most_common(), src=collections.Counter(c["pub"] for c in new).most_common(), sites=[[f["name"], f["why"], host(f["url"])] for f in sites],
                tubes=[t["name"] for t in tubes], words=[w["w"] for w in hot[:12]], nwords=len(hot), live=len(L), zh=round(100 * sum(bool(i.get("title_zh")) for i in need) / max(1, len(need))), feeds=len(S["feeds"]), **verdict)])[-90:]
    kn.dump(STATE, S)
    log(json.dumps(S["log"][-1], ensure_ascii=False))


if __name__ == "__main__":
    main()
