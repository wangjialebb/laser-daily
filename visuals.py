"""Connect original images, report charts, and editorial illustrations to permanent entries."""
from pathlib import Path
from collections import Counter
import base64, json, hashlib, re
from graphics import chart_svg, timeline_svg
from report_extract import extract

ROOT=Path(__file__).resolve().parent
def load(name):
    return json.loads((ROOT/(name+'.json')).read_text('utf-8'))

def enrich_reports(data,get):
    seen={x["key"] for x in load("reports_data")}
    for x in data["items"]:
        if x['kind']=='观测报告' and x['url'] not in seen and not x.get('chart'):
            try:
                chart=extract(x,get)
                if chart: x['chart']=chart
            except Exception as e:
                print("Report table not recognized",x['url'],str(e)[:60])

def vector(svg,kind,caption,credit,source):
    return dict(kind=kind,caption=caption,credit=credit,source=source,license='',image='',
        preview='data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode())

def decorate(records,data):
    def key(url):
        return url.casefold().removeprefix("https://doi.org/").rstrip("/")
    figs={key(f["key"]):f for f in load('figures')}
    for row in data["items"]:
        if row.get("open_figure"):
            figs.setdefault(key(row['url']),row["open_figure"])
    art={f["key"]:f for f in load('artwork')}
    charts={r['key']:r for r in load("comparisons")+load("reports_data")}
    charts.update({r['url']:r['chart'] for r in data['items'] if r.get('chart')})
    for x in records:
        u=x['url']
        x["id"]=hashlib.sha256(u.encode()).hexdigest()[:12]
        choices=[]
        def include(meta,kind):
            if meta is None: return
            preview='figures/'+meta['name']+'.jpg'
            if (ROOT/'docs'/preview).is_file():
                choices.append({**dict(credit="AI 主题插画，仅作示意",license="",source="",image=""),**meta,"kind":kind,"preview":preview})
        include(figs.get(key(u)) or figs.get(key(x['doi'])), 'source')
        if u in charts:
            a=charts[u]
            x["metrics"]=dict(label=a['label'],unit=a['unit'],values=a['values'])
            choices.append(vector(chart_svg(a),'chart',a['note'],'据原文数据绘制',u))
        if not choices: include(art.get(u),'art')
        if not choices:
            choices.append(vector(timeline_svg(x,records),'timeline','按同方向资料的公开日期排列，突出显示本篇。','本站研究时间线',u))
        x['picture']=choices[0]
        if len(choices)>1: x['extraPicture']=choices[1]
    print("Views: articles",len(records),dict(Counter(x['picture']['kind'] for x in records)),
          "extra charts",sum("extraPicture" in x for x in records),
          "distinct pictures",len({x['picture']['preview'] for x in records}))
    print("Views: timeline entries",[x['title'][:18] for x in records if x['picture']['kind']=='timeline'][:20])
    # Only suggest a link if both entries share a specific observation technique.
    motifs=[r'IZN-1|Izaña|伊萨尼亚',r'丽江|高美古',r'空间碎片|非合作目标',r'单光子|光子计数',r'超导|SNSPD',
            r'时间标定|计时|时间偏差|系统延迟',r'湍流|大气闪烁|自适应光学',r'白天|日间|昼夜|太阳背景',
            r'激光测高|地形|高程',r'夜间|背景光|弱回波',r'光学跟踪|目标捕获|视轴|指向']
    base=[r for r in records if r['topic'] in ('SLR','SDLR','LTT') and r['kind']!='观测报告']
    def links(x):
        words=' '.join([x['title'],x['summary'],x.get('connection',''),*x['tags']])
        return {i for i,m in enumerate(motifs) if re.search(m,words,re.I)}
    related=[(r,links(r)) for r in base]
    for x in records:
        if not x.get('connection') or x['topic']=='HEL': continue
        tags=links(x)
        score,ident=max(((sum((len(motifs)-i) for i in tags & terms),r['id']) for r,terms in related),default=(0,None))
        if score:x['companion']=ident
    stations=load("stations")
    for st in stations:
        st["ids"]=[x['id'] for x in records if x['url'] in st['keys']]

    return stations


def discover_new(data,get):
    """Try a publisher's open-access article once, retaining manual artwork."""
    from auto_illustrate import discover
    manual={i['key'].lower().removeprefix('https://doi.org/') for i in load('figures')+load('artwork')}
    for x in data['items']:
        if x.get('open_figure') or x.get('figure_checked') or x.get('kind')=='观测报告':
            continue
        if manual.intersection([x['url'].lower().removeprefix('https://doi.org/'),x.get('doi','').lower()]):
            continue
        try:
            found=discover(x,get)
            if found:
                x['open_figure']=found
            x['figure_checked']=True
        except Exception as error:
            print('Publisher figure unavailable',x['url'],str(error)[:70])

