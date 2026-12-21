"""Manual end-to-end availability check of the public mobile site."""
import datetime,concurrent.futures,json,time
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlsplit

BASE='https://wangjialebb.w7s.io/laser-daily/'

def http(url):
    try:
        with urlopen(Request(url,headers={"User-Agent":"LaserDaily/1.0 (public edition availability)"}),timeout=18) as r:
            data=r.read(12500000)
            print("Direct",r.status,url,r.headers.get_content_type(),r.headers.get("content-disposition",""),r.headers.get('cache-control',''),len(data),'hasDigest',('空间激光'.encode() in data or data.startswith(b'%PDF-')),'interactive',b'function mapPage' in data)
    except Exception as e: print("Direct",url,str(e)[:90])


def regional(url):
    parts=urlsplit(url)
    host=parts.hostname

    api="https://api.globalping.io/v1/measurements"
    data=dict(type="http",target=host,locations=[{"country":"CN"}],limit=8,
              measurementOptions={"protocol":"HTTPS","request":{"method":"GET","path":parts.path}})
    try:
        req=Request(api,data=json.dumps(data).encode(),headers={"Content-Type":"application/json","User-Agent":"LaserDaily/1.0 (public page availability)"})
        with urlopen(req,timeout=12) as r: ident=json.load(r)['id']
        for delay in (3,5,8):
            time.sleep(delay)
            with urlopen(api+'/'+ident,timeout=15) as r: s=json.load(r)
            if s.get('status')=='finished':break
        print("Mainland",url,[
            (p['probe'].get('city'),p['probe'].get('network'),p['result'].get('statusCode'),p['result'].get('status'),p['result'].get('timings',{}).get('total'))
             for p in s.get("results",[]) if p['probe'].get('country')=='CN'])
    except HTTPError as e: print("Monitor",url,e.code,e.read(220).decode("utf-8","replace").replace("\n"," "))
    except Exception as e: print("Monitor",host,str(e)[:100])

with concurrent.futures.ThreadPoolExecutor(4) as pool:
    if datetime.date.today()<datetime.date(2027,2,22):
        check=pool.submit(regional,BASE)
    else:
        check=pool.submit(regional,'https://'+urlsplit(BASE).hostname+'/')
    list(pool.map(http,[BASE, BASE+'figures/cover.jpg',BASE+'applications.json']))
    check.result()
