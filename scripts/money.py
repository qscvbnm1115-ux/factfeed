"""Everything about money: search words, live prices, Taiwan exchange tables and company filings, and things worth knowing."""
import json
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ZH = """股市 收盘|A股 涨停|A股 资金 主力|北向资金|港股 恒指|美股 纳斯达克|英伟达 股价|特斯拉 股价|苹果 股价|日股 日经|韩股 KOSPI|印度股市|欧洲股市|财报 净利润|业绩预告|分红 派息|股票回购|大股东 减持|停牌 复牌|退市|IPO 上市|新股 申购|
券商 研报 评级|机构 目标价|基金 净值|公募基金|私募 基金|ETF 资金流入|指数基金 定投|养老金 投资|主权财富基金|巴菲特 伯克希尔|桥水 达利欧|高盛 观点|摩根大通 预测|木头姐 方舟|对冲基金 持仓|做空 报告|内幕交易 处罚|操纵股价|证监会 处罚|庞氏骗局|
投资诈骗|炒股 亏损|散户 股民|短线 游资|妖股|杠杆 爆仓|融资融券|期权 交易|股指期货|期货 主力合约|大宗商品|黄金价格|白银价格|铜价|铁矿石|原油 OPEC|天然气 价格|煤炭 价格|粮食 价格|咖啡豆 可可 价格|碳酸锂 价格|稀土 价格|碳交易|
人民币 汇率|美元指数|日元 汇率|外汇储备|外汇 干预|美联储 利率|降息 加息|央行 降准|LPR|国债 收益率|美债|地方债|公司债 违约|信用评级|通胀 CPI|PPI|GDP 增长|非农 就业|PMI|经济 衰退|财政 赤字|关税 贸易战|
比特币|以太坊|加密货币 监管|稳定币|加密货币 交易所 被盗|NFT|山寨币 暴涨|房价|二手房 成交|房贷利率|房企 债务|写字楼 空置|REITs|租金 上涨|银行 存款利率|银行 倒闭|保险 理赔|信用卡 债务|个人贷款|消费 降级|理财产品 亏损|私人银行 富豪|富豪榜|
风险投资 融资|独角兽 估值|创业公司 破产|并购 收购|反垄断 罚款|裁员|奢侈品 销售|茅台 价格|彩票 中奖|赌场 收入|艺术品 拍卖|球鞋 收藏 炒作|宝可梦卡 价格|手表 二级市场|税收 改革|避税|社保 养老金|最低工资|平均工资|物价 上涨|电商 销售额|航运 运价|芯片 价格 内存""".replace("\n", "").split("|")
TW = """台股 收盤|台股 盤前|三大法人 買賣超|外資 賣超|投信 買超|台積電 股價|聯發科 鴻海 股價|AI 概念股|航運股|金融股 配息|高股息 ETF|0050 0056|ETF 配息|除權息|法說會|營收 月增|違約交割|當沖|融資餘額|存股|可轉債|台指期|新台幣 匯率|央行 理監事|房市 房價|預售屋|
房貸 新青安|信用管制|勞退基金|勞保 年金|金管會 裁罰|投資詐騙|虛擬貨幣 台灣|台灣 GDP 主計總處|台灣 出口|基本工資|股東會 經營權|興櫃 上櫃|美股 台積電 ADR|黃金存摺|發票 中獎|通膨 物價""".replace("\n", "").split("|")
EN = """stock market today|Wall Street close|S&P 500 record|Nasdaq tech stocks|earnings beat|earnings miss|guidance cut shares fall|shares surge|shares plunge|short seller report|meme stock|options trading retail|hedge fund bets|Berkshire Hathaway|insider trading charged|SEC charges fraud|Ponzi scheme|activist investor|
IPO pricing|merger deal billion|private equity buyout|venture capital funding|startup valuation|layoffs|bankruptcy files|bond market yields|Treasury auction|Federal Reserve rates|ECB rates|Bank of Japan|emerging markets currency|sovereign debt default|inflation data|jobs report|housing market prices|commercial real estate|
gold price|silver price|oil price|copper price|natural gas price|coffee cocoa prices|bitcoin price|ethereum|crypto hack|stablecoin|crypto regulation|prediction markets betting|dividend stocks|index funds investors|pension fund|personal finance savings|credit card debt|billionaires wealth|luxury sales|art auction record|sports betting""".replace("\n", "").split("|")

MUST = re.compile(r"股|基金|债|債|央行|利率|利息|降息|加息|升息|通胀|通膨|汇|匯|美元|人民币|日元|台幣|黄金|黃金|金价|金價|银价|白银|铜|油价|油價|原油|天然气|煤|锂|稀土|币|幣|以太坊|投资|投資|投机|理财|理財|财报|財報|业绩|營收|营收|净利|獲利|盈利|亏损|"
                  r"银行|銀行|IPO|上市|期货|期貨|期权|房价|房價|房市|房贷|房貸|楼市|租金|关税|關稅|GDP|CPI|PPI|PMI|经济|經濟|金融|市场|市場|市值|估值|融资|融資|并购|收购|收購|破产|裁员|裁員|罚款|诈骗|詐騙|骗局|富豪|亿|億|萬元|万元|涨|漲|跌|价格|價格|工资|薪|税|稅|保险|保險|年金|养老金|ETF|"
                  r"配息|除權|除息|彩票|中奖|中獎|拍卖|赤字|贸易|貿易|消费|物价|物價|运价|"
                  r"stock|share|market|fund|invest|bond|yield|rate|inflation|dollar|yen|euro|currenc|gold|silver|oil|copper|gas|coffee|cocoa|bitcoin|crypto|ether|coin|earning|profit|revenue|loss|IPO|merger|acqui|deal|buyout|bankrupt|debt|bank|billion|million|price|tariff|econom|trade|trading|"
                  r"wealth|dividend|pension|layoff|job|housing|mortgage|valuation|fraud|ponzi|\bSEC\b|fed\b|sales|auction|betting|nasdaq|s&p|dow", re.I)


def rss(bing_url):
    base = dict(topic="钱", kind="新闻", must=MUST)
    return [dict(id="money", name="财经全网", lang="zh", hours=96, cap=700, feeds=[bing_url(w, "zh") for w in ZH], **base),
            dict(id="moneytw", name="台湾财经", lang="zh", hours=96, cap=260, feeds=[bing_url(w, "tw") for w in TW], **base),
            dict(id="moneyen", name="世界财经", lang="en", hours=96, cap=260, feeds=[bing_url(w, "en") for w in EN], **base)]


# id, name, unit; from the St. Louis Fed's public database, which republishes exchange, Treasury and World Bank figures
STOCKS = "SP500 标普500|DJIA 道琼斯|NASDAQCOM 纳斯达克|NASDAQ100 纳斯达克100|NIKKEI225 日经225|VIXCLS 恐慌指数VIX"
ENERGY = "DCOILWTICO 纽约原油 美元/桶|DCOILBRENTEU 布伦特原油 美元/桶|DHHNGSP 天然气 美元/百万英热|GASREGW 美国汽油 美元/加仑"
RATES = "DFF 美联储利率|SOFR 隔夜融资|DGS3MO 美债3个月|DGS2 美债2年|DGS10 美债10年|DGS30 美债30年|MORTGAGE30US 美国30年房贷|ECBDFR 欧洲央行利率|T10YIE 市场预期通胀10年|BAMLH0A0HYM2 垃圾债利差"
GOODS = ("PCOPPUSDM 铜|PALUMUSDM 铝|PNICKUSDM 镍|PIORECRUSDM 铁矿石|PCOALAUUSDM 煤炭|PRUBBUSDM 橡胶|PWHEAMTUSDM 小麦|PMAIZMTUSDM 玉米|PSOYBUSDM 大豆|PRICENPQUSDM 大米|"
         "PCOFFOTMUSDM 咖啡|PCOCOUSDM 可可|PSUGAISAUSDM 糖|PCOTTINDUSDM 棉花|PBEEFUSDM 牛肉|PSALMUSDM 三文鱼")
ECON = "UNRATE CPIAUCSL PAYEMS ICSA M2SL WALCL CSUSHPINSA GFDEBTN"
FX = "CNY 人民币|JPY 日元|KRW 韩元|HKD 港币|SGD 新加坡元|THB 泰铢|MYR 马来西亚令吉|IDR 印尼盾|PHP 菲律宾比索|INR 印度卢比|EUR 欧元|GBP 英镑|CHF 瑞士法郎|AUD 澳元|NZD 新西兰元|CAD 加元|BRL 巴西雷亚尔|MXN 墨西哥比索|ZAR 南非兰特|TRY 土耳其里拉"
STABLE = {"usdt", "usdc", "dai", "usds", "usde", "fdusd", "pyusd", "usd1", "susds", "susde", "steth", "wsteth", "wbtc", "weth", "wbeth", "weeth", "cbbtc", "buidl", "usdt0", "bsc-usd"}
NOTE = "行情有延迟，只供参考，不是投资建议。红色是涨，绿色是跌。"


def num(v):
    return f"{v:,.0f}" if abs(v) >= 10000 else f"{v:,.2f}" if abs(v) >= 1 else f"{v:.4g}"


def board(title, rows, link, now, imp, note=NOTE, lead=None):
    """rows: [name, price text, percent change, [closes]]"""
    real = [r for r in rows if "VIX" not in r[0]]     # the fear index is not a market
    up, down = [r for r in real if r[2] > 0], [r for r in real if r[2] < 0]
    top, low, bare = max(real, key=lambda r: r[2]), min(real, key=lambda r: r[2]), lambda r: r[0].split("（")[0]
    pts = lead or [f"{len(up)} 个上涨，{len(down)} 个下跌。表现最好的是{bare(top)}（{top[2]:+.2f}%），最弱的是{bare(low)}（{low[2]:+.2f}%）。"]
    # a new link every two hours, so a board already read comes back with fresh prices
    who = {"fred": "圣路易斯联储", "www.ecb": "欧洲央行", "www.twse": "台湾证券交易所", "www.coingecko": "CoinGecko"}
    return dict(src="mkt", kind="行情", pub=next((v for k, v in who.items() if "//" + k in link), "行情"), title=title, link=f"{link}#{now:%Y%m%d}{now.hour // 2}", points=pts, board=rows, t=int(now.timestamp()), imp=imp, note=note)


def fred(get, ids, days, now):
    def one(s):
        try:
            raw = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd={now - timedelta(days=days):%Y-%m-%d}", 25).decode()
            return s, [(d, float(v)) for d, v in (l.split(",") for l in raw.strip().split("\n")[1:]) if v.strip() not in ("", ".")]
        except Exception as e:
            print(f"  skip fred {s}: {e}", file=sys.stderr)
            return s, []
    with ThreadPoolExecutor(3) as ex:
        return dict(ex.map(one, ids))


def prices(get, now):
    """Indexes, oil, rates, raw materials and the US economy, each with its own date."""
    split = lambda l: [x.split(" ", 2) for x in l.split("|")]
    ids = [x[0] for l in (STOCKS, ENERGY, RATES) for x in split(l)] + ["DEXTAUS"]
    day = fred(get, ids, 45, now)
    month = fred(get, [x[0] for x in split(GOODS)] + ECON.split(), 760, now)
    short = lambda d: d[5:].lstrip("0").replace("-0", "-").replace("-", "/")
    keep = lambda v: [float(f"{x[1]:.5g}") for x in v[-23:]]
    src = "https://fred.stlouisfed.org/series/"
    out = []

    def table(title, spec, imp, rate=False, monthly=False):
        rows = []
        for x in split(spec):
            v = (month if monthly else day).get(x[0]) or []
            if len(v) < 2:
                continue
            (_, p0), (d, p) = v[-2:]
            row = [f"{x[1]}（{short(d) if not monthly else str(int(d[5:7])) + '月'}）", num(p) + ("%" if rate else ""), round(p - p0 if rate else (p / p0 - 1) * 100, 2), keep(v)]
            if rate:
                row.append(f"{p - p0:+.2f}" if abs(p - p0) >= 0.005 else "不变")
            rows.append(row)
        if len(rows) >= 2:
            head = "，".join(f"{r[0].split('（')[0]} {r[1]}" for r in rows[:3])
            lead = ["括号里是报价日期。" + ("右边是比前一次变动多少个百分点。" if rate else "右边是比前一个月涨跌多少。" if monthly else "")]
            c = board(f"{title}：{head}", rows, src + split(spec)[0][0], now, imp, lead=lead if rate or monthly else None)
            c["points"][0] += "" if rate or monthly else "括号里是报价日期。"
            out.append({**c, "name": title, "prov": "一手", "span": "最近两年" if monthly else "最近一个月"})
    table("美国和日本股市", STOCKS, 7.8)
    table("石油和天然气", ENERGY, 7.4)
    table("利率和美债", RATES, 7.4, rate=True)
    table("大宗商品月均价", GOODS, 6.2, monthly=True)

    e = {k: month.get(k) or [] for k in ECON.split()}
    rows, pts = [], []
    yoy = lambda v: (v[-1][1] / v[-13][1] - 1) * 100
    if len(e["CPIAUCSL"]) > 13:
        pts.append(f"美国物价比一年前{'涨' if yoy(e['CPIAUCSL']) > 0 else '跌'}了 {abs(yoy(e['CPIAUCSL'])):.1f}%（{int(e['CPIAUCSL'][-1][0][5:7])} 月）。")
    if len(e["UNRATE"]) > 1:
        pts.append(f"失业率 {e['UNRATE'][-1][1]}%，前一个月是 {e['UNRATE'][-2][1]}%。")
    if len(e["PAYEMS"]) > 1:
        pts.append(f"非农就业一个月{'增加' if e['PAYEMS'][-1][1] >= e['PAYEMS'][-2][1] else '减少'} {abs(e['PAYEMS'][-1][1] - e['PAYEMS'][-2][1]) / 10:.1f} 万人。")
    if e["ICSA"]:
        pts.append(f"最近一周有 {e['ICSA'][-1][1] / 1e4:.1f} 万人第一次申请失业救济。")
    if len(e["M2SL"]) > 13:
        pts.append(f"市面上的钱（M2）有 {e['M2SL'][-1][1] / 1e3:.1f} 万亿美元，比一年前多 {yoy(e['M2SL']):.1f}%。")
    if e["WALCL"]:
        pts.append(f"美联储手上的资产有 {e['WALCL'][-1][1] / 1e6:.2f} 万亿美元。")
    if len(e["CSUSHPINSA"]) > 13:
        pts.append(f"全美房价比一年前{'涨' if yoy(e['CSUSHPINSA']) > 0 else '跌'} {abs(yoy(e['CSUSHPINSA'])):.1f}%。")
    if e["GFDEBTN"]:
        pts.append(f"美国国债总额 {e['GFDEBTN'][-1][1] / 1e6:.1f} 万亿美元。")
    if len(pts) > 3:
        out.append(dict(src="mkt", kind="行情", pub="圣路易斯联储", title="美国经济体检：物价、就业、房价和国债", link=f"{src}CPIAUCSL#{now:%Y%m%d}", points=pts, t=int(now.timestamp()), imp=7.0, prov="一手",
                        note="数字来自美国劳工统计局、美联储和财政部，由圣路易斯联储汇整。官方之后可能会修正。"))

    try:   # the European Central Bank's daily rates
        r = json.loads(get(f"https://api.frankfurter.dev/v1/{now - timedelta(days=33):%Y-%m-%d}..?base=USD", 20))["rates"]
        days = sorted(r)
        rows = []
        if len(day.get("DEXTAUS") or []) > 1:
            v = day["DEXTAUS"]
            rows.append([f"新台币（{short(v[-1][0])}）", num(v[-1][1]), round((v[-1][1] / v[-2][1] - 1) * 100, 2), keep(v)])
        for x in split(FX):
            v = [(d, r[d][x[0]]) for d in days if x[0] in r[d]]
            if len(v) > 1:
                rows.append([f"{x[1]}（{short(v[-1][0])}）", num(v[-1][1]), round((v[-1][1] / v[-2][1] - 1) * 100, 2), keep(v)])
        c = board("外汇：1 美元能换多少？" + "，".join(f"{q[0].split('（')[0]} {q[1]}" for q in rows[:3]), rows, "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/", now, 7.2,
                  lead=["数字变大，代表美元变贵、当地的钱变便宜。括号里是报价日期。"])
        out.append({**c, "name": "外汇", "prov": "一手", "span": "最近一个月"})
    except Exception as ex:
        print(f"  skip currencies: {ex}", file=sys.stderr)
    return out


# shares and funds traded around the clock as tokens backed by the real thing: minutes old, and free to read from a phone
LIVE_FUNDS = "sp500-xstock 标普500基金 SPY|nasdaq-xstock 纳斯达克100基金 QQQ|vaneck-semiconductor-etf-bstocks-tokenized-stock 半导体基金 SMH|ishares-china-large-cap-etf-ondo-tokenized 中国大型股基金 FXI|kraneshares-star-market-50-etf-bstocks-tokenized-etf 中国科创50基金|ishares-msci-south-korea-etf-bstocks-tokenized-stock 韩国基金 EWY|ishares-core-msci-emerging-markets-etf-ondo-tokenized-etf 新兴市场基金 IEMG|ishares-core-msci-eafe-etf-ondo-tokenized-etf 欧洲日本澳洲基金 IEFA|ishares-20-year-treasury-bond-etf-ondo-tokenized-etf 美国长期国债 TLT|gold-xstock 黄金基金 GLD|ishares-silver-trust-ondo-tokenized-stock 白银基金 SLV|united-states-oil-fund-ondo-tokenized 原油基金 USO"
LIVE_STOCKS = "nvidia-xstock 英伟达|apple-xstock 苹果|microsoft-xstock 微软|alphabet-xstock 谷歌|amazon-xstock 亚马逊|meta-xstock Meta|tesla-xstock 特斯拉|tsmc-bstocks-tokenized-stock 台积电 ADR|broadcom-bstocks-tokenized-stock 博通|micron-technology-ondo-tokenized-stock 美光|amd-xstock AMD|intel-tokenized-bstocks 英特尔|palantir-xstock Palantir|netflix-xstock 奈飞|berkshire-hathaway-xstock 伯克希尔 B|alibaba-bstocks-tokenized-stock 阿里巴巴 ADR|coinbase-xstock Coinbase|robinhood-xstock Robinhood|microstrategy-xstock Strategy（囤比特币）|gamestop-xstock 游戏驿站 GME"
METALS = "pax-gold 黄金 1盎司（PAXG）|tether-gold 黄金 1盎司（XAUT）|kinesis-silver 白银 1盎司（KAG）"
CG = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&sparkline=true&price_change_percentage=24h&per_page=100&"


def coins(get, now):
    row = lambda c, name=None: [name or (c["name"] if c["name"].upper() == c["symbol"].upper() else f"{c['name']} {c['symbol'].upper()}"), "$" + num(c["current_price"]), round(c.get("price_change_percentage_24h") or 0, 2), [float(f"{x:.5g}") for x in ((c.get("sparkline_in_7d") or {}).get("price") or [])[::8]]]
    out = []

    def ask(q):
        for wait in (0, 20, 45):
            time.sleep(wait)
            try:
                return json.loads(get(CG + q, 25))
            except Exception as e:
                print(f"  coingecko: {str(e)[:60]}", file=sys.stderr)
        return []
    top = [c for c in ask("order=market_cap_desc") if c["current_price"] and c["symbol"].lower() not in STABLE and not re.search(r"usd|wrapped|staked|gold|heloc", c["name"], re.I)][:20]
    if top:
        c = board("加密货币：" + "，".join(f"{r['name']} ${num(r['current_price'])}" for r in top[:2]), [row(c) for c in top], "https://www.coingecko.com/", now, 7.4, note="加密货币波动很大，可能亏光。" + NOTE)
        out.append({**c, "name": "加密货币", "span": "最近七天", "live": [r["id"] for r in top]})
    time.sleep(2)
    split = lambda l: [x.split(" ", 1) for x in l.split("|")]
    got = {c["id"]: c for c in ask("ids=" + ",".join(x[0] for l in (LIVE_FUNDS, LIVE_STOCKS, METALS) for x in split(l)))}
    fresh = lambda c: c and c.get("current_price") and (now - datetime.fromisoformat(c["last_updated"].replace("Z", "+00:00"))).total_seconds() < 6 * 3600
    how = "这些是有真实股票或基金做抵押、24 小时交易的代币，价格紧跟真实市价，但会有小差距，美股休市时差距可能变大。右边是 24 小时涨跌。"
    for title, spec, imp, lead, url in (("全球市场现在的价格", LIVE_FUNDS, 8.2, how, "https://www.coingecko.com/en/categories/tokenized-exchange-traded-funds-etfs"),
                                        ("美股大公司现在的价格", LIVE_STOCKS, 8.0, how, "https://www.coingecko.com/en/categories/tokenized-stock"),
                                        ("黄金和白银现在的价格", METALS, 7.6, "这是由实物金银支撑的代币市价，很接近国际现货价，但不完全一样。右边是 24 小时涨跌。", "https://www.coingecko.com/en/coins/pax-gold")):
        ok = [(k, n) for k, n in split(spec) if fresh(got.get(k))]
        if ok:
            rows = [row(got[k], n) for k, n in ok]
            c = board(f"{title}：" + "，".join(f"{r[0]} {r[1]}" for r in rows[:2]), rows, url, now, imp, lead=[lead])
            out.append({**c, "name": title, "span": "最近七天", "live": [k for k, _ in ok]})
    return out


MIS = "tse_t00 台股大盘|otc_o00 柜买指数|tse_2330 台积电|tse_2317 鸿海|tse_2454 联发科|tse_2308 台达电|tse_2382 广达|tse_3711 日月光|tse_2303 联电|tse_2881 富邦金|tse_2882 国泰金|tse_2891 中信金|tse_2412 中华电|tse_1303 南亚|tse_1301 台塑|tse_2002 中钢|tse_2603 长荣|tse_2609 阳明|tse_3231 纬创|tse_2357 华硕|tse_0050 元大台湾50|tse_0056 元大高股息|tse_00878 国泰永续高股息|tse_00919 群益台湾精选高息"


def taiwan(get, now):
    """Prices as they stand during Taiwan's trading day; its server often needs a second knock."""
    spec = [x.split(" ", 1) for x in MIS.split("|")]
    u = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp?json=1&delay=0&ex_ch=" + urllib.parse.quote("|".join(k + ".tw" for k, _ in spec))
    for k in range(6):
        try:
            got = {f"{r['ex']}_{r['c']}": r for r in json.loads(get(u, 20))["msgArray"]}
            break
        except Exception as e:
            print(f"  taiwan intraday: {str(e)[:60]}", file=sys.stderr)
            time.sleep(4)
    else:
        return []
    rows, stamp = [], 0
    for k, n in spec:
        r = got.get(k) or {}
        try:
            y = float(r["y"])
            p = next(float(v) for v in (r.get("z"), r.get("pz"), (r.get("b") or "").split("_")[0]) if v and v != "-" and float(v))
        except (KeyError, ValueError, StopIteration):
            continue
        rows.append([n + ("" if k[4] in "to" else " " + r["c"]), num(p), round((p / y - 1) * 100, 2), []])
        stamp = max(stamp, int(r.get("tlong") or 0) // 1000)
    if len(rows) < 3:
        return []
    t = datetime.fromtimestamp(stamp, timezone(timedelta(hours=8)))
    c = board(f"台股{'盘中' if (now - t).total_seconds() < 1500 else '最新收盘'}：大盘 {rows[0][1]}，{'涨' if rows[0][2] >= 0 else '跌'} {abs(rows[0][2]):.2f}%", rows, "https://mis.twse.com.tw/stock/index", now, 8.2)
    return [{**c, "pub": "台湾证券交易所", "name": "台股盘中", "when": f"{t:%m-%d %H:%M} 报价", "prov": "一手"}]


BOARDS_SAVED = Path(__file__).resolve().parent.parent / "data" / "boards.json"


def market(get, now):
    """All price tables; one whose source is down this time is shown from the last good run, with its own time on it."""
    def run(f):
        try:
            return f(get, now)
        except Exception as e:
            print(f"  skip {f.__name__}: {type(e).__name__} {str(e)[:80]}", file=sys.stderr)
            return []
    with ThreadPoolExecutor(3) as ex:
        new = {c.get("name") or c["title"]: c for r in ex.map(run, (prices, coins, taiwan)) for c in r}
    try:
        old = json.loads(BOARDS_SAVED.read_text(encoding="utf-8"))
    except Exception:
        old = {}
    out = {k: c for k, c in old.items() if now.timestamp() - c["t"] < 20 * 3600} | new
    BOARDS_SAVED.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[market] {len(new)} fresh tables: {', '.join(new)}", file=sys.stderr)
    return list(out.values())


TWSE_SAVED = Path(__file__).resolve().parent.parent / "data" / "twse.json"


def twse(get, now):
    """Taiwan's exchange is slow to answer from abroad: ask for each table twice, and fall back on the last good copy (prices carry their own date)."""
    try:
        saved = json.loads(TWSE_SAVED.read_text(encoding="utf-8"))
    except Exception:
        saved = {}

    def ask(path):
        for wait in (25, 50):
            try:
                rows = json.loads(get("https://openapi.twse.com.tw/v1/" + path, wait))
                if rows:
                    return path, rows
            except Exception as e:
                print(f"  twse {path}: {type(e).__name__} {str(e)[:70]}", file=sys.stderr)
        return path, saved.get(path) or []
    with ThreadPoolExecutor(3) as ex:
        data = dict(ex.map(ask, ("exchangeReport/STOCK_DAY_ALL", "exchangeReport/MI_INDEX", "opendata/t187ap04_L")))
    TWSE_SAVED.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    f = lambda x: float(str(x).replace(",", "") or 0)
    out = []
    rows = []
    for r in data["exchangeReport/STOCK_DAY_ALL"]:
        try:
            p, d = f(r["ClosingPrice"]), f(r["Change"])
            if p > d and f(r["TradeValue"]) > 5e7:
                rows.append((r["Name"].strip(), p, d / (p - d) * 100, f(r["TradeValue"]), r["Code"], r["Date"]))
        except (ValueError, KeyError):
            continue
    if rows:
        d = rows[0][5]
        day = f"{int(d[:-4]) + 1911}-{d[-4:-2]}-{d[-2:]}"
        link = "https://www.twse.com.tw/zh/trading/historical/mi-index.html"
        show = lambda rs: [[f"{r[0]} {r[4]}", num(r[1]), round(r[2], 2), []] for r in rs]
        full = [r for r in rows if abs(r[2]) < 10.2]    # first-day listings and splits have no price limit and would fill the table
        for t, rs in (("台股涨幅最大", sorted(full, key=lambda r: -r[2])[:15]), ("台股跌幅最大", sorted(full, key=lambda r: r[2])[:15]), ("台股成交金额最大", sorted(rows, key=lambda r: -r[3])[:15])):
            lead = [("成交金额前三：" + "、".join(f"{r[0]}（{r[3] / 1e8:,.0f} 亿元）" for r in rs[:3]) if "金额" in t else "前三：" + "、".join(f"{r[0]} {r[2]:+.1f}%" for r in rs[:3])) + "。只算当天成交超过五千万元的股票。"]
            c = board(f"{t}：{rs[0][0]}、{rs[1][0]}、{rs[2][0]}", show(rs), link + "?" + urllib.parse.quote(t), now, 6.8, lead=lead)
            out.append({**c, "when": day + " 收盘", "name": t, "prov": "一手"})
    idx = {r["指數"]: r for r in data["exchangeReport/MI_INDEX"]}
    rows = []
    for k in "發行量加權股價指數 臺灣50指數 臺灣公司治理100指數 臺灣高股息指數 半導體類指數 電子工業類指數 電腦及週邊設備類指數 電子零組件類指數 通信網路類指數 金融保險類指數 航運類指數 鋼鐵類指數 塑膠類指數 食品類指數 生技醫療類指數 建材營造類指數 觀光餐旅類指數 汽車類指數 綠能環保類指數 紡織纖維類指數".split():
        r = idx.get(k)
        if r and r["漲跌百分比"]:
            pc = abs(f(r["漲跌百分比"])) * (-1 if "-" in r["漲跌"] + r["漲跌百分比"] else 1)
            rows.append(["加權指数（大盘）" if k.startswith("發行量") else k.replace("類指數", "").replace("指數", ""), num(f(r["收盤指數"])), pc, []])
            d = r["日期"]
    if rows and rows[0][0].startswith("加權"):
        c = board(f"台股大盘 {rows[0][1]} 点，{'涨' if rows[0][2] >= 0 else '跌'} {abs(rows[0][2]):.2f}%", rows, "https://www.twse.com.tw/zh/indices/", now, 8.0)
        out.append({**c, "when": f"{int(d[:-4]) + 1911}-{d[-4:-2]}-{d[-2:]} 收盘", "name": "台股大盘和各行业", "prov": "一手"})
    news = 0
    for r in data["opendata/t187ap04_L"]:
        r = {k.strip(): (v or "").strip() for k, v in r.items()}
        subj, body = re.sub(r"\s+", "", r.get("主旨", "")), r.get("說明", "")
        # numbered form fields: keep the ones with an answer
        parts = [re.sub(r"\s+", "", p) for p in re.split(r"\n(?=\d{1,2}[.、])", body)]
        parts = [re.sub(r"^\d{1,2}[.、]", "", p) for p in parts]
        parts = [p for p in parts if len(p) > 14 and not re.match("事實發生日|發生日期|公司名稱|與公司關係|相互持股|傳播媒體|符合條款|本公司或子公司|報導日期", p) and not re.search(r"[:：](?:無|不適用|否|NA|N/A|無。|不適用。)$", p)]
        if not subj or len("".join(parts)) < 40 or news >= 60:
            continue
        d, h = r["發言日期"], r.get("發言時間", "0").zfill(6)
        t = datetime(int(d[:-4]) + 1911, int(d[-4:-2]), int(d[-2:]), min(23, int(h[:2])), min(59, int(h[2:4])), tzinfo=timezone(timedelta(hours=8)))
        big = re.search("收購|合併|減資|增資|訴訟|澄清|解散|重整|退票|違約|停工|火災|資安|裁罰|董事長|總經理|庫藏股|財務報告|盈餘|股利|下市|終止", subj)
        news += 1
        out.append(dict(src="twco", kind="新闻", title=f"{r['公司名稱']}（{r['公司代號']}）公告：{subj}"[:120], points=[p[:260] for p in parts[:4]], body=[p[:600] for p in parts[:9]], dup=True,
                        link=f"https://mops.twse.com.tw/mops/#/web/t05sr01_1?co_id={r['公司代號']}&d={d}&t={h}", t=int(t.timestamp()), imp=6.2 if big else 4.6, prov="一手", note="公司自己申报的重大讯息原文：能证明公司这样说过，也带着公司的立场。"))
    return out


def trending(get, now):
    rows = json.loads(get("https://api.coingecko.com/api/v3/search/trending", 20))["coins"]
    q = [[c["item"]["name"] + " " + c["item"]["symbol"], "$" + num(float(c["item"]["data"]["price"])), round(c["item"]["data"]["price_change_percentage_24h"]["usd"], 2), []] for c in rows][:15]
    c = board("现在最多人搜的加密货币：" + "、".join(r[0].rsplit(" ", 1)[0] for r in q[:3]), q, "https://www.coingecko.com/en/highlights/trending-crypto", now, 5.8,
              note="很多人搜不代表值得买，小币种容易被人操纵。" + NOTE)
    return [{**c, "name": "最多人搜的加密货币"}]


# encyclopedia entries: ideas, tools, crashes, frauds and people of the money world
WIKI = """复利|货币时间价值|机会成本|现值|资本资产定价模型|有效市场假说|随机漫步假说|现代投资组合理论|风险|分散投资|夏普比率|贝塔系数|安全边际|价值投资|成长投资|技术分析|基本面分析|动量投资|道氏理论|K线|移动平均线|艾略特波浪理论|相对强弱指数|布林带|市盈率|市净率|每股盈余|股息|股息收益率|
自由现金流|资产负债表|利润表|现金流量表|会计|审计|股票|优先股|债券|国债|垃圾债券|可转换债券|收益率曲线|信用评级|共同基金|指数基金|交易所交易基金|对冲基金|私募股权基金|风险投资|天使投资人|主权财富基金|退休金|房地产投资信托|期货|期权|布莱克-舒尔斯模型|掉期|信用违约互换|金融衍生工具|卖空|保证金|
杠杆 (金融)|做市商|高频交易|算法交易|套利|投机|套息交易|首次公开募股|股票分割|股票回购|恶意收购|杠杆收购|并购|内线交易|市场操纵|庞氏骗局|传销|查尔斯·庞兹|伯纳德·麦道夫|安然丑闻|郁金香狂热|南海泡沫事件|密西西比公司|1929年华尔街股灾|经济大萧条|黑色星期一 (1987年)|亚洲金融危机|长期资本管理公司|互联网泡沫|次贷危机|
2008年环球金融危机|雷曼兄弟|欧洲主权债务危机|日本资产价格泡沫|2010年闪电崩盘|GameStop轧空事件|货币|金本位|布雷顿森林体系|法定货币|通货膨胀|恶性通货膨胀|通货紧缩|滞胀|量化宽松|货币政策|财政政策|中央银行|美国联邦储备系统|国际货币基金组织|世界银行|准备金|部分准备金制度|挤兑|存款保险|利率|实际利率|
国内生产总值|消费者物价指数|菲利普斯曲线|经济泡沫|经济周期|凯恩斯主义经济学|货币主义|奥地利经济学派|行为经济学|前景理论|损失厌恶|沉没成本|羊群效应|赌徒谬误|博弈论|比特币|以太坊|区块链|稳定币|去中心化金融|Mt. Gox|FTX|加密货币|黄金|白银|原油|石油输出国组织|1973年石油危机|外汇市场|汇率|购买力平价|大麦克指数|
纽约证券交易所|纳斯达克|伦敦证券交易所|东京证券交易所|香港交易所|上海证券交易所|台湾证券交易所|标准普尔500指数|道琼斯工业平均指数|沃伦·巴菲特|查理·芒格|本杰明·格雷厄姆|彼得·林奇|乔治·索罗斯|约翰·博格|瑞·达利欧|詹姆斯·西蒙斯|杰西·利弗莫尔|约翰·梅纳德·凯恩斯|米尔顿·弗里德曼|亚当·斯密|国富论|资本论|
保险|再保险|精算学|抵押贷款|信用卡|信用评分|税|避税港|洗钱|普惠金融|小额信贷|基本收入|基尼系数|财富分配|彩票|赌博|凯利公式|扑克|财务自由""".replace("\n", "").split("|")
