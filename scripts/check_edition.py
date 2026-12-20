"""Anonymous checks of the release and its rolling data feed."""
import os, subprocess, concurrent.futures, json
from pathlib import Path
from urllib.request import urlopen, Request
repo=os.environ['GITHUB_REPOSITORY']
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
app=Path("app.txt").read_text().strip()
cdn=f'https://cdn.jsdelivr.net/gh/{repo}@main/docs/applications.json'
urls=[app,app.replace('index.html','figures/cover.jpg'),app.replace('index.html','figures/art-i1.jpg'),f'https://rawcdn.githack.com/{repo}/{head}/docs/index.html',f'https://raw.githack.com/{repo}/main/docs/applications.json',cdn,f'https://raw.githubusercontent.com/{repo}/main/docs/applications.json']
def check(url):
    try:
        with urlopen(Request(url,headers={'User-Agent':'LaserDaily/1.0 public edition verification','Origin':'https://rawcdn.githack.com'}),timeout=20) as r:
            data=r.read()
            mime=r.headers.get_content_type()
            status=''
            if url.endswith('json'):
                edition=json.loads(data)
                status=f"{edition['day']} {edition['stamp']} {len(edition['items'])} articles"
            if url.endswith('html'):
                status=f"interactive={b'function mapPage' in data and b'function story' in data} CSP={r.headers.get('Content-Security-Policy')}"
            print("Public app",r.status,url,mime,len(data),r.headers.get('Access-Control-Allow-Origin'),status)
            if url.endswith('applications.json'):
                ext=[x for x in edition['items'] if x['topic'] in ('HEL','LIDAR','OPTICAL')]
                print('Views: application articles',len(ext),'with links, figures and SLR notes',sum(bool(x.get('url') and x.get('connection') and x.get('picture',{}).get('preview')) for x in ext))
    except Exception as e: print('Public app',url,str(e)[:160])
try:
    with urlopen(cdn.replace('cdn.jsdelivr.net','purge.jsdelivr.net'),timeout=10) as r: print("Refresh feed",r.status)
except OSError: pass
try:
    with urlopen(cdn.replace("applications.json","latest.json").replace("cdn.jsdelivr.net","purge.jsdelivr.net"),timeout=8) as r: pass
except OSError: pass
with concurrent.futures.ThreadPoolExecutor(5) as p: list(p.map(check,urls))

