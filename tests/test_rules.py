"""What must hold for every input. Each test is a bug that once happened, or a rule the code relied on without saying so.   pip install hypothesis pytest; pytest tests"""
import copy, html, json, pathlib, re, sys, urllib.error
from datetime import datetime, timedelta, timezone
import pytest
from hypothesis import given, settings, strategies as st, HealthCheck
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import desk, enrich, evolve, fetch, grown, knowledge as kn, social, sources

settings.register_profile("app", max_examples=150, deadline=None, suppress_health_check=list(HealthCheck))
settings.load_profile("app")
NOW = datetime(2027, 1, 2, 8, tzinfo=timezone.utc)
line = st.text(st.characters(codec="utf-8", exclude_categories=("Cs", "Cc")), min_size=1, max_size=60).filter(str.strip)
bits = st.lists(st.sampled_from(["<b>", "</p>", "&amp;", "&lt;i&gt;", "&#39;", "&amp;quot;", "新闻", " a < b ", "x", "\\frac{a}{b}", "$x^2$", "{\\displaystyle ", "}", "{", "**", "，"]), max_size=14).map("".join)


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    monkeypatch.setattr(fetch, "get", lambda *a, **k: pytest.fail("a test reached for the network"))
    for m, n in ((desk, "KEPT"), (fetch, "POOL"), (fetch, "CACHE"), (social, "KEPT"), (evolve, "WAIT"), (evolve, "STATE")):
        monkeypatch.setattr(m, n, tmp_path / (n + ".json"))
    monkeypatch.setattr(evolve, "K", tmp_path / "k")
    fetch.LIMITED.clear()


# ---- translation -----------------------------------------------------------

def google(f):
    """A stand-in for the translator: f maps the lines of one request to the lines of the answer."""
    import urllib.parse
    def get(url, timeout=20, form=None):
        ls = urllib.parse.parse_qs(form.decode(), keep_blank_values=True)["q"][0].split("\n")
        return json.dumps([[["\n".join(f(ls)), None]]]).encode()
    return get


@given(st.lists(line, max_size=90, unique=True), st.sets(st.integers(0, 89)))
def test_each_line_gets_its_own_translation_even_when_answers_lose_lines(ls, bad):
    spoil = {ls[i] for i in bad if i < len(ls)}
    fetch.get = google(lambda q: ["译" + x for x in q][: -1 if len(q) > 1 and spoil & set(q) else None])
    out = fetch.translate_lines(ls)
    assert set(out) == set(ls) and all(out[l] == fetch.fix_zh(l, ("译" + l).strip()) for l in ls)


@given(st.integers(1, 400))
def test_told_to_slow_down_means_stop_at_once(n):
    fetch.LIMITED.clear()
    asked = []
    def no(*a):
        asked.append(1); raise urllib.error.HTTPError("", 429, "slow down", {}, None)
    fetch.get = no
    assert fetch.translate_lines([f"line {i} " + "x" * 200 for i in range(n)]) == {} and len(asked) <= 3      # one per worker at most


@given(st.lists(line, min_size=1, max_size=20, unique=True))
def test_an_empty_translation_is_never_remembered(ls):
    fetch.LIMITED.clear(); fetch.CACHE.unlink(missing_ok=True)
    fetch.get = google(lambda q: ["" for _ in q])
    fetch.add_translations([dict(src="x", title=l, points=[l]) for l in ls], {"x": "en"})
    assert all(json.loads(fetch.CACHE.read_text()).values())


def test_words_the_translator_gets_wrong():
    assert "大模型" in fetch.fix_zh("How LLMs work", "法学硕士如何运作") and "罢工" not in fetch.fix_zh("US air strike hits base", "美国空中罢工击中基地")


# ---- text ------------------------------------------------------------------

@given(bits)
def test_clean_leaves_no_tags_or_entities_and_is_stable(s):
    c = fetch.clean(s)
    assert not re.search(r"</?[a-z]+>|&(amp|lt|gt|quot|#39);", c) and fetch.clean(c) == c


@given(bits | st.text(max_size=80))
def test_formula_code_never_reaches_the_reader_and_never_hangs(s):
    assert "\\displaystyle" not in kn.plain(s).replace("{\\displaystyle", "", 0) or "{\\displaystyle" not in s
    assert not re.search(r"[\\{}]", kn.tex(s))


@given(st.sampled_from(["gbk", "gb2312", "utf-8", "big5"]), st.text("新闻标题国内生产总值", min_size=1, max_size=30))
def test_chinese_pages_in_any_encoding(enc, s):
    try:
        b = f'<meta charset="{enc}">{s}'.encode(enc)
    except UnicodeEncodeError:
        return
    assert enrich.decode(b).endswith(s)


@given(st.binary(max_size=200))
def test_any_bytes_decode(b):
    enrich.decode(b); enrich.decode(b'charset="nonsense-9"' + b)


@given(st.text(max_size=900), st.text(max_size=40))
def test_outline_is_short(s, t):
    p, n, _ = fetch.outline(dict(title=t, summary=s))
    assert len(p) <= 6 and len(n) <= 4 and all(0 < len(x) <= 420 for x in p) and len(set(p)) == len(p)


@given(st.text(max_size=200))
def test_pictures_are_https_photos(u):
    for x in (u, "http://" + u, "https://" + u):
        assert enrich.pic(x) == "" or enrich.pic(x).startswith("https://")


# ---- feeds -----------------------------------------------------------------

@given(st.sampled_from(["javascript:alert(1)", "data:text/html,x", "https://a.b/c", "http://a.b", "", "ftp://x/y", " https://a.b/c "]), bits)
def test_only_web_links_survive(link, t):
    raw = f"<rss><channel><item><title>{html.escape(t)}</title><link>{html.escape(link)}</link><description>{html.escape(t)}</description></item></channel></rss>".encode()
    assert all(re.match("https?://", r["link"]) for r in fetch.parse_feed(raw, None))


@given(st.integers(1, 12), st.integers(1, 28), st.datetimes(datetime(2026, 1, 1), datetime(2029, 1, 1)))
def test_a_date_without_a_year_is_never_in_the_future(m, d, now):
    now = now.replace(tzinfo=timezone.utc)
    fetch.get = lambda u, *a: f"x\n### [T](https://a.b) ⭐️ 9.0/10\n\nbody text here\n\nsrc · {m}月{d}日 10:00\n".encode()
    assert all(r["date"] <= now + timedelta(days=1) for r in fetch.fetch_horizon(now))


card = st.fixed_dictionaries(dict(id=st.integers(0, 12).map(lambda n: f"a-{n}"), src=st.sampled_from(["bbc", "voices", "launch", "webzh"]), title=bits.map(lambda s: "题" + s) | st.text(min_size=250, max_size=900),
    link=st.sampled_from(["https://a.b/1", "https://a.b/2", "javascript:x", "", "http://c.d"]), points=st.lists(bits, max_size=4), imp=st.floats(-5, 14), t=st.none() | st.integers(0, 2_000_000_000)),
    optional=dict(rel=st.lists(st.integers(0, 15).map(lambda n: f"a-{n}"), max_size=4), title_zh=bits, points_zh=st.lists(bits, max_size=4), img=st.sampled_from(["http://x/y.jpg", "https://x/y.jpg", ""])))


@given(st.lists(card, max_size=14))
def test_whatever_comes_in_what_goes_out_is_sound(items):
    now = int(NOW.timestamp())
    out = fetch.sound(copy.deepcopy(items), now)
    ids = [i["id"] for i in out]
    assert len(set(ids)) == len(ids)
    links = [i["link"] for i in out if i["src"] != "voices"]
    assert len(set(links)) == len(links)
    for i in out:
        assert re.match("https?://", i["link"]) and 0 <= i["imp"] <= 10 and any(p.strip() for p in i["points"]) and len(i["title"]) <= 300 and i["title"].strip()
        assert i["src"] == "launch" or not i["t"] or i["t"] <= now
        assert all(r in ids and r != i["id"] for r in i.get("rel", [])) and not re.search("&(amp|lt|gt|quot);", i["title"] + "".join(i["points"]))
    assert fetch.sound(copy.deepcopy(out), now) == out      # nothing left to repair


def stories(n=st.integers(0, 40)):
    words = "iran strikes base overnight central bank raises rates again storm hits coast town workers strike over wages court blocks tariff order".split()
    return st.lists(st.fixed_dictionaries(dict(src=st.sampled_from(["bbc", "dw", "webzh", "weben", "snopes"]), title=st.lists(st.sampled_from(words), min_size=4, max_size=8).map(" ".join), link=st.integers(0, 30).map(lambda k: f"https://x/{k}"))), max_size=25)


@given(stories())
def test_folding_copies_loses_no_story_and_no_one_confirms_himself(items):
    items = [dict(i, points=["p"], nums=[], subj=[], pub="P" + i["src"]) for i in items]
    names = {i["src"]: i["src"] for i in items}
    out = fetch.cross_check(copy.deepcopy(items), names)
    assert all(i["pub"] not in i["also"] for i in out)
    for i in items:                  # what was dropped has a near twin that stayed
        same = [fetch.tokens(j["title"]) for j in items if j["link"] == i["link"]]      # one address is one story, whatever the headline
        assert any(o["link"] == i["link"] or len(a & fetch.tokens(o["title"])) >= .4 * max(len(a), len(fetch.tokens(o["title"]))) for o in out for a in same)


@given(st.lists(st.integers(0, 30), unique=True), st.lists(st.integers(0, 30), unique=True))
def test_the_small_update_gives_exactly_the_new_feed(a, b):
    mk = lambda L, t: dict(updated=t, sources=[t], items=[dict(id=str(x), title="t") for x in L])
    old, new = mk(a, 1), mk(b, 2)
    d = fetch.delta(old, new)
    got = [i for i in old["items"] if i["id"] not in set(d["gone"])] + d["items"]
    assert d["from"] == 1 and d["updated"] == 2 and sorted(i["id"] for i in got) == sorted(i["id"] for i in new["items"])


def test_small_update_carries_changed_prices_but_not_drifting_weights():
    old = [dict(id="m", points=["100"], imp=5), dict(id="n", points=["x"], imp=5)]
    new = [dict(id="m", points=["101"], imp=5), dict(id="n", points=["x"], imp=6)]
    assert [i["id"] for i in fetch.delta(dict(updated=1, items=old), dict(updated=2, items=new))["items"]] == ["m"]


@given(st.lists(st.integers(0, 6), max_size=40))
def test_pool_keeps_finds_and_old_files_still_open(ks):
    fetch.POOL.write_text(json.dumps([dict(src="webzh", link=f"o{k}", t=int(NOW.timestamp()), nums=[], subj=[]) for k in set(ks)]))
    new = [dict(src="webzh", link="o0", t=int(NOW.timestamp()), nums=[], subj=[], title="n")]
    back = fetch.pooled(new, NOW)
    assert {i["link"] for i in back} == {f"o{k}" for k in ks} - {"o0"}


# ---- YouTube ---------------------------------------------------------------

def channel(u, *_):
    v = u[-11:]
    return (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/"><entry><yt:videoId>{v}</yt:videoId><title>Why metals bend</title>'
            f'<link href="https://www.youtube.com/watch?v={v}"/><published>{NOW.isoformat()}</published><media:group><media:description>' + "Metals bend because rows of atoms slip past one another in the crystal. This is how it works in real bridges. " * 2
            + '</media:description><media:community><media:statistics views="90000"/></media:community></media:group></entry></feed>').encode()


@settings(max_examples=12)
@given(st.lists(st.booleans(), min_size=1, max_size=5))
def test_an_outage_never_loses_videos_and_every_channel_gets_its_turn(up):
    social.KEPT.unlink(missing_ok=True)
    def down(*a): raise OSError("503")
    before = 0
    for k, ok in enumerate(up):
        n = len(social.youtube(channel if ok else down, NOW + timedelta(hours=k), 18))
        assert n >= before
        before = n
    for k in range(len(social.TUBES) // 18 + 2):
        n = len(social.youtube(channel, NOW + timedelta(days=1, hours=k), 18))
    assert n == len({c[2] for c in social.TUBES})


# ---- evolution -------------------------------------------------------------

def mkcard(n, src="qa"):
    return dict(id=f"q{n}", src=src, kind="问答", title=f"Question {n}", points=["A long answer that explains the matter in some detail, so that it is worth keeping for good, as number " + str(n)], link=f"https://x/{n}", when="数学", imp=5)


def library(n):
    c = [dict(mkcard(f"old{k}"), title=f"旧{k}", sub="数学", pub="网友问答", points=["一" * 70]) for k in range(n)]
    for a in range(0, n, 160):
        kn.dump(evolve.K / f"{a // 160}.json", c[a:a + 160])
    f = [c[a:a + 160] for a in range(0, n, 160)]
    kn.dump(evolve.K / "index.json", [[f"{x['title']}\t数学\t网友问答" for x in g] for g in f])
    kn.dump(evolve.K / "meta.json", dict(n=len(f), cards=n, subs={"数学": n}))


@settings(max_examples=25)
@given(st.integers(1, 330), st.integers(1, 200))
def test_the_library_only_grows_and_its_files_index_and_count_agree(old, new):
    import shutil; shutil.rmtree(evolve.K, ignore_errors=True)
    library(old)
    evolve.save_library(evolve.load_library(), [dict(mkcard(k), title=f"新{k}", sub="物理", pub="网友问答", points=["二" * 70]) for k in range(new)])
    m, i = json.loads((evolve.K / "meta.json").read_text()), json.loads((evolve.K / "index.json").read_text())
    f = [json.loads((evolve.K / f"{n}.json").read_text()) for n in range(m["n"])]
    assert m["cards"] == old + new == sum(map(len, f)) == sum(m["subs"].values()) and [len(x) for x in f] == [len(x) for x in i]
    assert all(x["title"] == y.split("\t")[0] for a, b in zip(f, i) for x, y in zip(a, b))


@settings(max_examples=25)
@given(st.lists(st.sampled_from(["up", "down", "half"]), min_size=1, max_size=5), st.integers(1, 60))
def test_no_card_is_lost_or_doubled_however_often_the_translator_fails(days, each):
    waiting, done, made = [], [], 0
    for d in days + ["up"]:
        raw = [mkcard(made + k) for k in range(each)]; made += each
        fetch.translate = lambda ls: None if d == "down" else ["中" + l for l in ls]
        fetch.translate_lines = lambda ls, budget=0: {l: "中文译文" + l for n, l in enumerate(ls) if d == "up" or n % 2}
        ok, waiting = evolve.chinese(waiting + raw)
        done += ok
    assert not waiting and sorted(c["id"] for c in done) == sorted(f"q{n}" for n in range(made))


def test_a_queue_too_long_to_keep_is_not_cut():
    kn.dump(evolve.WAIT, [])
    evolve.queue([mkcard(n) for n in range(3500)], set())
    assert len(kn.load(evolve.WAIT, [])) == 3500


def test_cards_saved_just_before_a_crash_are_not_saved_twice():
    evolve.queue([mkcard(n) for n in range(10)], {"q3", "q4"})
    assert [c["id"] for c in kn.load(evolve.WAIT, [])] == [f"q{n}" for n in range(10) if n not in (3, 4)]


@given(st.integers(1, 90))
def test_a_platform_outage_evicts_no_channel(days):
    S = dict(feeds=[], tubes=[dict(name=f"c{k}", cid=f"u{k}", since="2026-12-01", zero=0) for k in range(5)], dropped={}, silent={}, asleep={})
    live = dict(sources=[dict(id=f"s{k}", n=5) for k in range(60)], items=[dict(src="bbc")])
    for _ in range(days):
        evolve.judge(S, live)
    assert len(S["tubes"]) == 5


# ---- social desk, diary ----------------------------------------------------

@given(st.lists(st.tuples(st.text("abc 新&<#", min_size=1, max_size=12).filter(str.strip), st.integers(0, 9_999_999)), min_size=1, max_size=60))
def test_x_trends_read_back(ts):
    import urllib.parse
    page = "<ol class=x>" + "".join(f'<li><span class=trend-name><a href="https://twitter.com/search?q={urllib.parse.quote(t)}" class=trend-link>{html.escape(t)}</a><span class=tweet-count data-count={n}>x</span></span></li>' for t, n in ts) + "</ol><ol><li>older</ol>"
    assert [r[0] for r in desk.x_topics(page)] == [t for t, _ in ts][:50]


def test_the_diary_reads_every_day_on_record():
    for d in grown.S.get("log", []):
        grown.S, keep = dict(grown.S, log=[d]), grown.S
        assert grown.diary()[0]["points"]
        grown.S = keep


@given(st.lists(st.tuples(st.sampled_from(["AI 日报 (AI Daily)", "捡漏神器 (x)", "站点导航"]), line, line), max_size=8))
def test_dawn_reads_its_plain_text_and_skips_the_rest(rows):
    md = "# x\n" + "".join(f"## {s}\n- [{t}](https://a.b/{n})（源）：{p}{'长' * 20}\n" for n, (s, t, p) in enumerate(rows) for t in [re.sub(r"[\\[\\]()]", "", t) or "题"])
    got = social.dawn(lambda *a: md.encode(), NOW)
    assert len(got) == sum(s != "站点导航" for s, _, _ in rows) and all(c["link"].startswith("https://a.b/") and c["points"] for c in got)


@given(st.lists(st.lists(st.sampled_from(["以色列称伊朗最高领袖身亡", "伊朗最高领袖身亡 以色列称", "今天天气真不错啊", "新年第一天大家好"]), max_size=4), min_size=1, max_size=7), st.integers(0, 200))
def test_hot_everywhere_counts_each_platform_once(ls, hours):
    seen, now = {}, 1_800_000_000
    lists = {f"平台{n}": [[t, "https://x"] for t in l] for n, l in enumerate(ls)}
    desk.together(lists, seen, now)
    for t, u, s in desk.together(lists, seen, now + hours * 3600):
        k = int(re.search(r"(\d+) 个平台", s)[1])
        assert 3 <= k <= len(ls)
    assert all(now + hours * 3600 - at <= 3 * 86400 for at in seen.values())
