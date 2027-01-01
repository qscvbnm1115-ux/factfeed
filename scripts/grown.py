"""What the daily evolution (evolve.py) has learnt, read back by the news update: sites on trial, channels, yesterday's words, resting sources, the diary."""
import hashlib, json, os
from pathlib import Path

STATE = Path(__file__).resolve().parent.parent / "data" / "evolve.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "qscvbnm1115-ux/factfeed")
try:
    S = json.loads(STATE.read_text(encoding="utf-8"))
except Exception:       # before the first day, or a damaged file: the app simply runs without it
    S = {}
ASLEEP = set(S.get("asleep", {}))
TUBES = [(t["kind"], t["name"], t["cid"]) for t in S.get("tubes", [])]
feed_id = lambda u: "ev" + hashlib.sha1(u.encode()).hexdigest()[:8]


def rss(bing):
    out = [dict(id=feed_id(f["url"]), name=f["name"], lang=f["lang"], topic="自动找到的来源" if f["ok"] else "试用中的来源", kind=f["kind"], hours=240, cap=12 if f["ok"] else 5, feeds=[f["url"]]) for f in S.get("feeds", [])]
    for lang, name in (("zh", "大家在查"), ("en", "世界在查")):
        ws = [w["w"] for w in S.get("words", []) if w["lang"] == lang]
        if ws:
            out.append(dict(id="evw" + lang, name=name, lang=lang, topic="昨天最多人查的词", kind="新闻", hours=96, cap=90, feeds=[bing(w, lang) for w in ws]))
    return out


def diary(get=None, now=None):
    """The latest entry as a card for the feed."""
    if not S.get("log"):
        return []
    d, n = S["log"][-1], S.get("days", len(S["log"]))
    j = lambda L, k=8: "、".join(L[:k]) + (f" 等 {len(L)} 个" if len(L) > k else "")
    ps = [f"知识：今天长了 {d['cards']:,} 条，现在共有 {d['total']:,} 条。" + (f"长得最多的是{j([f'{a}（{b}）' for a, b in d['subs']], 5)}。" if d["subs"] else "")]
    if d["src"]:
        ps.append("它们来自" + "、".join(f"{a} {b} 条" for a, b in d["src"]) + "。")
    ps.append(f"新来源：{'、'.join(f'{a}（{b}）' for a, b, _ in d['sites'])}。先试用一周，写得勤、有内容才留下。" if d["sites"] else "新来源：今天没有找到够格的。")
    if d["tubes"]:
        ps.append(f"新频道：{j(d['tubes'])}。")
    if d["words"]:
        ps.append(f"跟上大家：昨天很多人在查{j(d['words'], 10)}，今天会全网多找 {d['nwords']} 个这样的词。")
    if d["kept"]:
        ps.append(f"试用通过：{j(d['kept'])}。")
    if d["gone"]:
        ps.append(f"淘汰：{j(d['gone'])}，太久没有新内容。")
    if d["asleep"] or d["awake"]:
        ps.append(f"原有来源：{len(d['asleep'])} 个两周没动静，先休息；{len(d['awake'])} 个叫醒重试。")
    if d["live"]:
        ps.append(f"自我检查：今天有 {d['live']:,} 条资讯，外文标题有 {d['zh']}% 翻成了中文。")
    return [dict(src="evo", kind="进化日记", title=f"第 {n} 天：又长了 {d['cards']:,} 条知识、{len(d['sites']) + len(d['tubes'])} 个新来源", points=ps, link=f"https://github.com/{REPO}/commits/main/data/evolve.json", pub="自动进化", t=d["t"], prov="一手", imp=7.8, when=d["day"],
                 note="这个系统每天自己跑一次。新来源是按「谁被多人推荐、谁被别家证实」挑的，挑错了会自己淘汰。")]
