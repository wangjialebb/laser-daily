"""Verify a live edition at its canonical URL without relying on a logged-in browser."""
from pathlib import Path
from urllib.request import Request,urlopen
import json,time
HOST="wangjialebb.w7s.io"
BASE="https://"+HOST+"/laser-daily/"
DOC=Path(__file__).resolve().parents[1]/"docs"
local=json.loads((DOC/'applications.json').read_text(encoding='utf8'))

def download(path):
    req=Request(BASE+path,headers={'User-Agent':'Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'})
    with urlopen(req,timeout=24) as r:
        raw=r.read(11500000)
        print('Site public',r.status,r.geturl(),r.headers.get_content_type(),len(raw))
        return raw

for delay in [2,10,25,42]:
    time.sleep(delay)
    try:
        page=download('').decode()
        current=json.loads(download('applications.json?v='+str(time.time_ns())))
        assert current['day']==local['day'] and current['stamp']==local['stamp'], 'JSON edition stale'
        assert '空间激光研究日报' in page and 'function mapPage' in page and local['stamp'] in page, 'HTML edition stale'
        assert 'cdn.jsdelivr.net/gh/' not in page and 'githack.com/' not in page, 'old mirror still present'
        for src in ['figures/cover.jpg',next(x['picture']['preview'] for x in current['items'] if x['picture']['preview'].startswith('figures/'))]:
            assert download(src).startswith(b'\xff\xd8')
        print('Site live',BASE,local['day'],local['stamp'],len(current['items']),'items')
        break
    except Exception as exc:
        print('Site check',str(exc)[:170])
else:
    raise SystemExit('No current public edition returned yet')
