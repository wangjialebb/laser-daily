"""Verify a live edition at its canonical URL without relying on a logged-in browser."""
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json,time,os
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

def regional(host):
    # Public HTTP availability only. Guest checks observe the host's home page.
    api="https://api.globalping.io/v1/measurements"
    data=dict(type="http",target=host,locations=[{"country":"CN"}],limit=5,
              measurementOptions={"protocol":"HTTPS","request":{"method":"GET"}})
    try:
        req=Request(api,data=json.dumps(data).encode(),headers={"Content-Type":"application/json","User-Agent":"LaserDaily/1.0 (public page availability)"})
        with urlopen(req,timeout=12) as r: ident=json.load(r)['id']
        for delay in (3,5,8):
            time.sleep(delay)
            with urlopen(api+'/'+ident,timeout=15) as r: s=json.load(r)
            if s.get('status')=='finished':break
        print("Mainland",host,[
            (p['probe'].get('city'),p['probe'].get('network'),p['result'].get('statusCode'),p['result'].get('status'))
             for p in s.get("results",[]) if p['probe'].get('country')=='CN'])
    except HTTPError as e: print("Monitor",host,e.code,e.read(220).decode("utf-8","replace").replace("\n"," "))
    except Exception as e: print("Monitor",host,str(e)[:100])

for delay in [2,10,25,42]:
    time.sleep(delay)
    try:
        page=download('').decode()
        current=json.loads(download('applications.json'))
        assert current['day']==local['day'] and current['stamp']==local['stamp']
        assert '空间激光研究日报' in page and 'function mapPage' in page and local['stamp'] in page
        assert 'cdn.jsdelivr.net/gh/' not in page and 'githack.com/' not in page
        for src in ['figures/cover.jpg',next(x['picture']['preview'] for x in current['items'] if x['picture']['preview'].startswith('figures/'))]:
            assert download(src).startswith(b'\xff\xd8')
        print('Site live',BASE,local['day'],local['stamp'],len(current['items']),'items')
        break
    except Exception as exc:
        print('Site check',str(exc)[:170])
else:
    raise SystemExit('No current public edition returned yet')
if os.environ['GITHUB_EVENT_NAME']=='push':regional(HOST)
