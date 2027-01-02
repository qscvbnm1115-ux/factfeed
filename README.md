# 事实快刷

一条刷不完的信息流（PWA，可加到手机主屏幕）：过去、现在、未来混在一起，一屏一条，重要的先出。

- **现在**：中央社、Reuters、AP、新华网、财联社、Bloomberg，加上 BBC、德国之声、半岛、联合国、NPR、日本时报等各国媒体，以及按约 40 个地区和 50 个主题搜索的全网新闻（Bing News）
- **环球轮搜**：约 3,000 个词轮流搜索（每个国家 × 12 个角度、各学科、百科条目），每次 180 个，搜到的保留 5 天，越积越多
- **长文**：打开报道原页，取较长摘录和配图；读不到的只显示摘要。全文请点「看原文」
- **钱**（`scripts/money.py`）：约 180 组中英文财经搜索（股市、基金、债券、期货、外汇、黄金、加密货币、房产、并购、破产、骗局、彩票、收藏炒作……）；行情表：美日股指、油气、利率、大宗商品、美国经济（圣路易斯联储）、台股大盘与涨跌榜、上市公司重大讯息（台湾证交所）、汇率（欧洲央行，经 Frankfurter）、加密货币与金银（CoinGecko）；约 150 条投资知识。行情有延迟，不是投资建议
- **每日进化**（`scripts/evolve.py`、`.github/workflows/evolve.yml`）：每天凌晨自动跑一次。给每门学科长新知识；找被很多人推荐、被别家证实的新网站和新频道，先试用一周；全网追昨天最多人查的词；淘汰没动静的来源；检查没坏才保存；写一张「进化日记」。学到的都在 `data/evolve.json`。要停掉：Actions → Evolve a little every day → Disable workflow。
- **新媒体**（`scripts/social.py`、`scripts/tubes.json`）：两百多个人工挑选的 YouTube 频道里播放最多的影片、Bluesky 上的记者学者与机构、Hacker News 热评、Mastodon、Lemmy、PTT、独立作者专栏；AI、GitHub、各学科新闻各有固定栏目。网友内容标「还没证实」。X 按条收费、Reddit 已关闭订阅，所以没有接。
- **知识库**（`scripts/knowledge.py`，`data/k/`）：以英文维基「重要条目」约五万条目录为骨架；中文维基百科官方整库、斯坦福哲学百科、网络哲学百科（开头摘录）、OpenAlex 四千五百多个研究主题里各自被引用最多的综述论文摘要、OpenStax 大学课本章节重点、Stack Exchange 高票问答。按学科分好，手机每次只取几个小文件
- **各国怎么说**（`scripts/voices.py`）：自动找出当天报道最多的事，用各国语言各搜一遍，并排列出标题、摘要和原文
- **音频和一手文件**（`scripts/deeper.py`）：BBC、NPR 节目直接播放；美国联邦公报新法规
- **当地声音**（`scripts/local.py`）：24 种地区／语言的当地媒体，用当地语言搜索，机器翻成中文，附原文
- **圈外**：每 7 张固定放一张你最少看的来源，不受「多来点／少来点」影响
- **破误解**：英文维基百科「常见误解」清单约 500 条
- **即时价格**：看到行情卡时，手机直接向 Binance（约 3 秒）和 CoinGecko（约 45 秒）更新；美股和各国市场用有真实资产抵押的代币价格，会有小差距；台股为证交所盘中报价，随更新抓取
- **固定穿插**：台湾（中央社、自由时报、联合报、公视、新头壳、各县市搜索）、罢工/工会/游行/诉求（约 40 国）、各国议会、领导人动向；信息流约七成五是新闻
- **过去**：维基百科条目、历史上的今天、维基文库原典、古登堡计划公版书、经典论文
- **未来**：Polymarket 概率、机构展望、火箭发射日程
- **大家在聊**：微博、知乎、抖音、B站等热榜（经 NewsNow）、Bluesky、Mastodon；**GitHub** 新热门项目；[Horizon](https://github.com/Thysrael/Horizon) 科技简报
- **见伪**：每张卡标明 一手来源 / 媒体报道 / 匿名消息源 / 二手转述 / 未证实；一手加分、没证实的减分；同一家通讯社的转载不算第二家；Snopes、PolitiFact 查过的说法直接贴在相关新闻上
- **社交台**：微博、抖音、B站、知乎、推特等各平台热榜放在一处，标出「多平台同时在热」和热了多久；贴上任何平台的链接可以直接看、收藏、对照新闻查真假
- **天机资讯站**（[fatefuldawn.com](https://fatefuldawn.com/)）：每天的 AI 日报、观点、GitHub 热门、限免、金融快讯，读它给程序用的 `llms.txt`，链接到原文
- **福利、中文科技与国际新闻**：来源清单参考了 [Resource Radar](https://github.com/ZiChuanLan/Resource-radar)（MIT）；「多平台同时在热」的想法来自 [TrendRadar](https://github.com/sansan0/TrendRadar) 和它的[另一版](https://github.com/joyce677/TrendRadar)，程序是自己写的
- **快**：先载入约 30 KB 的 `first.json` 显示前 40 张，其余在背后载入；之后每次只下载有变动的卡片（`delta.json`）
- 局限：这些标签由规则判断，只说明离源头多近，不保证内容为真
- 准备好的卡片快刷完时，浏览器直接向中文维基百科要新条目，所以没有尽头

文件：`scripts/fetch.py` 主流程，`scripts/sources.py` 新增来源与见伪规则，`scripts/knowledge.py` 给每日进化取新知识。`data/library.json` 是做好的固定内容。
`scripts/enrich.py` 取长摘录与配图。长摘录存在 `data/b/`，卡片快出现时才载入。
GitHub Actions 约每 10 分钟更新数据（定时器没动静时，由上一次更新接力启动下一次；要停就在 Actions 页停用这个 workflow） 并部署；App 打开、切回前台和每 3 分钟会取最新数据。

## 第一次设置

0. 免费账号先把仓库改成公开：Settings → General → 最底部 Danger Zone → Change visibility → Public（私有时更新任务会自动跳过）
1. 仓库 Settings → Pages → Build and deployment → Source 选 **GitHub Actions**
2. Actions 标签页 → “Update news and deploy” → Run workflow
3. 手机打开 `https://<你的用户名>.github.io/<仓库名>/`
   - iPhone（Safari）：分享 → 加入主屏幕
   - Android（Chrome）：菜单 → 安装应用 / 添加到主屏幕

## 测试

- `tests/test_rules.py`、`tests/app.test.js`：以前出过的每个错，写成「无论输入什么都必须成立」的规则，用随机资料反复试
- `tests/prove.py`：用 z3 证明规则对所有情况成立，并给出旧规则的反例。证明的是规则的模型，程序是否照做由上面的测试检查
- 每次推送自动跑（`.github/workflows/test.yml`）

本地预览：`python3 scripts/fetch.py && python3 -m http.server`
