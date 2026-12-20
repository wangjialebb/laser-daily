"""Standalone, script-free mobile issues. Serve pre-rendered pages to low-bandwidth phones."""
from pathlib import Path
from datetime import date,timedelta
from html import escape as e
from urllib.request import Request, urlopen
from collections import Counter,defaultdict
import base64, json, sys, re, time, concurrent.futures
from reading import TOPICS, ROOT, DOCS, CC, reference, web

BASE='https://nbviewer.org/github/wangjialebb/laser-daily/blob/main/'
JOURNAL=BASE+'mobile/home.ipynb'
FILES={'SLR':'slr','SDLR':'debris','LTT':'time','LIDAR':'lidar','OPTICAL':'optical','HEL':'energy','OBS':'observations'}
NAMES={**TOPICS,'OBS':'例行观测报告'}
SHORT={'SLR':'卫星测距','SDLR':'碎片测距','LTT':'时频传递','LIDAR':'激光雷达','OPTICAL':'光通信与跟踪','HEL':'高能激光','OBS':'例行观测报告'}
PATHS=['mobile/home.ipynb']+['mobile/'+f+'.ipynb' for f in FILES.values()]
INK='#102e45'
TEAL='#006861'
DIM='#586c76'
LINE='#dde4df'
WARM='#95581e'
def group(r):
    return 'OBS' if r['kind']=='观测报告' else r['topic']
def link(g,x=None):
    out=BASE+"mobile/"+FILES[g]+".ipynb"
    return out+("#p"+x['id'] if x else "")
def wrap(content,attr=''):
    return f'<div {attr} style="max-width:720px;margin:0 auto;font-family:-apple-system,BlinkMacSystemFont,PingFang SC,Microsoft YaHei,sans-serif;font-size:16px;line-height:1.75;color:{INK};overflow-wrap:anywhere">{content}</div>'
def note(txt):
    return f'<div style="font-size:13px;line-height:1.65;margin:7px 0;color:{DIM}">{txt}</div>'
def jump(url,name):
    return f'<a href="{e(url)}" style="color:{TEAL};font-weight:600;text-decoration:underline">{e(name)}</a>'
def fold(label,body):
    return f'<details style="margin:8px 0 0;border-top:1px solid {LINE};padding:10px 0"><summary style="cursor:pointer;color:{TEAL};font-size:15px;font-weight:600">{e(label)}</summary>{body}</details>' if body else ''
def heading(label,count=''):
    return f'<div style="border-top:2px solid {INK};padding-top:12px;margin:24px 0 11px;font-size:21px;font-weight:700">{e(label)}　<span style="font-size:13px;color:{TEAL}">{e(str(count))}</span></div>'
def mark(d):
    return d['day']+"　"+d['stamp']
def hero(d,label,subtitle,home=False):
    head=f'<div style="background:{INK};color:white;border-radius:7px;overflow:hidden"><div style="padding:17px 17px 14px"><div style="font-size:13px;letter-spacing:.4px;color:#b7e6de">{e(mark(d))}</div><div style="font-size:25px;font-weight:bold;margin:3px 0">{e(label)}</div><div style="font-size:14px;color:#f2f5f6">{e(subtitle)}</div></div>'
    if home:
        cover=image_uri("figures/cover.jpg")
        if cover:head+=f'<img src="{cover}" style="display:block;width:100%;height:auto" alt="测距站夜景，AI 示意图">'
    return head+'</div>'
def image_uri(preview):
    if preview.startswith('data:image/svg+xml;base64,'):return preview
    if not re.fullmatch(r'figures/[a-z0-9-]+\.jpg',preview):return ''
    f=ROOT/'_mobile_thumbs'/Path(preview).name
    if not f.exists():f=DOCS/preview
    return 'data:image/jpeg;base64,'+base64.b64encode(f.read_bytes()).decode() if f.is_file() else ''
def picture(p):
    img=image_uri(p.get('preview',''))
    if not img:return ''
    cap=e(p.get('caption',''))
    kind=dict(chart='数据图',art='AI 插画，仅作示意',source='来源配图',timeline='发布时间线').get(p['kind'],'配图')
    credit=reference(p.get('source'),p.get('credit','')) if p['kind']!='art' else ''
    lic=p.get('license','')
    if lic:credit+=' · '+reference(p.get('licenseUrl') or (CC if lic=='CC BY 4.0' else ''),lic)
    if p.get('image'):credit+=' · '+reference(p['image'],'原图')
    return f'<div style="margin:12px auto"><img style="display:block;width:100%;height:auto;max-height:380px;object-fit:contain;border-radius:4px" alt="{cap}" src="{img}">'+note(f'{kind}　{cap}'+('<br>'+credit if credit else ''))+'</div>'
def title(x):
    return x.get("metrics",{}).get("label",x['title']) if group(x)=='OBS' else x['title']
def citation(x):
    return '　'.join(e(str(s)) for s in (x.get('authors'),"、".join(x.get('institutions',[])),x.get('doi')) if s)
def entry(x,d,opened=False):
    g=group(x)
    status='当日发布' if x['date']==d['day'] else '当日补录' if x.get('added')==d['day'] else ''
    top=f'<span style="color:{TEAL};font-size:13px">{x["date"]}　{e(SHORT[g])} · {e(x["kind"])}</span>'
    if status:top+=f' <span style="color:{WARM};font-size:12px">{status}</span>'
    summary=e(x.get('summary') or '已收录题名与来源，研究细节请查阅原文。')
    detail=picture(x['picture'])+f'<p style="font-size:16px;line-height:1.85;color:{INK};margin:8px 0">{summary}</p>'
    if x.get('extraPicture'):detail+=picture(x['extraPicture'])
    if x.get('connection'):detail+=f'<div style="margin:12px 0;padding:10px 12px;border-left:3px solid {TEAL};background:#eff5f1;font-size:15px"><b>与 SLR 的关系</b><br>{e(x["connection"])}</div>'
    detail+=note(e(x['source'])+' · '+e(x.get('status_zh') or x.get('evidence') or x['kind']))
    orig=x.get('original','')
    full=note(e(orig)) if orig and orig!=x['title'] else ''
    if citation(x):full+=note(citation(x))
    detail+=fold('原题与出处',full)+f'<div style="margin:10px 0">{jump(x["url"],"阅读原文 ↗")}　 {jump("#start","回到目录 ↑")}</div>'
    return f'<details id="p{x["id"]}" {"open" if opened else ""} style="border-bottom:1px solid {LINE};padding:12px 0 15px"><summary style="cursor:pointer;line-height:1.65">{top}<br><strong style="color:{INK};font-size:18px">{e(title(x))}</strong></summary>{detail}</details>'
def index(rows,local=False):
    return ''.join(f'<div style="margin:10px 0;line-height:1.65"><small>{x["date"]}</small>　{jump("#p"+x["id"] if local else link(group(x),x),title(x))}</div>' for x in rows)
def directory(rows,topic=""):
    counts=Counter(map(group,rows))
    links=[]
    for g in FILES:
        if g==topic or not counts[g]:continue
        label=f'{SHORT[g]} · {counts[g]}'
        links.append(f'<a style="display:inline-block;padding:8px 11px;margin:3px 5px 3px 0;background:#e8f1ed;border-radius:5px;color:#075e59;font-weight:600;font-size:14px;text-decoration:none" href="{link(g)}">{label}</a>')
    return '<div style="margin:12px 0">'+''.join(links)+'</div>'
def write(name,pages):
    f=ROOT/name
    f.parent.mkdir(exist_ok=True)
    cells=[]
    for n,raw in enumerate(pages):
        if not raw:continue
        body=wrap(raw,'id="start"' if n==0 else '').replace('\n',' ').replace('\r',' ')
        cells.append(dict(cell_type="markdown",id=f"edition-{n}",metadata={},source=[body]))
    obj=dict(cells=cells,metadata={"title":"空间激光研究日报"},nbformat=4,nbformat_minor=5)
    f.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Mobile built',name,len(cells),f.stat().st_size)
def build():
    d=json.loads((DOCS/'applications.json').read_text('utf-8'))
    rows=d['items']
    latest=[x for x in rows if group(x)!='OBS']
    published=[x for x in latest if x['date']==d['day']]
    extra=[x for x in latest if x.get('added')==d['day'] and x not in published]
    week=[x for x in latest if (date.fromisoformat(d['day'])-date.fromisoformat(x['date'])).days<7]
    leading=[]
    def add(x):
        if x and x not in leading:leading.append(x)
    for x in published[:6]:add(x)
    for g in FILES:
        if g!='OBS':add(next((x for x in latest if group(x)==g),None))
    for x in extra[:3]+week[:4]:
        if len(leading)<10:add(x)
    leading.sort(key=lambda x:x['date'],reverse=True)
    sub=f'当日发布 {len(published)}　·　当日补录 {len(extra)}　·　近七天 {len(week)}'
    top=hero(d,'空间激光研究日报',sub,True)+note("封面为 AI 示意图。日期按资料来源标注，补录与新发表分开统计。")
    top+=directory(rows)
    top+=f'<p style="font-size:15px;margin:10px 0">{jump("#latest","最新选读")}　{jump("#reports","观测快报")}　{jump("#archive","全年索引")}</p>'
    if not published:top+=note('今天暂未收录新发表的研究，以下展示各方向近期进展。')
    intro=top
    top+=fold("当日发布 · "+str(len(published)),index(published))+fold("当日补录 · "+str(len(extra)),index(extra))+fold("近七天 · "+str(len(week)),index(week))
    top+='<div id="latest">'+heading('近期选读',f'{len(leading)} 篇')+note("点开标题即可看配图和中文解读。")+'</div>'
    pages=[top]+[entry(x,d,i<2) for i,x in enumerate(leading)]
    reports=[x for x in rows if group(x)=='OBS']
    pages+=['<div id="reports">'+heading("观测快报")+''.join(entry(x,d) for x in reports[:2])+jump(link('OBS'),'全部观测报告 →')+'</div>']
    directory_html='<div id="archive">'+heading("全年索引",f'共 {len(rows)} 条')+directory(rows)
    directory_html+=fold("按资料类型","".join(fold(k,index([x for x in latest if k in x["cats"]])) for k in ('新闻','论文','实验','项目')))
    months=defaultdict(list)
    for x in latest:months[x['date'][:7]].append(x)
    directory_html+=fold("按月份","".join(fold(k+'　·　'+str(len(seq))+' 条',index(seq)) for k,seq in months.items()))
    sites=[]
    for s in d['stations']:
        matches=[x for x in rows if x['id'] in s['ids']]
        if matches:sites.append(fold(s['name']+' · '+str(len(matches))+' 条',note(e(s['region'])+'　'+e(s['code']))+index(matches)))
    directory_html+=fold("按测站",''.join(sites))
    directory_html+=note(jump(BASE+'briefing.ipynb','完整图文档案与机构索引 ↗')+'　'+jump('#start','返回页首 ↑'))
    directory_html+=note(e(d['quality'])+'。北京时间每日 07:17、22:37 左右采集，公开页面可能稍有缓存。')
    if d.get('pending'):directory_html+=note('暂未同步　'+e('、'.join(d['pending'])))
    pages.append(directory_html+'</div>')
    write('today.ipynb',pages)
    # Keep the entry page light. Detailed year indices remain in the complete edition.
    pages[0]=intro
    pages[0]+=fold('当天新发表',index(published[:20]))+fold('本周新发表',index(week[:20]))
    pages[0]+='<div id="latest">'+heading('近期选读',f'{len(leading)} 篇')+note('点开标题即可看配图和中文解读。')+'</div>'
    pages[-1]='<div id="archive">'+heading('全年索引',f'共 {len(rows)} 条')+directory(rows)+note("选择方向后可按月份阅读。")+note(jump(BASE+'briefing.ipynb','完整图文档案与机构索引 ↗')+'　'+jump('#start','返回页首 ↑'))+note('北京时间每日 07:17、22:37 左右采集，页面缓存可能稍有延迟。')+'</div>'
    write(PATHS[0],pages)
    for g,name in FILES.items():
        selection=[x for x in rows if group(x)==g]
        titlebar=hero(d,NAMES[g],f'空间激光研究日报 · 近一年 {len(selection)} 条')
        titlebar+=f'<p style="margin:10px 0">{jump(JOURNAL,"← 返回日报")}　{jump("#other","其他方向")}</p>'
        titlebar+=note("按发布日期排列。点开标题阅读，图片随本页加载。")
        by_month=defaultdict(list)
        for x in selection:by_month[x["date"][:7]].append(x)
        titlebar+=fold('月份目录', '　'.join(jump('#m'+k,f"{k} ({len(seq)})") for k,seq in by_month.items()))
        pages=[titlebar]
        for k,seq in by_month.items():
            pages.append('<div id="m'+k+'">'+heading(k.replace('-',' 年 ')+' 月',str(len(seq))+' 条')+'</div>'+''.join(entry(x,d,x==selection[0]) for x in seq))
        pages.append('<div id="other">'+directory(rows,g)+jump(JOURNAL,'返回日报')+'</div>')
        write("mobile/"+name+".ipynb",pages)
if __name__=='__main__':
    build()
