# 事实快刷

一条刷不完的信息流（PWA，可加到手机主屏幕）：过去、现在、未来混在一起，一屏一条，重要的先出。

- **现在**：中央社、Reuters、AP、新华网、财联社、Bloomberg，加上 BBC、德国之声、半岛、联合国、NPR、日本时报等各国媒体，以及按约 40 个地区和 50 个主题搜索的全网新闻（Bing News）
- **环球轮搜**：约 3,000 个词轮流搜索（每个国家 × 12 个角度、各学科、百科条目），每次 180 个，搜到的保留 5 天，越积越多
- **长文**：打开报道原页，取较长摘录和配图；读不到的只显示摘要。全文请点「看原文」
- **钱**（`scripts/money.py`）：约 180 组中英文财经搜索（股市、基金、债券、期货、外汇、黄金、加密货币、房产、并购、破产、骗局、彩票、收藏炒作……）；行情表：美日股指、油气、利率、大宗商品、美国经济（圣路易斯联储）、台股大盘与涨跌榜、上市公司重大讯息（台湾证交所）、汇率（欧洲央行，经 Frankfurter）、加密货币与金银（CoinGecko）；约 150 条投资知识。行情有延迟，不是投资建议
- **固定穿插**：台湾（中央社、自由时报、联合报、公视、新头壳、各县市搜索）、罢工/工会/游行/诉求（约 40 国）、各国议会、领导人动向；信息流约七成五是新闻
- **过去**：维基百科条目、历史上的今天、维基文库原典、古登堡计划公版书、经典论文
- **未来**：Polymarket 概率、机构展望、火箭发射日程
- **大家在聊**：微博、知乎、抖音、B站等热榜（经 NewsNow）、Bluesky、Mastodon；**GitHub** 新热门项目；[Horizon](https://github.com/Thysrael/Horizon) 科技简报
- **见伪**：每张卡标明 一手来源 / 媒体报道 / 匿名消息源 / 二手转述 / 未证实；一手加分、没证实的减分；同一家通讯社的转载不算第二家；Snopes、PolitiFact 查过的说法直接贴在相关新闻上
- 局限：这些标签由规则判断，只说明离源头多近，不保证内容为真
- 准备好的卡片快刷完时，浏览器直接向中文维基百科要新条目，所以没有尽头

文件：`scripts/fetch.py` 主流程，`scripts/sources.py` 新增来源与见伪规则，`scripts/library.py` 生成知识库 `data/library.json`（手动运行，可断点续跑）。
`scripts/enrich.py` 取长摘录与配图。长摘录存在 `data/b/`，卡片快出现时才载入。
GitHub Actions 每 10 分钟更新数据 并部署；App 打开、切回前台和每 3 分钟会取最新数据。

## 第一次设置

0. 免费账号先把仓库改成公开：Settings → General → 最底部 Danger Zone → Change visibility → Public（私有时更新任务会自动跳过）
1. 仓库 Settings → Pages → Build and deployment → Source 选 **GitHub Actions**
2. Actions 标签页 → “Update news and deploy” → Run workflow
3. 手机打开 `https://<你的用户名>.github.io/<仓库名>/`
   - iPhone（Safari）：分享 → 加入主屏幕
   - Android（Chrome）：菜单 → 安装应用 / 添加到主屏幕

本地预览：`python3 scripts/fetch.py && python3 -m http.server`
