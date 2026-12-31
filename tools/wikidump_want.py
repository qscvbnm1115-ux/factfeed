import gzip,re,json,collections,time
S='/tmp/claude-0/s/242764134002/scratchpad/zhwiki/';T=json.load(open('/home/user/factfeed/data/k_work/topics.json'))
n=collections.Counter();en={};t=time.time()
R=re.compile(rb"\((\d+),'([a-z_-]+)','(.*)'\)[,;]")
for l in gzip.open(S+'ll.sql.gz','rb'):
    m=R.match(l)
    if not m:continue
    a,g,x=m.groups()
    if b':' in x and re.match(rb'[^ ]{3,24}:[^ ]',x):continue
    n[int(a)]+=1
    if g==b'en':en[int(a)]=re.sub(rb'\\(.)',rb'\1',x).decode('utf8','ignore').replace('_',' ')
W={p:[e,n[p]] for p,e in en.items() if e in T}
print('pages',len(n),'vital with zh',len(W),time.time()-t)
extra=[p for p,c in n.most_common() if p not in W]
for k in (5000,10000,15000,20000,30000):print(k,n[extra[k]],en.get(extra[k]))
for p in extra[:45000]:W[p]=[en.get(p,''),n[p],1]
json.dump(W,open(S+'want.json','w'))
have={v[0] for v in W.values()};T2={k:v for k,v in T.items()}
for k,v in T2.items():v[3]='zh' if k in have else ''
print('no zh',sum(v[3]=='' for v in T2.values()),[k for k,v in T2.items() if v[3]==''][:15])
