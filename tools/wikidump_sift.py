import sys,json,re
W=json.load(open('want.json'));R=re.compile(rb'"page_id":\s*(\d+)')
for l in sys.stdin.buffer:
    m=R.search(l[:80])
    if not m or m[1].decode() not in W:continue
    d=json.loads(l)
    if d.get('page_type')=='redirect':continue
    t={x.split('/',1)[1].split('|')[0]:int(x.split('|')[1]) for x in d.get('weighted_tags') or [] if 'prediction.articletopic/' in x and '|' in x}
    print(json.dumps([d['page_id'],d['title'],(d.get('opening_text') or '')[:2500],t,(d.get('category') or [])[:12],d.get('incoming_links')],ensure_ascii=False))
