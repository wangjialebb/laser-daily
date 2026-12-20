"""Mobile, script-free Chinese digest for the public Jupyter viewer."""
from pathlib import Path
from html import escape as esc
from datetime import date, timedelta
from urllib.request import Request, urlopen
from collections import defaultdict
from urllib.error import HTTPError
import json, os, re, sys, time, base64

ROOT=Path(__file__).resolve().parents[1]
TOPICS={"SLR":"卫星激光测距","SDLR":"碎片激光测距","LTT":"激光时频传递","LIDAR":"激光雷达与测高","OPTICAL":"空间光通信与跟踪","HEL":"高能激光与激光武器"}
COLORS={"SLR":"#195d9e","SDLR":"#99501d","LTT":"#00766c","LIDAR":"#095f6a","OPTICAL":"#3c539c","HEL":"#96511c"}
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
DOCS=ROOT/"docs"
EDITIONS=("briefing.ipynb","applications.ipynb","atlas.ipynb","illustrated.ipynb","zh.ipynb","daily.ipynb")
CC="https://creativecommons.org/licenses/by/4.0/"

def note(s):
    return '<p style="color:#516579;font-size:14px;line-height:1.7;margin:8px 0">'+esc(str(s))+'</p>'

def jump(key,name):
    return f'<a href="#{esc(key)}" style="color:#14587c;font-weight:600">{esc(name)}</a>'

def nav(pairs):
    return '<div style="line-height:2.3;font-size:15px">'+"　".join(jump(k,v) for k,v in pairs)+'</div>'

def fold(name,body):
    if not body:return ""
    return '<details style="padding:10px 0;border-bottom:1px solid #dde7ea"><summary style="cursor:pointer;font-size:16px;color:#144769;font-weight:600">'+esc(name)+'</summary>'+body+'</details>'

def web(url):
    return esc(url,quote=True) if url and url.startswith(("https://","http://")) else ""

def reference(url,label):
    return f'<a href="{web(url)}">{esc(label)}</a>' if web(url) else esc(label)

def encoded(preview):
    if preview.startswith("data:image/"):return preview
    f=(DOCS/preview).resolve()
    if DOCS.resolve() not in f.parents or not f.is_file():return ""
    mime={".svg":"svg+xml",".jpg":"jpeg",".jpeg":"jpeg",".png":"png",".webp":"webp"}.get(f.suffix.lower())
    return "data:image/"+mime+";base64,"+base64.b64encode(f.read_bytes()).decode("ascii") if mime else ""

def illustration(p):
    if not p:return ""
    src=encoded(p.get("preview") or "")
    if not src:return ""
    kind=p.get("kind","source")
    label={"source":"原文配图","art":"主题示意","chart":"数据图","timeline":"时间图"}.get(kind,"配图")
    cap=p.get("caption") or label
    img=f'<img src="{src}" alt="{esc(cap)}" style="display:block;width:100%;height:auto;max-height:540px;object-fit:contain;border-radius:9px">'
    full=web(p.get("image"))
    if full:img=f'<a href="{full}">{img}</a>'
    source=p.get("source","")
    credit=p.get("credit") or ("图片来源" if source else "")
    by=reference(source,credit) if credit else ""
    lic=p.get("license") or ""
    license_link=p.get("licenseUrl") or (CC if lic=="CC BY 4.0" else "")
    terms=reference(license_link,lic) if lic else ""
    desc=" · ".join(dict.fromkeys(v for v in (esc(label),esc(cap),by,terms) if v))
    return f'<div style="margin:12px 0">{img}<div style="font-size:13px;line-height:1.55;color:#556d7b;margin-top:5px">{desc}</div></div>'

def compact(rows):
    return "".join(f'<div style="padding:6px 0;line-height:1.6"><small>{x["date"]}</small>　{jump(x["_anchor"],x["title"])}</div>' for x in rows)

def index(title,rows):
    return fold(f"{title} · {len(rows)}",compact(rows))

def card(r,stations,opened):
    color=COLORS[r["topic"]]
    meta="　·　".join([r["date"],TOPICS[r["topic"]],r["kind"]])
    title=esc(r["title"])
    p=r.get("picture") or {}
    extra=r.get("extraPicture") or {}
    graphic=illustration(p)
    if extra and extra.get("preview")!=p.get("preview"):
        graphic+=illustration(extra)
    labels=[r["source"]]
    evidence=r.get("evidence")
    if evidence=="自动收录":evidence=r.get("status_zh")
    if evidence:labels.append(evidence)
    summary=esc(r.get("summary") or "")
    connection=note("与 SLR 的关系　"+r["connection"]) if r.get("connection") else ""
    orig=r.get("original","")
    more=[orig if orig!=r["title"] else "",r.get("authors"),"、".join(r.get("institutions",[]))]
    if r.get("doi"):more.append("DOI "+r["doi"])
    notes=fold("原题与出处","".join(note(v) for v in more if v))
    related="　".join(jump(link,name) for link,name in stations)
    if related:notes+='<p style="margin:10px 0;font-size:14px">相关测站　'+related+'</p>'
    return (f'<details id="{r["_anchor"]}"{" open" if opened else ""} style="padding:14px 0;border-bottom:1px solid #dce6eb;overflow-wrap:anywhere">'
            f'<summary style="cursor:pointer;color:{color};font-size:14px">{esc(meta)}<br>'
            f'<strong style="font-size:18px;line-height:1.55;color:#143650">{title}</strong></summary>'
            f'{graphic}<div style="font-size:16px;line-height:1.85;margin:10px 0;color:#213e52">{summary}</div>'
            f'{connection}{note(" · ".join(labels))}{notes}<p style="margin:12px 0 4px">{reference(r["url"],"阅读原文")}　{jump("timeline","时间线")}　{jump("issue","返回目录")}</p></details>')

def build():
    data=json.loads((DOCS/"applications.json").read_text(encoding="utf-8"))
    rows=sorted(data["items"],key=lambda r:r["date"],reverse=True)
    for n,r in enumerate(rows):
        r["_anchor"]="r"+str(n)
    day=data["day"]
    dt=date.fromisoformat(day)
    stamp=esc(data["stamp"])
    research=[x for x in rows if x["kind"]!="观测报告"]
    reports=[x for x in rows if x["kind"]=="观测报告"]
    today=[x for x in research if x["date"]==day]
    added=[x for x in research if x["date"]<day and x.get("added")==day]
    week=[x for x in research if x["date"]>=str(dt-timedelta(days=6))]
    cells=[]
    def cell(key,body):
        # Keep each item a single HTML block, including inline pictures.
        body=body.replace("\r"," ").replace("\n"," ")
        cells.append(dict(cell_type="markdown",id=key,metadata={},source=[body]))
    def section(key,name,body):
        if body:
            cell(key,f'<div id="{key}" style="max-width:780px;margin:auto"><h2 style="font-size:21px;margin:20px 0 9px;color:#113957">{esc(name)}</h2>{body}<div style="text-align:right;font-size:14px;margin-top:9px">{jump("issue","返回目录")}</div></div>')
    cover=encoded("figures/cover.jpg") or encoded("observatory.jpg")
    photo=f'<img alt="封面为 AI 生成的测距站示意图" src="{cover}" style="display:block;width:100%;height:auto;margin:0">' if cover else ""
    app=data.get("app") or ""
    launch='<div style="margin:13px 0;font-size:17px">'+reference('https://nbviewer.org/github/wangjialebb/laser-daily/blob/main/today.ipynb','手机轻量版 ↗')+'</div>'
    navs=nav([("today","速览"),("timeline","时间线"),("applications","激光应用"),("topics","研究方向"),("classes","分类"),("stations","测站"),("keywords","专题"),("orgs","机构"),("reports","观测报告")])
    cell("issue",f'<div id="issue" style="max-width:780px;margin:auto"><div style="background:#0d2841;color:#fff;border-radius:12px;overflow:hidden">'
         f'<div style="padding:17px"><div style="color:#a4d8d4;font-size:14px">{day}　{stamp}</div>'
         f'<div style="font-size:26px;font-weight:bold;letter-spacing:1px">空间激光研究日报</div></div>{photo}</div>'
         f'<div style="font-size:12px;color:#5b7281;text-align:right">封面为 AI 生成的测距站示意图</div>'
         f'{launch}<div style="font-size:15px;color:#254d66">近一年 · {len(research)} 条研究动态 · {len(reports)} 份观测报告</div>{navs}</div>')
    status=note(f"今日发布 {len(today)} 条 · 今日补录 {len(added)} 条 · 近 7 日发布 {len(week)} 条")
    if not today:status+=note("暂未收录今天发布的研究动态。下方列出最近收录的研究，日期按来源标注。")
    status+=compact(today or research[:3])+index("今日补录",added)+index("近 7 日",week)
    status+=note("点击标题跳转到对应条目，展开即可阅读配图、摘要和出处。")
    section("today","今日速览",status)
    section("applications","激光应用","".join(index(TOPICS[t],[x for x in research if x["topic"]==t]) for t in ("LIDAR","OPTICAL","HEL")))
    section("topics","研究方向","".join(index(name,[x for x in research if x["topic"]==key]) for key,name in TOPICS.items() if key in ("SLR","LTT","SDLR")))
    section("classes","分类索引","".join(index(label,[x for x in research if label in x.get("cats",[])]) for label in ("新闻","论文","实验","项目")))
    stations=defaultdict(list)
    station_body=""
    for n,station in enumerate(data.get("stations",[])):
        keys=set(station.get("keys",[]))
        matches=[x for x in rows if x["url"] in keys or x.get("id") in keys]
        if not matches:continue
        ident="site"+str(n)
        for x in matches:stations[x["_anchor"]].append((ident,station["name"]))
        name=station["name"]+" · "+station["region"]+" · "+str(len(matches))+" 条"
        text=note(f'{station["code"]}　{station["lat"]:.1f}°，{station["lon"]:.1f}°')+reference(station.get("link"),"测站资料 ↗")+compact(matches)
        station_body+=f'<div id="{ident}">'+fold(name,text)+'</div>'
    section("stations","测站档案",note("位置按纬度、经度标注，精度约 0.1°。关联资料含实测、项目和仿真研究。")+station_body)
    keys=""
    for name,pattern in KEYWORDS.items():
        group=[r for r in research if re.search(pattern," ".join([r["title"],r.get("original",""),r.get("summary") or "",*r.get("tags",[])]),re.I)]
        keys+=index(name,group)
    section("keywords","研究专题",keys)
    orgs=defaultdict(list)
    for x in research:
        for name in x.get("institutions",[]):orgs[name].append(x)
    groups=sorted(orgs,key=lambda n:(-len(orgs[n]),n))
    section("orgs","按机构浏览","".join(fold(f"第 {i+1} 至 {min(len(groups),i+16)} 家机构","".join(index(k,orgs[k]) for k in groups[i:i+16])) for i in range(0,len(groups),16)))
    months=defaultdict(list)
    for x in research:months[x["date"][:7]].append(x)
    section("timeline","研究时间线",nav([("m"+k,k) for k in months])+note("按来源日期倒序排列，点开每条标题可查看内页。"))
    featured={next((x["_anchor"] for x in research if x["topic"]==key),None) for key in TOPICS}
    for k,group in months.items():
        section("m"+k,k.replace("-"," 年 ")+" 月 · "+str(len(group))+" 条","".join(card(x,stations[x["_anchor"]],x["_anchor"] in featured) for x in group))
    section("reports","例行观测报告",note("按报告发布日排列。观测弧段与残差统计请见原文。")+"".join(card(x,stations[x["_anchor"]],False) for x in reports))
    status=note(data.get("quality",""))
    pending=data.get("pending",[])
    if pending:status+=note("有待更新的来源包括 "+"、".join(NAMES.get(i,i) for i in pending)+"。")
    status+=note("按北京时间早晚检索。图注注明图片来源或图示类型。译文供速读，研究指标请核对原文。")
    section("about","来源与更新",status)
    notebook={"cells":cells,"metadata":{"title":"空间激光研究日报"},"nbformat":4,"nbformat_minor":5}
    out=json.dumps(notebook,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    for output in EDITIONS[:2]:(ROOT/output).write_bytes(out)
    # Keep historic links useful without storing another three photo albums.
    slim=out
    if app.startswith("https://"):
        slim=out.decode("utf-8")
        for image in DOCS.glob("figures/*.jpg"):
            src=encoded("figures/"+image.name)
            if src in slim:
                slim=slim.replace(src,"https://cdn.jsdmirror.com/gh/wangjialebb/laser-daily@main/docs/figures/"+image.name)
        slim=slim.encode("utf-8")
    for output in EDITIONS[2:]:(ROOT/output).write_bytes(slim)
    print(day,len(rows),"records",len(orgs),"institutions",out.count(b"data:image/"),"images",len(out),"bytes")

def check_one(url,expected,expected_images=None):
    from urllib.error import HTTPError
    try:
        req=Request(url,headers={"User-Agent":"LaserDaily/1.0 (public edition verification)"})
        with urlopen(req,timeout=30) as response:
            body=response.read().decode("utf-8","replace")
            print("Public reader",response.status,response.geturl(),response.headers.get_content_type())
            if expected_images is None:expected_images=(ROOT/"briefing.ipynb").read_bytes().count(b"data:image/")
            images=body.count("data:image/")
            valid=images>=expected_images and all(t in body for t in ["空间激光研究日报","研究时间线","分类索引","测站档案","研究专题","按机构浏览","例行观测报告",expected])
            print("Read-only digest",valid,"images",images,"expected",expected_images,"source links",body.count("阅读原文"),"date",re.findall(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}.{1,6}:[0-9]{2} 北京时间",body)[:1])
            return valid
    except HTTPError as e:
        problem = re.findall(r'<(?:h1|p)[^>]*>([^<]+)',e.read(40000).decode('utf-8','replace'))
        print("Public reader",url,e.code, " ".join(problem)[:180])
    except Exception as e:
        print("Public reader unavailable:",str(e)[:180])

def check():
    repo=os.environ["GITHUB_REPOSITORY"]
    expected_images=(ROOT/"briefing.ipynb").read_bytes().count(b"data:image/")
    expected=re.search(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}　[0-9]{2}:[0-9]{2} 北京时间",(ROOT/"briefing.ipynb").read_text("utf-8"))[0]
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
        if not ready or not check_one(url,expected,expected_images):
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
            check_one(url+"?flush_cache=true",expected,expected_images)
        live=check_one(url,expected,expected_images)
        if not live and ready:
            check_one(url+"?flush_cache=true&edition="+expected[:10].replace("-","")+expected[11:16].replace(":",""),expected,expected_images)
        print("Public reader current",path,live)
        return live
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(update,["/gh/"+repo+"/"+f for f in EDITIONS[:2]]))
    if not any(results):
        print("::warning::阅读页尚未同步本次更新，已保留最新存档")

if __name__=="__main__":
    check() if "--check" in sys.argv else build()

