"""Mobile, script-free Chinese digest for the public Jupyter viewer."""
from pathlib import Path
from html import escape as esc
from datetime import date, timedelta
from urllib.request import Request, urlopen
from collections import defaultdict
from urllib.error import HTTPError
import json, os, re, sys, time, base64

ROOT=Path(__file__).resolve().parents[1]
TOPICS={"SLR":"卫星激光测距","SDLR":"碎片激光测距","LTT":"激光时频传递"}
COLORS={"SLR":"#195d9e","SDLR":"#99501d","LTT":"#00766c"}
KEYWORDS={
    "地月与深空":r"地月|月球|测月|深空|LRO\b|DRO[- ]?A|cislunar|lunar",
    "单程激光与星地钟差":r"单程|one.way|星地钟差|星地时间|星地激光时频|clock offset",
    "精密定轨与轨道检核":r"定轨|轨道验证|轨道检核|orbit determination|orbit validation",
    "碎片跟踪与姿态反演":r"翻滚|碎片|非合作|姿态反演|space debris",
    "白天测距与多基地观测":r"白天|昼间|多基地|双站|分布式|daylight|bi.static|multi.static",
    "ACES、ELT 与引力红移":r"\bACES\b|\bELT\b|引力红移|redshift|T2L2",
    "自由空间链路与光钟比对":r"自由空间|光钟|光频梳|free.space|optical clock",
    "各国测站与系统升级":r"测站|建站|台站|观测站|望远镜|望远镜口径|探测器|station|SLR system",
    "激光测月与月面反射器":r"测月|月面|激光反射器|NGLR|lunar laser ranging",
    "星间测距与编队飞行":r"星间|编队飞行|inter.satellite|formation flying",
    "参考框架与时变重力场":r"地心|重力场|参考架|参考框架|GRACE|ITRF|geocenter",
    "测站校准与大气改正":r"标定|距离偏差|气象|大气|对流层|range bias|calibration|tropospher",
}
NAMES={"NASA 新闻":"美国航天局新闻","ESA":"欧洲空间局","ESA Earth Observation":"欧空局地球观测","ESA Human Spaceflight":"欧空局载人航天","ESA NAVISP":"欧空局导航创新计划","NASA Science":"美国航天局科学任务部","NASA JPL":"美国喷气推进实验室","NASA NTRS":"美国航天局技术报告库","NASA ILRS":"国际激光测距服务组织","EUSPA":"欧盟空间计划署","NIST":"美国国家标准与技术研究院","JAXA":"日本宇宙航空研究开发机构","CSA":"加拿大航天局","EUROLAS SLR-Mail":"欧洲激光测距数据中心 · 通报","EUROLAS SLR-Report":"欧洲激光测距数据中心 · 报告"}
def href(r):
    return esc(r["url"],quote=True) if r["url"].startswith("https://") else "#"
def label(r):
    return esc(r["title"])
def badge(text,color="#1d547e"):
    return f'<span style="display:inline-block;color:{color};font-size:14px;font-weight:600">{esc(text)}</span>'
def details(name,body):
    return '<details style="padding:9px 0;border-bottom:1px solid #dce5ed"><summary style="font-size:16px;cursor:pointer;color:#174b78;font-weight:600">'+esc(name)+'</summary>'+body+'</details>'
def note(s):
    return '<p style="line-height:1.7;color:#4b6176;font-size:15px;margin:6px 0 12px">'+esc(s)+'</p>'
def record(x,short=False):
    url=href(x)
    date_label=esc(x["date"])
    if short:
        return f'<div style="margin:11px 0;line-height:1.55;overflow-wrap:anywhere"><span style="color:#566980;font-size:14px">{date_label}　</span><a href="{url}" style="font-size:16px">{label(x)}</a></div>'
    topic=x["topic"]
    chips=badge(TOPICS[topic],COLORS[topic])+"　"+esc(x["kind"])+"　"+date_label
    orgs=x.get("institutions",[])
    source=x["source"]
    if orgs and orgs[0] not in source: source=orgs[0]+" · "+source
    evidence=x["evidence"] if x["evidence"]!="自动收录" else x.get("status_zh","自动收录")
    if evidence and evidence not in source: source+=" · "+evidence
    summary=x.get("summary") or ""
    brief=f'<div style="margin:6px 0;font-size:16px;line-height:1.75;color:#233e55">{esc(summary)}</div>' if summary else ''
    info=[]
    if x["original"]!=x["title"]:info.append(x["original"])
    if x.get("authors"): info.append(x["authors"][:240]+("…" if len(x["authors"])>240 else ""))
    if len(orgs)>1: info.append("、".join(orgs))
    if x.get("doi"):info.append("DOI "+x["doi"])
    more=details("原题与出处","".join(note(s) for s in info)) if info else ""
    return (f'<div style="margin:4px 0 12px;padding:11px 0;overflow-wrap:anywhere;border-bottom:1px solid #dce5ed">'
            f'<div style="font-size:14px;color:#4e6579">{chips}</div>'
            f'<div style="font-size:19px;line-height:1.48;font-weight:650;margin:7px 0"><a style="color:#12395b" href="{url}">{label(x)}</a></div>'
            f'{brief}<div style="font-size:14px;line-height:1.65;color:#51677c">{esc(source)}　<a href="{url}">阅读原文</a></div>{more}</div>')
def compact(rows):
    entries=[]
    for r in rows:
        if r["kind"]=="观测报告":
            entries.append(record(r,True))
            continue
        origin=esc(r["source"])
        summary=esc(r.get("summary",""))
        hint=r.get("status_zh") or r["evidence"]
        entries.append(f'<details style="padding:8px 0;line-height:1.6;border-bottom:1px solid #e0e8ef"><summary style="cursor:pointer;color:#143d65;font-size:16px"><small>{r["date"]}　</small>{label(r)}</summary><div style="padding:6px 0;overflow-wrap:anywhere">{summary}<br><small>{origin} · {esc(hint)}</small>　<a href="{href(r)}">阅读原文</a></div></details>')
    return "".join(entries)
def jpeg(file):
    return "data:image/jpeg;base64,"+base64.b64encode(file.read_bytes()).decode("ascii")

def photo_record(r):
    pic=r["picture"]
    src=jpeg(ROOT/"docs"/pic["preview"])
    cap=esc(pic["caption"])
    paper=esc(pic["source"],quote=True)
    full=esc(pic["image"],quote=True)
    by=esc(pic["credit"])
    terms=' · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>' if pic["license"]=="CC BY 4.0" else ""
    return (f'<div style="margin:13px 0 17px"><a href="{full}"><img style="display:block;width:100%;max-height:640px;object-fit:contain;height:auto;border-radius:9px" src="{src}" alt="{cap}"></a>'
            f'<div style="font-size:13px;color:#49637b;line-height:1.55;margin:7px 0 0">{cap}<a href="{paper}">{by}</a>{terms}</div>{record(r)}</div>')
def fold(name,rows,full=False):
    if not rows:return ""
    return details(f"{name}（{len(rows)}）","".join(record(r) for r in rows) if full else compact(rows))
def jumps(choices):
    return '<div style="margin:10px 0;line-height:2.15">'+"　".join(f'<a style="font-size:16px;font-weight:600;color:#155c97" href="#{k}">{v}</a>' for k,v in choices)+'</div>'

def build():
    html=(ROOT/"docs/index.html").read_text(encoding="utf-8")
    data=json.loads(html.split('type="application/json">',1)[1].split("</script>",1)[0])
    rows,day=data["items"],data["day"]
    dt=date.fromisoformat(day)
    research=[x for x in rows if x["kind"]!="观测报告"]
    reports=[x for x in rows if x["kind"]=="观测报告"]
    today=[x for x in research if x["date"]==day]
    added=[x for x in research if x["date"]<day and x["added"]==day]
    current=[x for x in reports if x["date"]==day]
    def last(days):
        since=str(dt-timedelta(days=days-1))
        return [x for x in research if x["date"]>=since]
    week,month=last(7),last(30)
    cells=[]
    def cell(key,body):
        cells.append({"cell_type":"markdown","id":key,"metadata":{},"source":body.splitlines(keepends=True)})
    def section(key,name,body):
        if not body:return
        cell(key,f'<div id="{key}" style="max-width:820px;margin:auto"><h2 style="font-size:21px;margin:16px 0 8px;color:#153853">{esc(name)}</h2>{body}<div style="text-align:right;font-size:14px;margin-top:12px"><a href="#issue">返回目录</a></div></div>')
    stamp=esc(data["stamp"])
    pics=[x for x in research if x.get("picture")]
    cover=ROOT/"docs/figures/cover.jpg"
    if not cover.exists():cover=ROOT/"docs/observatory.jpg"
    nav=jumps([("today","今天"),("photos","图说研究"),("topics","三大方向"),("dates","往期"),("orgs","机构"),("keywords","专题")])
    nav+=jumps([("news","新闻"),("papers","论文"),("tests","实验"),("missions","项目"),("reports","观测"),("picks","回顾"),("archive","索引")])
    counts={k:sum(x["topic"]==k for x in research) for k in TOPICS}
    numbers='<div style="display:flex;justify-content:space-between;margin:14px 0 6px;text-align:center">'+"".join(
        f'<a style="color:{COLORS[k]};text-decoration:none;width:33%;font-size:14px" href="#dir{k}"><strong style="font-size:23px">{counts[k]}</strong><br>{v}</a>' for k,v in TOPICS.items())+'</div>'
    cell("issue",f'<div id="issue" style="max-width:820px;margin:auto"><div style="background:#081931;color:#fff;border-radius:12px;overflow:hidden">'
         f'<div style="padding:15px 17px 10px"><div style="color:#9ddad9;letter-spacing:1px;font-size:14px">{day}　{stamp}</div>'
         f'<div style="font-size:27px;font-weight:700;color:white;line-height:1.5;letter-spacing:1px">空间激光研究日报</div></div>'
         f'<img alt="空间激光研究日报封面 · 夜间激光测距站示意图" style="display:block;width:100%;height:auto;margin:0" src="{jpeg(cover)}"></div>'
         f'<div style="font-size:12px;color:#5a6b7b;text-align:right;margin-top:4px">封面为 AI 生成的测距站示意图</div>'
         f'{numbers}<div style="text-align:center;color:#546c7f;font-size:14px;margin-bottom:10px">近一年收录 {len(research)} 条研究动态，另有 {len(reports)} 份例行报告</div>'
         f'<div style="border-top:1px solid #d8e4ef;border-bottom:1px solid #d8e4ef;text-align:center">{nav}</div></div>')
    body=note(f'今日发布 {len(today)} 条 · 今日补录 {len(added)} 条 · 近 7 日发布 {len(week)} 条')
    if today:body+="".join(record(x) for x in today)
    else:body+=note("截至本次检索，尚未收录当天发布的研究动态。")
    if current:body+='<a href="#reports">另有当日例行观测报告 '+str(len(current))+' 份</a>'
    if added:body+=fold("今天补录的往期资料",added,True)
    recent=[x for x in week if x["date"]!=day]
    if recent:
        body+=fold("本周其他动态" if today else "近 7 日研究动态",recent,True)
    section("today","今日速览",body)
    if pics:
        ranked={n:i for i,n in enumerate(["omni","debris","free-space","lageos","topex","aces","time","station","goce","orbits"])}
        pics.sort(key=lambda r:ranked.get(r["picture"]["name"],100))
        cards=[]
        for k in TOPICS:
            pool=[x for x in pics if x["topic"]==k]
            if pool:cards.append(pool[(dt-date(2026,12,20)).days%len(pool)])
        other=[x for x in pics if x not in cards]
        text=note("点图可查阅大图。配图来自论文或航天机构，已等比缩放和压缩。")
        text+="".join(photo_record(r) for r in cards)
        if other:text+=details(f"更多研究配图（{len(other)}）","".join(photo_record(r) for r in other))
        section("photos","图说研究",text)
    topic_body=""
    for k,v in TOPICS.items():
        group=[r for r in research if r["topic"]==k]
        if not group:continue
        topic_body+='<h3 id="dir'+k+'" style="color:'+COLORS[k]+';font-size:19px">'+v+' · '+str(len(group))+' 条</h3>'
        topic_body+="".join(record(g) for g in group[:2])+fold("更多"+v+"进展",group[2:])
    section("topics","三个方向的最新进展",topic_body)
    picks=[]
    for k in TOPICS:
        pool=sorted((x for x in research if x["topic"]==k and x["date"]<str(dt-timedelta(days=30)) and x["added"]!=day and x.get("summary") and x["evidence"]!="自动收录"),key=lambda x:x["date"])
        if pool: picks.append(pool[dt.toordinal()%len(pool)])
    if picks: section("picks","每日回顾",note("三个方向每天各回顾一条往期研究。下列日期为原文发布日期。")+"".join(record(x) for x in picks))
    for key,label_text,heading in [("news","新闻","近期新闻"),("papers","论文","近期论文"),("tests","实验","近期实验进展"),("missions","项目","近期项目进展")]:
        subset=[x for x in research if label_text in x["cats"]]
        content="".join(record(x) for x in subset[:3])
        content+=fold("查看更多"+label_text,subset[3:])
        section(key,heading,content or note("暂无记录。"))
    section("reports","例行观测报告",note("日期为报告发布日。观测时段、测站和残差统计见原文。")+"".join(record(x) for x in (current or reports[:1]))+fold("往期观测报告",reports[len(current) or 1:]))
    dates=fold("近 7 日",week,True)+fold("近 30 日",month)
    bymonth=defaultdict(list)
    for r in research:bymonth[r["date"][:7]].append(r)
    dates+="".join(fold(k.replace("-"," 年 ")+" 月",group,True) for k,group in bymonth.items())
    section("dates","按发布日期回看",dates)
    orgs=defaultdict(list)
    for row in research:
        for name in row.get("institutions",[]):orgs[name].append(row)
    section("orgs","按机构浏览",note(f"共 {len(orgs)} 家机构与测站。联合研究可在多个单位下查到，按条目数排序。")+"".join(fold(name,orgs[name]) for name in sorted(orgs,key=lambda n:(-len(orgs[n]),n))))
    kwbody=""
    for name,pattern in KEYWORDS.items():
        matches=[r for r in research if re.search(pattern," ".join([r["title"],r["original"],r["summary"],*r["tags"]]),re.I)]
        kwbody+=fold(name,matches)
    section("keywords","研究专题",kwbody)
    annual=note(f"共 {len(research)} 条研究动态、{len(reports)} 份例行观测报告。跨栏展示的同一条资料只统计一次。")
    annual+="".join(fold(v,[x for x in research if x["topic"]==k]) for k,v in TOPICS.items())
    pending=data["pending"]
    status=note(data["quality"])
    if pending:status+=note("待更新来源包括 "+"、".join(NAMES.get(n,n) for n in pending)+"。")
    status+=note("、".join(NAMES.get(n,n) for n in data["sources"]))
    status+=note("按北京时间早晚检索。以来源发布日期为准，采用会议日期、卷期日期或实验日期时单独注明。中文机译仅供速读，关键数值请核对原文。只识别到研究主题时标为“主题索引”。")
    section("archive","近一年索引",annual+details("数据来源与更新时间",status))
    notebook={"cells":cells,"metadata":{"title":"空间激光研究日报"},"nbformat":4,"nbformat_minor":5}
    (ROOT/"daily.ipynb").write_text(json.dumps(notebook,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
    for output in ("zh.ipynb","illustrated.ipynb"):
        (ROOT/output).write_bytes((ROOT/"daily.ipynb").read_bytes())
    print(day,len(rows),"records",len(orgs),"institutions",len(cells),"sections",len(pics),"credited photos",counts)

def check_one(url,expected):
    from urllib.error import HTTPError
    try:
        req=Request(url,headers={"User-Agent":"LaserDaily/1.0 (public edition verification)"})
        with urlopen(req,timeout=30) as response:
            body=response.read().decode("utf-8","replace")
            print("Public reader",response.status,response.geturl(),response.headers.get_content_type())
            valid = all(t in body for t in ["空间激光研究日报","近期新闻","近期实验进展","近期项目进展","每日回顾","近一年索引","按机构浏览","研究专题","图说研究","data:image/jpeg;base64,",expected])
            import re
            print("Read-only digest",valid,"images",body.count("data:image/jpeg;base64,"), "source links",body.count("阅读原文"),"folds",body.count("<details"),"navigation",'id="orgs"' in body,"in-page link",'href="#orgs"' in body,"date",re.findall(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}.{1,6}:[0-9]{2} 北京时间",body)[:1])
            return valid and body.count("data:image/jpeg;base64,")>=2
    except HTTPError as e:
        import re
        problem = re.findall(r'<(?:h1|p)[^>]*>([^<]+)',e.read(40000).decode('utf-8','replace'))
        print("Public reader",url,e.code, " ".join(problem)[:180])
    except Exception as e:
        print("Public reader unavailable:",str(e)[:180])

def check():
    repo=os.environ["GITHUB_REPOSITORY"]
    expected=re.search(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}　[0-9]{2}:[0-9]{2} 北京时间",(ROOT/"daily.ipynb").read_text("utf-8"))[0]
    # Wait for the new revision to be visible before asking the public viewer to cache it.
    def fetch_stamp(path):
        try:
            req=Request("https://cdn.jsdelivr.net"+path,headers={"User-Agent":"LaserDaily/1.0 (public notebook check)"})
            with urlopen(req,timeout=14) as response:
                msg=response.read(16000).decode("utf-8","replace")
                stamp=re.search(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}　[0-9]{2}:[0-9]{2} 北京时间",msg)
                print("CDN edition",path,stamp[0] if stamp else "missing",response.headers.get("X-JSD-Version"))
                return expected in msg
        except Exception as e:
            print("CDN edition",path,str(e)[:180])
            return False
    def update(path):
        url="https://nbviewer.org/urls/cdn.jsdelivr.net"+path
        ready=fetch_stamp(path)
        # The viewer and publisher may use different cache locations.
        if not ready or not check_one(url,expected):
            try:
                req=Request("https://purge.jsdelivr.net"+path,headers={"User-Agent":"LaserDaily/1.0 (public notebook cache update)"})
                with urlopen(req,timeout=12) as response:
                    result=json.loads(response.read())
                    print("Notebook cache refresh",response.status,path,result.get("status"),result.get("paths",{}).get(path,{}).get("throttled"))
            except Exception as e:
                print("Cache update deferred",path,str(e)[:100])
            time.sleep(20)
            ready=fetch_stamp(path)
        if ready:
            check_one(url+"?flush_cache=true",expected)
        live=check_one(url,expected)
        if not live and ready:
            check_one(url+"?flush_cache=true&edition="+expected[:10].replace("-","")+expected[11:16].replace(":",""),expected)
        print("Public reader current",path,live)
        return live
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(update,["/gh/"+repo+"/"+f for f in ("illustrated.ipynb","daily.ipynb","zh.ipynb")]))
    if not any(results):
        print("::warning::阅读页尚未同步本次更新，已保留最新存档")

if __name__=="__main__":
    check() if "--check" in sys.argv else build()

