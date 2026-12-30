"""The world in its own words: local media found by searching in each country's language, then shown in Chinese."""
import urllib.parse

LOCAL = [  # id, name, language shown to the reader, setlang, country, searches (economy, protest, society, crime, rural life, culture, science, youth...)
    ("ja", "日本本地媒体", "日文", "ja-jp", "JP", "賃上げ|過疎 集落|少子化|事件 逮捕|伝統工芸|若者 意識調査|研究 発見|物価高 暮らし|農家|訴訟 判決"),
    ("ko", "韩国本地媒体", "韩文", "ko-kr", "KR", "파업|청년 실업|저출산|전세 사기|농촌|재판 선고|연구 발견|집회 시위|물가|자영업자"),
    ("es", "西班牙本地媒体", "西班牙文", "es-es", "ES", "huelga|vivienda alquiler|despoblación rural|juicio sentencia|estudio científico|jóvenes empleo|patrimonio|agricultores"),
    ("mx", "拉丁美洲本地媒体", "西班牙文", "es-mx", "MX", "protesta campesinos|migrantes|desaparecidos|pueblos indígenas|inflación canasta|sindicato paro|Amazonía|corrupción investigación"),
    ("ar2", "阿根廷和智利媒体", "西班牙文", "es-ar", "AR", "paro general|jubilados|inflación dólar|mapuche|universidad pública|minería litio|cooperativa|barrio vecinos"),
    ("pt", "巴西本地媒体", "葡萄牙文", "pt-br", "BR", "greve|indígenas|favela|desmatamento|desemprego|pesquisa descoberta|agricultura familiar|polícia operação"),
    ("fr", "法国本地媒体", "法文", "fr-fr", "FR", "grève|agriculteurs|banlieue|procès|retraite|étude chercheurs|village|logement"),
    ("af", "法语非洲媒体", "法文", "fr-fr", "SN", "Sénégal société|Côte d'Ivoire économie|Mali sécurité|Congo mines|Cameroun|Burkina Faso|Madagascar|Niger"),
    ("de", "德国本地媒体", "德文", "de-de", "DE", "Streik|Mieten|Landwirte|Prozess Urteil|Studie Forscher|Pflege|Rente|Kommune"),
    ("it", "意大利本地媒体", "意大利文", "it-it", "IT", "sciopero|borgo spopolamento|processo sentenza|ricerca scoperta|precari lavoro|mafia|agricoltori"),
    ("ru", "俄语媒体", "俄文", "ru-ru", "RU", "протест|зарплаты|деревня|суд приговор|учёные открыли|цены|мигранты|пенсия"),
    ("uk", "乌克兰本地媒体", "乌克兰文", "uk-ua", "UA", "громада|фронт|енергетика|переселенці|суд|економіка|волонтери"),
    ("pl", "波兰本地媒体", "波兰文", "pl-pl", "PL", "strajk|rolnicy|wyrok sąd|naukowcy odkrycie|ceny|mieszkania"),
    ("ar", "阿拉伯语媒体", "阿拉伯文", "ar-sa", "SA", "احتجاجات|اقتصاد أسعار|محكمة|اكتشاف أثري|شباب بطالة|إضراب|لاجئون|مزارعون"),
    ("fa", "波斯语媒体", "波斯文", "fa-ir", "IR", "اعتراض|تورم قیمت|کارگران|دادگاه|زنان|آب خشکسالی|دانشجویان"),
    ("tr", "土耳其本地媒体", "土耳其文", "tr-tr", "TR", "grev|enflasyon|köy|mahkeme|deprem|gençler işsizlik|arkeoloji keşif"),
    ("he", "以色列希伯来文媒体", "希伯来文", "he-il", "IL", "הפגנה|יוקר המחיה|בית המשפט|מחקר|שביתה|חברה"),
    ("hi", "印度印地语媒体", "印地文", "hi-in", "IN", "किसान|हड़ताल|गांव|महंगाई|कोर्ट फैसला|बेरोजगारी|मजदूर"),
    ("bn", "孟加拉语媒体", "孟加拉文", "bn-bd", "BD", "শ্রমিক|কৃষক|আন্দোলন|দ্রব্যমূল্য|আদালত|গ্রাম|শিক্ষার্থী"),
    ("ur", "巴基斯坦乌尔都语媒体", "乌尔都文", "ur-pk", "PK", "احتجاج|مہنگائی|کسان|عدالت|مزدور|تعلیم"),
    ("id", "印尼本地媒体", "印尼文", "id-id", "ID", "buruh|petani|harga pangan|mahasiswa demo|desa|korupsi sidang|penelitian temuan|nelayan"),
    ("vi", "越南本地媒体", "越南文", "vi-vn", "VN", "công nhân|nông dân|giá nhà|tòa án|khảo cổ|làng nghề|kinh tế"),
    ("th", "泰国本地媒体", "泰文", "th-th", "TH", "ชาวนา|ค่าแรง|ชุมนุม|ศาล|เศรษฐกิจ|ชุมชน|วิจัย ค้นพบ"),
    ("sw", "东非斯瓦希里语媒体", "斯瓦希里文", "sw-ke", "KE", "maandamano|wakulima|uchumi|mahakama|wafanyakazi|elimu"),
]
LANGS = {f"lo-{r[0]}": r[2] for r in LOCAL}


def url(words, setlang, cc):
    return f"https://www.bing.com/news/search?format=rss&qft=interval%3d%227%22&q={urllib.parse.quote(words)}&setlang={setlang}&cc={cc}"


def rss():
    return [dict(id="lo-" + i, name=n, lang=i, topic="当地语言", kind="新闻", hours=120, cap=45, feeds=[url(w, sl, cc) for w in q.split("|")]) for i, n, _, sl, cc, q in LOCAL]
