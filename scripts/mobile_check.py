"""Check public reader availability and document MIME, without browser cookies."""
import json,time,concurrent.futures,os
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from pathlib import Path
from urllib.parse import urlparse
repo=os.environ["GITHUB_REPOSITORY"]
app=Path("app.txt").read_text().strip()
mirrors=['cdn.jsdmirror.com','cdn.jsdmirror.cn','cdn.osyb.cn','cdn.jsdelivr.net']
def http(url):
    try:
        with urlopen(Request(url,headers={"User-Agent":"LaserDaily/1.0 (public edition availability)"}),timeout=18) as r:
            data=r.read(12500000)
            print("Direct",r.status,url,r.headers.get_content_type(),r.headers.get("content-disposition",""),r.headers.get('cache-control',''),len(data),'hasDigest',('空间激光'.encode() in data or data.startswith(b'%PDF-')),'interactive',b'function mapPage' in data)
    except Exception as e: print("Direct",url,str(e)[:90])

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
urls=[app,f"https://raw.githack.com/{repo}/main/docs/index.html",
      f"https://nbviewer.org/urls/cdn.jsdelivr.net/gh/{repo}/briefing.ipynb",
      f"https://nbviewer.org/github/{repo}/blob/main/briefing.ipynb"]
for m in mirrors:
    urls.extend(f"https://{m}/gh/{repo}@main/docs/{name}" for name in ["index.html","figures/cover.jpg"])
with concurrent.futures.ThreadPoolExecutor(6) as pool:
    jobs=[pool.submit(regional,h) for h in dict.fromkeys(urlparse(x).hostname for x in urls)]
    list(pool.map(http,urls))
