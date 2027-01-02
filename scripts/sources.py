"""Everything beyond the original ten outlets: world media, whole-web news search, science, history, forecasts, trends.

rss()  -> extra SOURCES entries handled by fetch.py's normal pipeline
apis() -> ready-made cards from JSON APIs (forecast markets, launches, earthquakes, trending topics, on this day)
Card "kind" tells the reader what they are looking at: 新闻 观点 预测 热议 历史 知识 研究 核查 日程.
"""
import json, random, re, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from disk import load
import deeper, local, money, social

F = [  # id, name, lang, topic, url, hours kept, kind
    ("bbc", "BBC", "en", "全球", "https://feeds.bbci.co.uk/news/world/rss.xml", 72, "新闻"),
    ("bbcsci", "BBC 科学", "en", "科学", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", 336, "新闻"),
    ("bbchealth", "BBC 健康", "en", "健康", "https://feeds.bbci.co.uk/news/health/rss.xml", 336, "新闻"),
    ("bbcin", "BBC 印度", "en", "印度", "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml", 168, "新闻"),
    ("bbcaf", "BBC 非洲", "en", "非洲", "https://feeds.bbci.co.uk/news/world/africa/rss.xml", 168, "新闻"),
    ("bbcla", "BBC 拉美", "en", "拉美", "https://feeds.bbci.co.uk/news/world/latin_america/rss.xml", 168, "新闻"),
    ("bbczh", "BBC 中文", "zh", "全球", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", 168, "新闻"),
    ("dw", "德国之声", "zh", "欧洲", "https://rss.dw.com/rdf/rss-chi-all", 168, "新闻"),
    ("dwen", "DW", "en", "欧洲", "https://rss.dw.com/rdf/rss-en-all", 72, "新闻"),
    ("aljazeera", "半岛电视台", "en", "中东", "https://www.aljazeera.com/xml/rss/all.xml", 72, "新闻"),
    ("un", "联合国新闻", "zh", "国际", "https://news.un.org/feed/subscribe/zh/news/all/rss.xml", 240, "新闻"),
    ("f24", "France 24", "en", "欧洲", "https://www.france24.com/en/rss", 72, "新闻"),
    ("npr", "NPR", "en", "美国", "https://feeds.npr.org/1001/rss.xml", 72, "新闻"),
    ("abcau", "澳洲 ABC", "en", "大洋洲", "https://www.abc.net.au/news/feed/51120/rss.xml", 72, "新闻"),
    ("jt", "日本时报", "en", "日本", "https://www.japantimes.co.jp/feed/", 72, "新闻"),
    ("jtoday", "Japan Today", "en", "日本", "https://japantoday.com/feed", 72, "新闻"),
    ("premium", "尼日利亚优质时报", "en", "非洲", "https://www.premiumtimesng.com/feed", 72, "新闻"),
    ("maverick", "南非独行者日报", "en", "非洲", "https://www.dailymaverick.co.za/dmrss/", 96, "新闻"),
    ("pk", "巴基斯坦论坛报", "en", "南亚", "https://tribune.com.pk/feed/home", 72, "新闻"),
    ("philstar", "菲律宾星报", "en", "东南亚", "https://www.philstar.com/rss/headlines", 96, "新闻"),
    ("ltn", "自由时报", "zh", "台湾", "https://news.ltn.com.tw/rss/all.xml https://news.ltn.com.tw/rss/politics.xml https://news.ltn.com.tw/rss/society.xml", 72, "新闻"),
    ("udn", "联合报", "zh", "台湾", "https://udn.com/news/rssfeed/6638", 72, "新闻"),
    ("pts", "公视", "zh", "台湾", "https://news.pts.org.tw/xml/newsfeed.xml", 96, "新闻"),
    ("newtalk", "新头壳", "zh", "台湾", "https://newtalk.tw/rss/all", 72, "新闻"),
    ("labornotes", "Labor Notes", "en", "工运", "https://labornotes.org/feed https://labornotes.org/rss.xml", 1440, "新闻"),
    ("pdispatch", "Peoples Dispatch", "en", "社会运动", "https://peoplesdispatch.org/feed/", 720, "新闻"),
    ("europarl", "欧洲议会", "en", "议会", "https://www.europarl.europa.eu/rss/doc/press-releases/en.xml", 720, "新闻"),
    # first-hand: the body that did or measured the thing is the one speaking
    ("wh", "白宫", "en", "美国政府", "https://www.whitehouse.gov/news/feed/", 240, "新闻"),
    ("sec", "美国证监会", "en", "金融监管", "https://www.sec.gov/news/pressreleases.rss", 720, "新闻"),
    ("boe", "英国央行", "en", "金融", "https://www.bankofengland.co.uk/rss/news", 336, "新闻"),
    ("nobel", "诺贝尔奖官网", "en", "科学", "https://www.nobelprize.org/feed/", 2400, "知识"),
    ("arxivai", "arXiv 论文", "en", "人工智能", "https://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=25", 240, "研究"),
    ("arxivsp", "arXiv 论文", "en", "天文", "https://export.arxiv.org/api/query?search_query=cat:astro-ph.GA+OR+cat:astro-ph.EP&sortBy=submittedDate&sortOrder=descending&max_results=25", 240, "研究"),
    ("fed", "美联储", "en", "金融", "https://www.federalreserve.gov/feeds/press_all.xml", 720, "新闻"),
    ("nasa", "NASA", "en", "宇宙", "https://www.nasa.gov/feed/", 720, "新闻"),
    ("sciencedaily", "ScienceDaily", "en", "科学", "https://www.sciencedaily.com/rss/all.xml", 336, "研究"),
    ("phys", "Phys.org", "en", "科学", "https://phys.org/rss-feed/", 168, "研究"),
    ("quanta", "Quanta", "en", "科学", "https://www.quantamagazine.org/feed/", 2400, "知识"),
    ("conversation", "The Conversation", "en", "学者观点", "https://theconversation.com/global/articles.atom", 336, "观点"),
    ("aeon", "Aeon", "en", "思想", "https://aeon.co/feed.rss", 2400, "观点"),
    ("atlas", "Atlas Obscura", "en", "奇闻", "https://www.atlasobscura.com/feeds/latest", 720, "知识"),
    ("smithsonian", "史密森尼杂志", "en", "历史", "https://www.smithsonianmag.com/rss/history/", 2400, "历史"),
    ("smithsci", "史密森尼科学", "en", "自然", "https://www.smithsonianmag.com/rss/science-nature/", 2400, "知识"),
    ("owid", "Our World in Data", "en", "数据", "https://ourworldindata.org/atom.xml", 4400, "知识"),
    ("ars", "Ars Technica", "en", "科技", "https://feeds.arstechnica.com/arstechnica/index", 96, "新闻"),
    ("krebs", "Krebs 安全", "en", "网络安全", "https://krebsonsecurity.com/feed/", 1440, "新闻"),
    ("ithome", "IT之家", "zh", "科技", "https://www.ithome.com/rss/", 48, "新闻"),
    ("solidot", "Solidot", "zh", "科技", "https://www.solidot.org/index.rss", 168, "新闻"),
    ("sspai", "少数派", "zh", "数码生活", "https://sspai.com/feed", 240, "观点"),
]

CAPS = {"udn": 130, "newtalk": 60, "ltn": 70}
TW = ("台北 新北 桃園 台中 台南 高雄 基隆 新竹 苗栗 彰化 南投 雲林 嘉義 屏東 宜蘭 花蓮 台東 澎湖 金門 馬祖 立法院 行政院 總統府 賴清德 國民黨 民進黨 民眾黨 "
      "兩岸 台積電 台股 勞動部 工會 抗議 陳情 環保 原住民 移工 健保 詐騙 房價 國防 食安 颱風 地震 捷運 台鐵 夜市 藝人 棒球").split()
COUNTIES = ("台北市 新北市 桃園市 台中市 台南市 高雄市 基隆市 新竹市 新竹縣 苗栗縣 彰化縣 南投縣 雲林縣 嘉義市 嘉義縣 屏東縣 宜蘭縣 花蓮縣 台東縣 澎湖縣 金門縣 連江縣").split()
# the whole world, a slice at a time: each run searches the next 60 names, and pool.json keeps what earlier runs found
WORLD = """阿富汗 阿尔巴尼亚 阿尔及利亚 安道尔 安哥拉 阿根廷 亚美尼亚 澳大利亚 奥地利 阿塞拜疆 巴哈马 巴林 孟加拉国 巴巴多斯 白俄罗斯 比利时 伯利兹 贝宁 不丹 玻利维亚 波黑 博茨瓦纳
巴西 文莱 保加利亚 布基纳法索 布隆迪 佛得角 柬埔寨 喀麦隆 加拿大 中非共和国 乍得 智利 哥伦比亚 科摩罗 刚果（金） 刚果（布） 哥斯达黎加 科特迪瓦 克罗地亚 古巴 塞浦路斯 捷克 丹麦 吉布提 多米尼加
厄瓜多尔 埃及 萨尔瓦多 赤道几内亚 厄立特里亚 爱沙尼亚 斯威士兰 埃塞俄比亚 斐济 芬兰 法国 加蓬 冈比亚 格鲁吉亚 德国 加纳 希腊 格林纳达 危地马拉 几内亚 圭亚那 海地 洪都拉斯 匈牙利 冰岛 印度 印度尼西亚
伊朗 伊拉克 爱尔兰 以色列 意大利 牙买加 日本 约旦 哈萨克斯坦 肯尼亚 基里巴斯 科威特 吉尔吉斯斯坦 老挝 拉脱维亚 黎巴嫩 莱索托 利比里亚 利比亚 立陶宛 卢森堡 马达加斯加 马拉维 马来西亚 马尔代夫 马里 马耳他 毛里塔尼亚
毛里求斯 墨西哥 密克罗尼西亚 摩尔多瓦 摩纳哥 蒙古国 黑山 摩洛哥 莫桑比克 缅甸 纳米比亚 瑙鲁 尼泊尔 荷兰 新西兰 尼加拉瓜 尼日尔 尼日利亚 朝鲜 北马其顿 挪威 阿曼 巴基斯坦 帕劳 巴勒斯坦 巴拿马 巴布亚新几内亚
巴拉圭 秘鲁 菲律宾 波兰 葡萄牙 卡塔尔 罗马尼亚 俄罗斯 卢旺达 萨摩亚 沙特 塞内加尔 塞尔维亚 塞舌尔 塞拉利昂 新加坡 斯洛伐克 斯洛文尼亚 所罗门群岛 索马里 南非 韩国 南苏丹 西班牙 斯里兰卡 苏丹 苏里南 瑞典 瑞士 叙利亚
塔吉克斯坦 坦桑尼亚 泰国 东帝汶 多哥 汤加 特立尼达和多巴哥 突尼斯 土耳其 土库曼斯坦 图瓦卢 乌干达 乌克兰 阿联酋 英国 美国 乌拉圭 乌兹别克斯坦 瓦努阿图 梵蒂冈 委内瑞拉 越南 也门 赞比亚 津巴布韦 格陵兰 科索沃 香港 澳门 西藏 新疆
哲学 心理学 经济学 数学 物理学 化学 生物学 脑科学 基因 疫苗 抗生素 睡眠 营养 健身 减肥 抑郁症 自闭症 老龄化 单身 离婚 婚姻 育儿 教师 大学 留学 职场 副业 创业 破产 收购 上市 裁员 奢侈品 咖啡 茶 葡萄酒 时尚 建筑 设计 摄影 绘画
书法 雕塑 文学 诗歌 小说 出版 图书馆 戏剧 舞蹈 京剧 摇滚 古典音乐 动画 漫画 电竞 国际象棋 围棋 网球 羽毛球 乒乓球 田径 游泳 滑雪 登山 赛车 马拉松 极地 火山 沙漠 雨林 珊瑚礁 鲸鱼 大象 熊猫 昆虫 鸟类 真菌 恐龙 化石 陨石 黑洞
火星 月球 望远镜 卫星 潜艇 航母 无人机 导弹 核武器 间谍 黑客 隐私 版权 专利 反垄断 关税 贸易 粮食 水资源 石油 天然气 煤炭 稀土 锂 电池 太阳能 风电 核电 氢能 铁路 航空 航运 港口 桥梁 地铁 自动驾驶 机器人 量子计算 开源 操作系统
人权 难民 移民 种族 宗教 伊斯兰 天主教 佛教 性别 同性婚姻 堕胎 死刑 监狱 毒品 枪支 黑帮 贪腐 洗钱 诈骗 人口贩卖 童工 贫困 饥荒 灾害 洪水 山火 干旱 空气污染 塑料 垃圾 濒危动物 世界遗产 王室 诺贝尔奖 吉尼斯 都市传说 冷知识""".split()


ANGLES = "经济 政治 社会 文化 科技 犯罪 健康 环境 军事 体育 历史 旅游".split()


def sweep_words():
    """Thousands of names: every country from twelve angles, every subject, and every encyclopedia title and book the library holds."""
    try:
        lib = [i["title"] for i in load(Path(__file__).resolve().parent.parent / "data" / "library.json", {"items": []})["items"] if i["src"] == "wiki"]
    except Exception:
        lib = []
    places = WORLD[:WORLD.index("哲学")]
    rows = [WORLD, *[[p + " " + a for p in places] for a in ANGLES], lib]
    out = sorted({w for g in rows for w in g})
    random.Random(7).shuffle(out)     # the same mixed order every time, so each run touches a bit of everything
    return out


def sweep_slice(now, size=180):
    w = sweep_words()
    k = int(now.timestamp() // 600) * size % len(w)
    return (w + w)[k:k + size]


LABOUR_ZH = ("罢工", "大罢工", "工会 谈判", "工人 抗议", "讨薪", "裁员 抗议", "劳资 纠纷", "工人运动", "国际工会", "国际劳工组织", "示威 游行", "学生 抗议",
             "农民 抗议", "女权 游行", "环保 抗议", "反战 示威", "联署 诉求", "移工 权益", "外送员 抗议", "医生 罢工", "教师 罢工", "铁路 罢工", "机场 罢工", "港口 罢工")
LABOUR_EN = [c + " strike workers" for c in ("India", "Bangladesh", "Pakistan", "Sri Lanka", "South Korea", "Japan", "Indonesia", "Philippines", "Australia", "UK",
             "France", "Germany", "Italy", "Spain", "Portugal", "Greece", "Belgium", "Turkey", "Nigeria", "South Africa", "Kenya", "Argentina", "Brazil", "Chile",
             "Mexico", "Canada", "US")] + [
             "general strike", "trade union", "union wins contract", "ILO workers rights", "ITUC", "IndustriALL union", "ITF transport workers union", "gig workers protest",
             "garment workers", "farmers protest", "student protest", "protest march demands", "anti-government protest", "women march", "climate protest"]
PARLIAMENT = [("zh", w) for w in ("立法院 审议", "议会 表决", "国会 通过 法案", "日本 国会", "韩国 国会", "英国 议会", "法国 国民议会", "德国 联邦议院", "欧洲议会", "美国 参议院",
              "美国 众议院", "印度 议会", "全国人大 常委会", "香港 立法会", "联合国 大会", "安理会", "不信任 投票", "修宪")] + [
              ("en", w) for w in ("parliament vote", "Senate bill passes", "House of Commons debate", "Lok Sabha", "no-confidence vote", "UN General Assembly", "Security Council meeting")]
LEADERS = [("zh", w) for w in ("川普", "特朗普", "习近平", "普京", "泽连斯基", "内塔尼亚胡", "莫迪", "赖清德", "金正恩", "马克龙", "日本首相", "韩国总统", "英国首相", "德国总理",
           "李强 总理", "王毅", "万斯", "教宗", "埃尔多安", "卢拉", "马斯克")] + [("en", w) for w in ("Trump", "Xi Jinping", "Putin", "Zelensky", "Netanyahu", "Modi", "Erdogan", "Lula")]
# the headline itself has to be about the subject; search engines return a lot of near misses
MUST_LABOUR = re.compile(r"罢工|罷工|工会|工會|工人|劳工|勞工|工运|工運|劳资|勞資|讨薪|討薪|欠薪|移工|抗议|抗議|示威|游行|遊行|陈情|陳情|诉求|訴求|联署|連署|维权|集会|公投|静坐|"
                         r"\bstrikers\b|(?:general|workers'?|teachers'?|nurses'?|doctors'?|rail|transport|pilots'?|union|labou?r|port|hunger|bus|truckers'?|indefinite|nationwide|day|hour|pay|wage) strike|on strike|strike (?:over|ends|called|notice|ballot|action|enters|by \w+ workers)|\bworkers?\b|\bunions?\b|\blabou?r\b|walkout|protest|\brall(?:y|ies)\b|\bmarch(?:ed|es|ers)?\b|demonstrat|picket|\bILO\b|sit-in|shutdown", re.I)
MUST_PARL = re.compile(r"议会|議會|国会|國會|参议|參議|众议|眾議|立法|立委|议员|議員|法案|安理会|安理會|联大|联合国大会|人大|议院|修宪|不信任|"
                       r"parliament|senat|congress|\bhouse\b|lok sabha|rajya|knesset|\bMPs?\b|\bbill\b|no-confidence|assembly|security council|lawmaker", re.I)
MUST_LEAD = re.compile("川普|特朗普|习近平|習近平|普京|普丁|普亭|泽连斯基|澤倫斯基|内塔尼亚胡|納坦雅胡|莫迪|赖清德|賴清德|金正恩|马克龙|馬克宏|首相|总统|總統|总理|總理|李强|王毅|万斯|范斯|"
                       r"教宗|教皇|埃尔多安|卢拉|马斯克|馬斯克|Trump|\bXi\b|Putin|Zelensk|Netanyahu|Modi|Erdogan|Lula|president|prime minister", re.I)
STRIKE_IN = "印度 孟加拉国 韩国 日本 英国 法国 德国 意大利 希腊 比利时 葡萄牙 阿根廷 巴西 智利 南非 尼日利亚 肯尼亚 美国 加拿大 澳大利亚 印尼 菲律宾 香港 中国 土耳其 伊朗 以色列".split()
LABOUR_TW = "罷工 工會 勞資爭議 勞工團體 抗議 遊行 陳情 連署 移工團體 勞動部 工鬥 產業工會 國際工運 示威".split()

# whole-web search: any publisher Bing News knows, one query per place or subject
PLACES = "印度 日本 韩国 朝鲜 台湾 香港 新加坡 马来西亚 印尼 泰国 越南 菲律宾 缅甸 巴基斯坦 伊朗 以色列 沙特 土耳其 埃及 尼日利亚 南非 肯尼亚 苏丹 俄罗斯 乌克兰 德国 法国 英国 意大利 西班牙 波兰 美国 加拿大 墨西哥 巴西 阿根廷 古巴 委内瑞拉 澳大利亚 欧盟".split()
SUBJECTS = ("罢工 选举 战争 停火 地震 台风 疫情 空难 法院判决 诈骗 房价 就业 教育 高考 医疗 癌症 心理健康 食品安全 养老 生育 "
            "人工智能 芯片 机器人 新能源车 量子 核聚变 航天 天文 气候 动物 海洋 考古 文物 博物馆 电影 音乐 游戏 足球 篮球 "
            "奥运 旅游 美食 明星 综艺 网红 社区 交通 天气 黄金 比特币 原油 美股 A股 港股 汇率 央行").split()
EN = ("India strike", "India economy", "Africa news", "Latin America news", "Southeast Asia news", "Central Asia", "Pacific islands",
      "archaeology discovery", "ancient humans", "dinosaur fossil", "astronomy discovery", "medicine breakthrough", "space launch",
      "labor strike", "protest", "refugees", "wildlife", "ocean", "religion", "celebrity")
FUTURE_ZH = ("2027年 预测", "2030年 预测", "经济 展望 2027", "美股 展望", "A股 展望", "利率 预期", "人口 预测", "气候 预测", "房价 预测",
             "人工智能 未来", "油价 预测", "金价 预测", "选举 民调", "世界经济 展望")
FUTURE_EN = ("2027 forecast", "stock market outlook 2027", "recession forecast", "climate projection", "population projection", "AI prediction 2030")


def rss(bing_url, now=None):
    """bing_url(words, lang) builds a whole-web Bing News feed URL."""
    out = [dict(id=i, name=n, lang=l, topic=t, feeds=u.split(), hours=h, kind=k, cap=CAPS.get(i, 25)) for i, n, l, t, u, h, k in F]
    out += money.rss(bing_url) + local.rss() + social.rss(bing_url)
    out += [
        dict(id="twweb", name="台湾全网", lang="zh", topic="台湾", kind="新闻", hours=96, cap=350, feeds=[bing_url(w, "tw") for w in TW]),
        # one source per county, so a small county is never crowded out by Taipei
        *[dict(id=f"tw{n:02d}", name=c, lang="zh", topic="台湾地方", kind="新闻", hours=168, cap=20, must=re.compile(c[:2].replace("台", "[台臺]") + ("|馬祖" if c == "連江縣" else "")),
               feeds=[bing_url(w, "tw") for w in (c, c + " 地方", c + " 議會", c + " 警 事故", c + " 活動")]) for n, c in enumerate(COUNTIES)],
        dict(id="labour", name="工运与抗争", lang="zh", topic="罢工·游行·诉求", kind="新闻", hours=168, cap=160, must=MUST_LABOUR, feeds=[bing_url(w, "zh") for w in list(LABOUR_ZH) + [c + " 罢工 抗议" for c in STRIKE_IN]] + [bing_url(w, "tw") for w in LABOUR_TW]),
        dict(id="labouren", name="世界工运", lang="en", topic="罢工·游行·诉求", kind="新闻", hours=168, cap=200, must=MUST_LABOUR, feeds=[bing_url(w, "en") for w in LABOUR_EN]),
        dict(id="parl", name="各国议会", lang="zh", topic="议会", kind="新闻", hours=168, cap=130, must=MUST_PARL, feeds=[bing_url(w, "zh") for l, w in PARLIAMENT if l == "zh"]),
        dict(id="parlen", name="世界议会", lang="en", topic="议会", kind="新闻", hours=168, cap=50, must=MUST_PARL, feeds=[bing_url(w, "en") for l, w in PARLIAMENT if l == "en"]),
        dict(id="leaders", name="领导人动态", lang="zh", topic="谁在做什么", kind="新闻", hours=96, cap=180, must=MUST_LEAD, feeds=[bing_url(w, "zh") for l, w in LEADERS if l == "zh"]),
        dict(id="leadersen", name="世界领导人", lang="en", topic="谁在做什么", kind="新闻", hours=96, cap=70, must=MUST_LEAD, feeds=[bing_url(w, "en") for l, w in LEADERS if l == "en"]),
        dict(id="sweep", name="环球轮搜", lang="zh", topic="全网", kind="新闻", hours=168, cap=1500,
             feeds=[bing_url(w, "zh") for w in sweep_slice(now or datetime.now(timezone.utc))]),
        dict(id="webzh", name="全网中文", lang="zh", topic="全网", kind="新闻", hours=96, cap=700,
             feeds=[bing_url(w, "zh") for w in PLACES + SUBJECTS]),
        dict(id="weben", name="全网英文", lang="en", topic="全网", kind="新闻", hours=120, cap=120,
             feeds=[bing_url(w, "en") for w in EN]),
        dict(id="futzh", name="未来展望", lang="zh", topic="预测", kind="预测", hours=720, cap=120,
             feeds=[bing_url(w, "zh") for w in FUTURE_ZH]),
        dict(id="futen", name="Outlook", lang="en", topic="预测", kind="预测", hours=720, cap=50,
             feeds=[bing_url(w, "en") for w in FUTURE_EN]),
    ]
    return out


API_SOURCES = [
    dict(id="poly", name="预测市场", lang="en", topic="未来概率"), dict(id="launch", name="发射日程", lang="en", topic="航天日程"),
    dict(id="quake", name="USGS 地震", lang="en", topic="地球"), dict(id="hot", name="热榜", lang="zh", topic="大家在聊"),
    dict(id="masto", name="Mastodon 热文", lang="en", topic="社交热传"), dict(id="bsky", name="Bluesky 热议", lang="en", topic="社交热议"),
    dict(id="github", name="GitHub", lang="en", topic="开源项目"), dict(id="gov", name="中国政府网", lang="zh", topic="政策原文"),
    dict(id="pod", name="音频节目", lang="en", topic="播客与讲座"), dict(id="rules", name="美国联邦公报", lang="en", topic="法规原文"),
    dict(id="voices", name="各国怎么说", lang="zh", topic="同一件事"),
    dict(id="sep", name="斯坦福哲学百科", lang="zh", topic="哲学"), dict(id="iep", name="网络哲学百科", lang="zh", topic="哲学"), dict(id="openstax", name="大学课本", lang="zh", topic="课本"),
    dict(id="qa", name="网友问答", lang="zh", topic="问答"), dict(id="wikien", name="英文维基百科", lang="zh", topic="百科"),
    dict(id="myth", name="大家都以为", lang="en", topic="常见误解"),
    dict(id="mkt", name="行情", lang="zh", topic="价格"), dict(id="twco", name="台湾上市公司公告", lang="zh", topic="第一手公告"),
    dict(id="otd", name="历史上的今天", lang="zh", topic="历史"),
] + social.SOURCES
HOT = [("weibo", "微博"), ("zhihu", "知乎"), ("douyin", "抖音"), ("bilibili-hot-search", "B站"), ("toutiao", "今日头条"),
       ("tieba", "百度贴吧"), ("thepaper", "澎湃新闻"), ("hupu", "虎扑"), ("baidu", "百度"), ("ifeng", "凤凰网"),
       ("wallstreetcn-hot", "华尔街见闻"), ("xueqiu-hotstock", "雪球"), ("cankaoxiaoxi", "参考消息"), ("zaobao", "联合早报"),
       ("kuaishou", "快手"), ("douban", "豆瓣"), ("bilibili-hot-video", "B站热门视频"), ("bilibili-ranking", "B站排行榜"), ("tencent-hot", "腾讯新闻"), ("36kr-renqi", "36氪"), ("v2ex", "V2EX"), ("juejin", "掘金"),
       ("coolapk", "酷安"), ("freebuf", "FreeBuf 安全"), ("kaopu", "靠谱新闻"), ("jin10", "金十数据"), ("cls-hot", "财联社热门"), ("gelonghui", "格隆汇"), ("fastbull-news", "法布财经"), ("producthunt", "Product Hunt"), ("iqiyi-hot-ranklist", "爱奇艺")]


def pic(u):
    import enrich
    return enrich.pic(u if isinstance(u, str) else (u or {}).get("image_url") or (u or {}).get("source"))


def rules(t):
    """The first sentences of a market's own description: what exactly is being predicted, and who decides."""
    return [x.strip() for x in re.split(r"\n+|(?<=[.])\s+(?=[A-Z])", t or "") if len(x.strip()) > 30][:6]


def polymarket(get, now):
    out, sport = [], 0
    for order in ("volume24hr&offset=0", "volume24hr&offset=40", "volume&offset=0", "volume&offset=40"):   # the API refuses pages over ~40
        for e in json.loads(get("https://gamma-api.polymarket.com/events?closed=false&ascending=false&limit=40&order=" + order, 40)):
            end = (e.get("endDate") or "")[:10]
            if not end or end < now.strftime("%Y-%m-%d") or any(o["link"].endswith("/" + e["slug"]) for o in out):
                continue
            if re.search(r"\bvs\.? |\bv\. ", e["title"]):
                continue  # single matches are betting slips, not news about the future
            is_sport = any(t.get("label") in ("Sports", "Esports", "Games") for t in e.get("tags") or [])
            odds = []
            for m in e.get("markets") or []:
                if m.get("closed") or not m.get("active") or not m.get("outcomePrices"):
                    continue
                names, prices = json.loads(m["outcomes"]), [float(x) for x in json.loads(m["outcomePrices"])]
                if len(e["markets"]) == 1 and names[0] != "Yes":
                    odds += list(zip(names, prices))
                else:
                    name = m.get("groupItemTitle") or "Yes"
                    odds.append((name.replace("↑ ", "Rises to ").replace("↓ ", "Falls to "), prices[0]))
            odds.sort(key=lambda x: -x[1])
            if not odds or not any(0.02 < p < 0.98 for _, p in odds):
                continue  # effectively settled: nothing left to forecast
            if is_sport:
                sport += 1
                if sport > 12:
                    continue
            out.append(dict(src="poly", kind="预测", title=re.sub(r"\s*(?:\.\.\.|…)\s*\??$", " when?", re.sub(r"_{2,}", "what level", e["title"].strip())), link="https://polymarket.com/event/" + e["slug"],
                            points=[n for n, _ in odds[:8]], odds=[round(p * 100, 1) for _, p in odds[:8]],
                            body=rules(e.get("description")), img=pic(e.get("image")), when="截止 " + end,
                            note="概率来自交易者下注，是市场看法，不是事实，也不是投资建议。", t=None,
                            imp=5.0 if is_sport else 6.5, sub="sport" if is_sport else ""))
    return out


def launches(get, now):
    rows = json.loads(get("https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=30", 30))["results"]
    out = []
    for r in rows:
        if r["net"] < now.strftime("%Y-%m-%dT%H:%M"):
            continue
        day = r["net"][:10]
        st = (r.get("status") or {}).get("name") or ""
        pts = [x for x in (r.get("mission") and r["mission"].get("description"),
                           f"Status: {st}" if st else "", "Launch site: " + r["pad"]["location"]["name"] if (r.get("pad") or {}).get("location") else "") if x]
        out.append(dict(src="launch", kind="日程", title="Rocket launch: " + r["name"].replace(" | ", ", "), points=[re.sub(r"\s+", " ", p)[:900] for p in pts], img=pic(r.get("image")),
                        link="https://www.spacelaunchnow.me/launch/" + r["slug"], when="预定 " + day, t=None, imp=5.0,
                        note="发射时间常会改动。"))
    return out


def quakes(get, now):
    out = []
    for f in json.loads(get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"))["features"]:
        p = f["properties"]
        if not p.get("mag") or (p["mag"] < 5.3):
            continue
        out.append(dict(src="quake", kind="新闻", title=f"Magnitude {p['mag']:.1f} earthquake: {p['place']}", link=p["url"],
                        points=[f"Depth: {f['geometry']['coordinates'][2]:.0f} km", "Tsunami alert flag: " + ("yes" if p.get("tsunami") else "no")],
                        t=p["time"] // 1000, imp=round(min(9.5, 1.3 * p["mag"] - 2), 1)))
    return out


def said(r):
    """The headline, and the platform's own sentence about it when there is one."""
    a, b = r["title"].strip(), ((r.get("extra") or {}).get("hover") or "")
    b = re.sub(r"\s+", " ", b if isinstance(b, str) else "").strip()
    return a if len(b) < 12 or b[:12] == a[:12] else f"{a}：{b[:110]}{'……' if len(b) > 110 else ''}"


import desk


def trends(get, now):
    """Hot lists are headline-only, so each platform becomes digest cards of 8 topics instead of 30 empty cards."""
    def one(k):
        sid, name = k
        try:
            rows = json.loads(get(f"https://newsnow.busiyi.world/api/s?id={sid}&latest"))["items"]
        except Exception as e:
            print(f"  skip hot list {sid}: {e}", file=sys.stderr)
            return []
        desk.HOTLISTS[name] = [[r["title"].strip(), r["url"]] for r in rows if r.get("title") and r.get("url")]
        cards = []
        for n in range(0, min(len(rows), 30), 15):
            part = rows[n:n + 15]
            if len(part) < 4:
                break
            cards.append(dict(src="hot", kind="热议", title=f"{name}正在聊：{part[0]['title'].strip()}", link=part[0]["url"], pub=name,
                              points=[said(r) for r in part], links=[r["url"] for r in part], t=int(now.timestamp()),
                              imp=5.5 if n == 0 else 4.0, note="热榜只代表很多人在搜，内容未经证实。"))
        return cards
    with ThreadPoolExecutor(4) as ex:
        return [c for r in ex.map(one, HOT) for c in r]


def mastodon(get, now):
    out = []
    for r in json.loads(get("https://mastodon.social/api/v1/trends/links?limit=20")):
        if r.get("description") and r.get("language") in ("en", None):
            out.append(dict(src="masto", kind="热议", title=r["title"], points=[r["description"][:600]], img=pic(r.get("image")), link=r["url"], pub=r.get("provider_name"),
                            t=int(now.timestamp()), imp=5.0, note="社交平台上热传的文章，来自 " + (r.get("provider_name") or "未知媒体") + "。"))
    return out


def bluesky(get, now):
    rows = json.loads(get("https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrendingTopics?limit=20"))["topics"]
    return [dict(src="bsky", kind="热议", title=r["topic"], points=[r["description"]], link="https://bsky.app" + r["link"], t=int(now.timestamp()),
                 imp=4.8, note="社交平台热议话题，内容未经证实。") for r in rows if r.get("description")]


def github(get, now):
    """New repositories gaining stars fastest this week and this month."""
    out = {}
    for days, floor in ((7, 50), (30, 500)):
        q = f"created:>{now - timedelta(days=days):%Y-%m-%d} stars:>{floor}"
        u = "https://api.github.com/search/repositories?sort=stars&order=desc&per_page=25&q=" + urllib.parse.quote(q)
        for r in json.loads(get(u))["items"]:
            if r.get("description"):
                out.setdefault(r["full_name"], dict(
                    src="github", kind="项目", title=r["full_name"].split("/")[1] + ": " + r["description"][:140],
                    points=[x for x in (r["description"][:280], "Topics: " + ", ".join(r["topics"][:6]) if r.get("topics") else "") if x],
                    link=r["html_url"], pub="GitHub · " + r["owner"]["login"], t=None, when="新建于 " + r["created_at"][:10], imp=5.0,
                    note=f"{r['stargazers_count']:,} 星 · {r.get('language') or '未标语言'}。简介由作者自己写，运行前请先看清代码。"))
    return list(out.values())


def gov_cn(get, now):
    rows = json.loads(get("https://www.gov.cn/zhengce/zuixin/ZUIXINZHENGCE.json"))[:14]

    def one(r):
        import fetch
        page = get(r["URL"], 15).decode("utf-8", "ignore")
        m = re.search(r"<meta name=.description. content=['\"]([^'\"]{20,})", page)
        it = dict(link=r["URL"], summary="")
        if not m:
            fetch.stats_lead(it)
        lead = [x + "。" for x in (m.group(1) if m else it["summary"]).split("。") if len(x) > 10][:3]
        t = re.search(r"firstpublishedtime. content=.(\d{4}-\d\d-\d\d)-(\d\d:\d\d)", page)
        ts = datetime.fromisoformat(f"{t.group(1)}T{t.group(2)}:00+08:00") if t else datetime.fromisoformat(r["DOCRELPUBTIME"] + "T00:00:00+08:00")
        return lead and dict(src="gov", kind="新闻", title=r["TITLE"].strip(), points=lead, link=r["URL"], t=int(ts.timestamp()), imp=7.0)

    def safe(r):
        try:
            return one(r)
        except Exception:
            return None
    with ThreadPoolExecutor(6) as ex:
        return [c for c in ex.map(safe, rows) if c]


# How close a card is to the event itself. First-hand means "the source itself is speaking", not "certainly true".
FIRST = {"europarl", "stats", "fed", "nasa", "un", "wh", "sec", "boe", "nobel", "arxivai", "arxivsp", "gov", "quake", "github", "ailabs", "ghblog", "arxivmix", "truth"}
OFFICIAL = {"europarl", "wh", "fed", "un", "sec", "boe", "gov", "nasa"}
DEBUNK = re.compile(r"辟谣|被冒充|谣言|不实信息|假消息|假新闻|事实核查|fact.?check|debunk", re.I)
UNPROVEN = {"hot", "bsky", "masto"} | social.UNPROVEN
AGENCY = {"路透": "reuters", "Reuters": "reuters", "美联社": "ap", "Associated Press": "ap", "(AP)": "ap", "法新社": "afp", "AFP": "afp",
          "新华社": "xinhua", "彭博": "bloomberg", "Bloomberg": "bloomberg", "中央社": "cna", "财联社": "cls", "BBC": "bbc", "新华网": "xinhua"}
RETOLD = re.compile(r"据[^，。]{2,16}(?:报道|消息|援引)|援引|转自|综合.{0,8}报道|according to (?:a report|reports|local media)|reported by|media reports", re.I)
RUMOUR = re.compile(r"网传|網傳|据传|據傳|传闻|傳聞|未经证实|rumou?r|unconfirmed", re.I)
ANON = re.compile(r"知情人士|消息人士|不具名|sources (?:say|said|familiar)|(?:people|person) familiar|sources$", re.I)


def cites(i):
    txt = " ".join([i["title"], *i["points"]])
    return {v for k, v in AGENCY.items() if k in txt}


def provenance(i):
    """一手 the source itself · 报道 a newsroom's own story · 匿名 a newsroom quoting unnamed people
    转述 retold from elsewhere · 未证实 rumours and hot lists"""
    txt = " ".join([i["title"], *i["points"]])
    if i.get("prov"):
        return i["prov"]
    if i.get("kind") == "行情":
        return ""
    if i.get("kind") == "核查":
        return "报道"
    if i["src"] in UNPROVEN or RUMOUR.search(txt):
        return "未证实"
    if ANON.search(txt):
        return "匿名"
    if i["src"] in FIRST:
        return "一手"
    if i["src"] in ("horizon", "otd", "sciencedaily", "phys") or RETOLD.search(txt):
        return "转述"
    return "" if i["src"] in ("poly", "launch", "tube", "tubezh", "skyp") or i.get("kind") in ("观点", "预测") else "报道"


def on_this_day(get, now):
    local = now + timedelta(hours=8)
    d = json.loads(get(f"https://zh.wikipedia.org/api/rest_v1/feed/onthisday/events/{local:%m/%d}"))
    out = []
    for e in d.get("events") or []:
        pg = next((p for p in e.get("pages") or [] if p.get("extract")), None)
        if not pg:
            continue
        out.append(dict(src="otd", kind="历史", title=e["text"].strip(), points=[x + "。" for x in pg["extract"].split("。") if len(x) > 6][:9], img=pic(pg.get("originalimage") or pg.get("thumbnail")),
                        link=pg["content_urls"]["mobile"]["page"], when=(f"公元前 {-e['year']} 年" if e["year"] < 0 else f"{e['year']} 年") + "的今天",
                        t=None, imp=6.0))
    return out


def apis(get, now):
    def run(f):
        try:
            r = f(get, now)
            print(f"[{f.__name__}] {len(r)} items", file=sys.stderr)
            return r
        except Exception as e:  # one API being down must not stop the rest
            print(f"  skip {f.__name__}: {type(e).__name__} {str(e)[:90]}", file=sys.stderr)
            return []
    with ThreadPoolExecutor(20) as ex:
        return [i for r in ex.map(run, (money.market, money.twse, money.trending, polymarket, launches, quakes, trends, mastodon, bluesky, github, gov_cn, on_this_day, deeper.podcasts, deeper.rules, *social.ALL)) for i in r]
