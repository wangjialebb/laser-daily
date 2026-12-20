"""Check today's script-free reading pages and the plain image fallback."""
from phone import mark,BASE,PATHS,DOCS,ROOT,FILES,group
from urllib.request import urlopen,Request
import concurrent.futures, time, re, json
from collections import Counter
edition=json.loads((DOCS/'applications.json').read_text(encoding='utf8'))
expected=mark(edition)
totals=Counter(group(r) for r in edition['items'])
def get(url):
    req=Request(url,headers={'User-Agent':'LaserDaily/1.0 (public mobile reader verification)'})
    with urlopen(req,timeout=22) as r:
        return r.read(10000000),r.headers.get_content_type(),r.headers.get('Cache-Control','')
def read(name,base=BASE):
    try:
        url=base+name
        count=totals[next(g for g in FILES if name.endswith('/'+FILES[g]+'.ipynb'))] if name in PATHS[1:] else 6
        for i,suffix in enumerate(('', '?flush_cache=true', '', '')):
            if i:
                time.sleep((0, 2, 3, 6)[i])
            try:
                raw,kind,cache=get(url+suffix)
            except OSError as ex:
                print('Mobile retry',url+suffix,i+1,str(ex)[:100])
                if i==0 and hasattr(ex,'read'):
                    problem = re.findall(r'<(?:h1|h2|p|title)[^>]*>([^<]+)',ex.read(45000).decode('utf8','replace'))
                    print('Mobile status',url, ' '.join(problem)[:300])
                if i==3:raise
                continue
            html=raw.decode('utf8','replace')
            source=html.count("阅读原文")
            embedded=len(re.findall(r'<img[^>]*src="data:image/',html))
            fresh=expected in html and '空间激光研究日报' in html and 'rawcdn.githack.com' not in html and source>=count
            valid=kind=='text/html' and fresh and embedded>=count
            if suffix=='' and valid:break
        print('Mobile page',url,len(raw),kind,'release',expected in html,'embedded',embedded,'articles',source,'links',html.count("/mobile/"),'ok',valid)
        if name==PATHS[0]:
            print('Mobile static resources',re.findall(r'<(?:script|link) [^>]*?(?:src|href)="(https?://[^/"]+)',html)[:15])
        return valid
    except Exception as e:print('Mobile page',url,str(e)[:120]);return False
def image(host):
    name='docs/today.jpg'
    url='https://'+host+'/gh/wangjialebb/laser-daily@main/'+name
    try:
        raw,kind,cache=get(url)
        print('Mobile image',url,len(raw),kind,cache,'current',raw==(ROOT/name).read_bytes())
    except Exception as e:print('Mobile image',host,str(e)[:110])
with concurrent.futures.ThreadPoolExecutor(4) as p:
    checks=list(p.map(read,PATHS))
    image('cdn.jsdmirror.cn')
    if not checks[0]:
        alternatives=['https://nbviewer.org/urls/'+s for s in (
            'raw.githubusercontent.com/wangjialebb/laser-daily/main/',
            'cdn.jsdelivr.net/gh/wangjialebb/laser-daily/')]
        list(p.map(lambda b:read(PATHS[0],b),alternatives))
    read('today.ipynb')
if not all(checks): print('::warning::部分手机缓存可能尚未同步，请以页内日期为准')
