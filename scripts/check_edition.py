"""Check the public, cookie-free mobile reader from outside the repository."""
import os, subprocess, concurrent.futures
from urllib.request import urlopen, Request
repo=os.environ['GITHUB_REPOSITORY']
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
urls=[f'https://rawcdn.githack.com/{repo}/{head}/docs/index.html',f'https://raw.githack.com/{repo}/main/docs/index.html',f'https://cdn.jsdelivr.net/gh/{repo}@main/docs/index.html']
def check(url):
    try:
        with urlopen(Request(url,headers={'User-Agent':'LaserDaily/1.0 public edition verification','Origin':'https://rawcdn.githack.com'}),timeout=20) as r:
            data=r.read()
            print("Public app",r.status,url,r.headers.get('Content-Type'),len(data),r.headers.get('Access-Control-Allow-Origin'),r.headers.get('Content-Security-Policy'),r.headers.get('Content-Disposition'),'空间激光'.encode() in data)
    except Exception as e: print('Public app',url,str(e)[:160])
with concurrent.futures.ThreadPoolExecutor(5) as p:
    list(p.map(check,urls))

