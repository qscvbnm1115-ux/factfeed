"""Sound and first-hand documents: serious podcasts that play inside the card, and new government rules in their own words."""
import html, json, random, re, sys, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

BBC, NPR = "https://podcasts.files.bbci.co.uk/{}.rss", "https://feeds.npr.org/{}/podcast.xml"
SHOWS = [("In Our Time", BBC, "b006qykl"), ("The Global Story", BBC, "w13xtvsd"), ("Global News", BBC, "p02nq0gn"), ("The Documentary", BBC, "p02nq0lx"), ("50 Things That Made the Modern Economy", BBC, "p04b1g3c"),
         ("More or Less", BBC, "p02nrss1"), ("Thinking Allowed", BBC, "b006qy05"), ("Witness History", BBC, "p004t1hd"), ("The Inquiry", BBC, "p029399x"), ("Analysis", BBC, "b006r4vz"), ("The Reith Lectures", BBC, "p00fzl9g"),
         ("Science in Action", BBC, "p002vsnb"), ("The Life Scientific", BBC, "b015sqc7"), ("You're Dead to Me", BBC, "p07mdbhg"), ("Discovery", BBC, "p002w557"), ("CrowdScience", BBC, "p04d42rc"), ("A History of the World in 100 Objects", BBC, "b00nrtd2"),
         ("Planet Money", NPR, 510289), ("TED Radio Hour", NPR, 510298), ("Throughline", NPR, 510333), ("Short Wave", NPR, 510351), ("Consider This", NPR, 510355)]


def podcasts(get, now):
    """The newest episodes of each show and a few from its archive, different ones every day."""
    rnd = random.Random(now.strftime("%Y%m%d"))

    def show(s):
        name, base, key = s
        try:
            r = ET.fromstring(get(base.format(key), 25))
        except Exception as e:
            print(f"  skip podcast {name}: {str(e)[:60]}", file=sys.stderr)
            return []
        eps, out = r.findall(".//item"), []
        for n, i in [(n, i) for n, i in enumerate(eps[:2])] + [(9, i) for i in rnd.sample(eps[2:], min(4, len(eps[2:])))]:
            text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(i.findtext("description") or "")))).strip()
            ps = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", text) if len(p) > 30 and not re.search(r"http|www\.|sponsor|donate|subscribe|podcast\+|@|adchoices|privacy|Producer|Presenter|Editor|Sounds app", p, re.I)][:9]
            e, when = i.find("enclosure"), None
            try:
                when = parsedate_to_datetime(i.findtext("pubDate"))
            except Exception:
                pass
            if e is None or sum(map(len, ps)) < 120:
                continue
            out.append(dict(src="pod", kind="音频", title=f"{(i.findtext('title') or '').strip()}", points=ps, link=(i.findtext("link") or "").strip() or e.get("url").replace("http://", "https://"), audio=e.get("url").replace("http://", "https://"), pub=("BBC " if base is BBC else "NPR ") + name,
                            imp=6.8 if n == 0 else 6, note="英文节目，这里是中文简介。点播放直接听。", **({"t": int(when.timestamp())} if when and n < 9 else {"when": when.strftime("%Y-%m-%d") if when else "往期"})))
        return out
    with ThreadPoolExecutor(6) as ex:
        return [c for r in ex.map(show, SHOWS) for c in r]


def rules(get, now):
    """New US federal rules marked significant, and presidential documents, with the government's own summary."""
    out, base = [], "https://www.federalregister.gov/api/v1/documents.json?per_page=15&order=newest&fields[]=title&fields[]=abstract&fields[]=html_url&fields[]=publication_date&fields[]=type&fields[]=agency_names&"
    for q in ("conditions[significant]=1", "conditions[type][]=PRESDOCU"):
        for r in json.loads(get(base + q, 25))["results"]:
            ps = [p for p in re.split(r"(?<=[.])\s+(?=[A-Z])", re.sub(r"\s+", " ", r.get("abstract") or "")) if len(p) > 25][:8]
            if ps:
                out.append(dict(src="rules", kind="一手文件", title=r["title"], points=ps, link=r["html_url"], pub="美国联邦公报", when=r["publication_date"], imp=6.6, prov="一手",
                                note=f"美国政府正式公布的文件，发布机构：{'、'.join((r.get('agency_names') or [])[:2])}。它写的是政府要怎么做，也带着政府立场。"))
    return out
