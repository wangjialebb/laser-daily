"""Publish only the public, self-contained reader. No private keys or repository access tokens."""
from pathlib import Path
import io,json,os,re,zipfile
from html import escape
from urllib.request import Request,urlopen,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs'
API='https://w7s.io/api/v1/deploy'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def build():
    edition=json.loads((DOC/'applications.json').read_text('utf8'))
    page=(DOC/'index.html').read_text('utf8')
    old=edition.get('app')
    edition['app']='https://wangjialebb.w7s.io/laser-daily/'
    if old: page=page.replace(old,edition['app'])
    version=re.sub('[^0-9]','',edition['day']+edition['stamp'])
    # An up-to-date snapshot is in the HTML itself. Never request an external mirror on load.
    page=re.sub(r' const sources=\[.*?\];', " const sources=['./applications.json?v='+Date.now()];",page)
    page=re.sub(r"document.addEventListener\('error',e=>\{const im=e.target;.*?\},true\);", '',page,flags=re.S)
    page=page.replace('https://nbviewer.org/urls/cdn.jsdelivr.net/gh/wangjialebb/laser-daily/briefing.ipynb','./today.jpg?v='+version).replace('图文阅读版','日报长图')
    page=page.replace('prepare();render();refresh();let inactive=0;', 'prepare();render();let inactive=0;')
    page=page.replace("cache:'no-cache'","cache:'no-store'")
    page=page.replace('Object.hasOwn(topics,r.topic)','Object.prototype.hasOwnProperty.call(topics,r.topic)')
    page=page.replace('<head>', '<head>\n<link rel="preload" as="image" href="./figures/cover.jpg">')
    # In old embedded browsers readers can use the same URL even without JavaScript.
    featured=[x for x in edition['items'] if x['kind']!='观测报告'][:9]
    body='<article style="max-width:760px;margin:20px auto"><h1>空间激光研究日报</h1><p>'+escape(edition['day']+'　'+edition['stamp'])+'</p><img style="width:100%" alt="激光测距站示意图" src="figures/cover.jpg">'
    for x in featured:
        body+='<h2 style="margin:24px 0 8px;font-size:19px">'+escape(x['title'])+'</h2><p>'+escape(x['date']+'　'+x['source'])+'</p><p style="line-height:1.8">'+escape(x.get('summary',''))+'</p>'
    body+='</article>'
    page=page.replace('<main id="main"></main>','<main id="main">'+body+'</main>')
    if 'raw.githack.com' in page or 'cdn.jsdelivr.net/gh/wangjialebb' in page or '<main id="main">' not in page or 'function mapPage' not in page:
        raise ValueError('Check the template and update the standalone page build')
    assets=[DOC/'today.jpg',*(DOC/'figures').glob('*.jpg')]
    result=io.BytesIO()
    with zipfile.ZipFile(result,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('dist/index.html',page.encode('utf8'))
        archive.writestr('dist/applications.json',json.dumps(edition,ensure_ascii=False,separators=(',',':')).encode('utf8'))
        for p in assets:
            if p.is_file() and not p.is_symlink():
                archive.write(p,'dist/'+p.relative_to(DOC).as_posix())
    print('Site release',edition['day'],edition['stamp'],len(edition['items']),'articles,',len(assets),'assets,',result.tell(),'compressed bytes')
    return result.getvalue()

def publish(archive):
    env=os.environ
    oidc_url=env['ACTIONS_ID_TOKEN_REQUEST_URL']+'&audience=w7s.io'
    client=build_opener(NoRedirect())
    with client.open(Request(oidc_url,headers={'Authorization':'Bearer '+env['ACTIONS_ID_TOKEN_REQUEST_TOKEN']}),timeout=30) as r:
        identity=json.load(r)['value']
    req=Request(API,data=archive,headers={
        'Authorization':'Bearer '+identity, 'Content-Type':'application/zip',
        'X-GitHub-Repository':env['GITHUB_REPOSITORY'],'X-GitHub-Sha':env['GITHUB_SHA'],
        'X-GitHub-Branch':'main','User-Agent':'LaserDailyWebsite/1.0'})
    try:
        with client.open(req,timeout=270) as res:
            d=json.load(res)
            print('Publish',res.status,d.get('publicDeploymentUrl') or d.get('url') or d.get('deploymentUrl'),d.get('status'))
    except HTTPError as e:
        try:
            msg=json.load(e)
            detail=str(msg.get('error') or msg.get('message') or 'API error')
            detail=re.sub(r'[\w.-]{75,}', '[omitted]',detail.replace(identity,'[omitted]'))
        except Exception:
            detail='No structured error'
        print('Publish error',e.code,detail[:360])
        raise SystemExit(1)
if __name__=='__main__':
    publish(build())
