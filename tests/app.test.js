// The app's own rules, tried on thousands of random inputs.   node --test tests
const test=require("node:test"),assert=require("node:assert"),fs=require("fs"),vm=require("vm"),path=require("path");
const js=fs.readFileSync(path.join(__dirname,"../index.html"),"utf8").match(/<script>\s*([\s\S]*?)<\/script>/g).map(s=>s.replace(/<\/?script>/g,"")).join("\n");
const any=()=>new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>"":k===Symbol.iterator?[][Symbol.iterator]:k==="then"?undefined:k==="length"?0:any(),apply:any,construct:any,set:()=>true});   // stands in for the page
const box={document:any(),navigator:{},location:{search:"",protocol:"http:"},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},IntersectionObserver:any(),addEventListener(){},setInterval(){},setTimeout(){},clearTimeout(){},clearInterval(){},fetch:()=>Promise.reject(new Error("offline")),URL,URLSearchParams,console,window:{}};
vm.createContext(box);
vm.runInContext(js.replace(/\}\s*$/,";globalThis.app={weave,rank,spread,embedOf,urlIn,patch,esc,plain,norm,outside,setData:(d,l=[])=>{data=d;lib=l;reindex()},state:()=>st}}"),box);
const A=box.app;let seed=7;const R=n=>(seed=(seed*1103515245+12345)%2147483648)%n,pick=a=>a[R(a.length)],now=Math.floor(Date.now()/1000);
const KIND=["新闻","知识","预测","日程","行情","观点","福利","综述","核查",undefined],SRC=["bbc","cna","mkt","tube","aizh","lo-fr","wiki","poly","launch","freezh","qa","voices","hn"];
const cards=n=>Array.from({length:n},(_,k)=>({id:pick(SRC)+"-"+k,src:pick(SRC),kind:pick(KIND),title:"题"+k,link:"https://x/"+k,points:Array(1+R(4)).fill("一句话。".repeat(1+R(40))),imp:R(100)/10,t:R(5)?now-R(4e5):undefined,hot:R(3)?undefined:pick(["美元","伊朗"]),n:R(2)?R(900):undefined,voices:R(30)?undefined:[["a","b","c","d","https://e"]]}));
const same=(a,b)=>assert.deepStrictEqual([...a].map(i=>i.id).sort(),[...b].map(i=>i.id).sort());

test("mixing the stream shows every unread card once and loses none",()=>{for(let r=0;r<150;r++){const c=cards(R(120)),st=A.state();st.read={};const read=new Set(c.filter(()=>!R(4)).map(i=>i.id));read.forEach(id=>st.read[id]=now);A.setData({items:c,sources:[]});
 const out=[...A.weave(c.slice())];assert.strictEqual(new Set(out.map(i=>i.id)).size,out.length);same(out.filter(i=>!read.has(i.id)),c.filter(i=>!read.has(i.id)))}});
test("ranking and spreading only change the order",()=>{for(let r=0;r<200;r++){const c=cards(R(60));A.state().read={};same(A.rank(c.slice()),c);same(A.spread(c.slice()),c)}});
test("the small update leads to the same cards as the whole file",()=>{for(let r=0;r<300;r++){const all=cards(60),old=all.filter(()=>R(2)),neu=all.filter(()=>R(2)),o=new Set(old.map(i=>i.id)),n=new Set(neu.map(i=>i.id));
 same(A.patch({items:old},{items:neu.filter(i=>!o.has(i.id)),gone:old.filter(i=>!n.has(i.id)).map(i=>i.id)}).items,neu)}});
test("text from outside can never become code",()=>{for(let r=0;r<3000;r++){const s=Array.from({length:R(12)},()=>pick(["<",">",'"',"'","&","script","onerror=","字"])).join("");assert(!/[<>"']/.test(A.esc(s)))}});
test("a pasted link only ever opens a player of its own platform",()=>{
 const ok=/^https:\/\/(platform\.twitter\.com|www\.youtube-nocookie\.com|player\.bilibili\.com|www\.facebook\.com\/plugins|www\.instagram\.com|www\.threads\.com|www\.tiktok\.com|open\.douyin\.com|embed\.reddit\.com|t\.me|www\.linkedin\.com\/embed|assets\.pinterest\.com|embed\.nicovideo\.jp|player\.vimeo\.com|open\.spotify\.com\/embed)\//;
 const H=["x.com","evilx.com","x.com.evil.io","youtube.com","youtu.be","bilibili.com","facebook.com","instagram.com","threads.net","tiktok.com","douyin.com","reddit.com","t.me","linkedin.com","vimeo.com","javascript","mastodon.social","notfacebook.com"],P=["/a/status/1","/watch?v=abc","/video/BV1xx","/p/ab/","/@me/post/x1","/@me/video/12","/r/a/comments/b","/c/12","/@me/123",'/status/1"onload=x',"/../../","/123"];
 for(let r=0;r<4000;r++){const h=pick(H),u=pick(["https://","http://"])+h+pick(P),e=A.embedOf(u);if(!e||!e[1]||Array.isArray(e[1]))continue;assert(!/["<>\s]/.test(e[1]),e[1]);assert(ok.test(e[1])||(e[0]==="Mastodon"&&e[1].startsWith("https://"+h+"/@")),u+" -> "+e[1])}
 assert.strictEqual(A.embedOf("javascript:alert(1)")&&A.embedOf("javascript:alert(1)")[1],null)});
test("a link is found inside shared text and ends where the text goes on",()=>{for(const [s,u] of [["看看 https://a.b/c?d=1，真的吗","https://a.b/c?d=1"],["【标题】https://a.b/c】","https://a.b/c"],["没有链接",undefined]])assert.strictEqual(A.urlIn(s),u)});
