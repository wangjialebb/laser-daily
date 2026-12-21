"""Generate an independent mobile edition and a GitHub-readable mirror."""
import visuals
import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
import re
from html import escape
import collector as c
import chinese

ROOT=Path(__file__).resolve().parent
TOPICS={"SLR":"卫星激光测距","SDLR":"碎片激光测距","LTT":"激光时频传递","LIDAR":"激光雷达与测高","OPTICAL":"空间光通信与跟踪","HEL":"高能激光与激光武器"}
CATS=["新闻","论文","实验","项目","观测报告"]
FEED=ROOT/"archive.json"

def classes(r):
    raw=r["original"]+" "+r.get("title","")
    e,k=r["evidence"],r["kind"]
    if k=="观测报告": return ["观测报告"]
    cats=[]
    if k in ("机构动态","数据发布","新闻"): cats.append("新闻")
    if e=="报告预告": return ["新闻"]
    if k in ("期刊论文","会议报告","预印本","技术报告","学位论文","会议摘要","研究述评"): cats.append("论文")
    if re.search(r"实测|观测实绩|在轨实验|实验室模拟|地面实验|现场实验|外场试验|地面试验|原理实验|在轨试验|实验验证|观测实验",e) or (e=="自动收录" and
       re.search(r"experimen|demonstrat|field trial|in.orbit test|first results|实测|首次观测|实验|试验",raw,re.I)
       and not re.search("simulation|simulated|仿真",raw,re.I)):
        cats.append("实验")
    if re.search("项目|任务|在轨计划|工程进展|采购|立项|研制|交付",e) or re.search("联测计划|拟验证|计划在|启动.+采购|OpSTAR",raw) or r["source"]=="EUROLAS SLR-Mail" or (e=="自动收录" and
       re.search(r"new mission|tracking (support|campaign)|commissioning|deploy(?:ed|ment)|launch of|投入运行|立项|组网|项目启动|发射成功|联测任务",raw,re.I)):
        cats.append("项目")
    return cats or ["新闻"]

def title(r):
    if r["kind"]=="观测报告" and not chinese.chinese(r["title"]):
        t=r["original"]
        if re.search("CODE SLR.GNSS",t,re.I): return "CODE 导航卫星激光测距残差快报"
        if "Combined Range Bias" in t: return "ILRS 测距偏差联合报告"
        m=re.search(r"SAO\s+LAGEOS[- ]?([12])",t,re.I)
        if m: return "上海天文台 LAGEOS-"+m[1]+" 残差报告"
    return r["title"]

def rows(data,day):
    start=(date.fromisoformat(day)-timedelta(days=364)).isoformat()
    out=[]
    for r in data["items"]:
        if not start<=r["date"]<=day: continue
        row={k:r.get(k,"") for k in ("date","added","topic","connection","source","original","summary","url","kind","evidence","tags")}
        row.update(title=title(r),cats=classes(r),channel=r.get("channel",""),
                   institutions=chinese.orgs(r),authors=r.get("authors",""),status_zh=r.get("status_zh",""),
                   doi=r.get("doi",""),source=chinese.AGENCIES.get(r["source"],r["source"]))
        out.append(row)
    return sorted(out,key=lambda r:r["date"],reverse=True)

def md(s):
    return re.sub(r"([\\\[\]*_\x60|])",r"\\\1",escape(" ".join(s.split()),quote=False))

def link(x):
    url=x["url"].replace("(","%28").replace(")","%29").replace(" ","%20")
    return f'[{md(x["title"])}]({url})'

def brief(records,day,stamp,quality):
    lines=["![空间激光研究日报 · 激光测距站示意图（AI 生成）](docs/observatory.jpg)","",f"**{day}**　{stamp}　{quality}","",
           "[新闻](#近期新闻)　 [论文](#近期论文)　 [实验](#近期实验进展)　 [项目](#近期项目进展)　 [索引](#近一年索引)",""]
    url="https://nbviewer.org/urls/cdn.jsdelivr.net/gh/wangjialebb/laser-daily/applications.ipynb"
    lines+=["[打开空间激光研究日报网站](https://wangjialebb.w7s.io/laser-daily/)",""]
    if (ROOT/"app.txt").exists(): lines+=["[互动图册（部分网络可能受限）]("+(ROOT/"app.txt").read_text().strip()+")",""]
    if url: lines+=["[打开中文图文版]("+url+")",""]
    used=set()
    def section(label,subset,empty=""):
        if not subset and not empty and not label.startswith("近期"):return
        lines.extend(["## "+label,""])
        if not subset:lines.extend([empty or "本期无其他记录。",""])
        for x in subset:
            used.add(x["url"])
            lines.extend(["### "+link(x),f'{x["date"]}　·　{TOPICS[x["topic"]]}　·　{x["kind"]}　·　{md(x["source"])}',""])
            if x["summary"]: lines.extend([md(x["summary"]),""])
    today=[i for i in records if i["date"]==day]
    section("当日发布",[i for i in today if i["kind"]!="观测报告"],"本期暂未收录当天发布的新闻、论文或实验项目进展。")
    section("当日观测报告",[i for i in today if i["kind"]=="观测报告"])
    if not any(i["kind"]=="观测报告" for i in today):
        section("最近一期观测报告",[i for i in records if i["kind"]=="观测报告"][:1])
    section("当日补录",[i for i in records if i["date"]<day and i["added"]==day and i["kind"]!="观测报告"][:8])
    for label in CATS[:4]:
        section("近期"+label+("进展" if label in ["实验","项目"] else ""),
                [i for i in records if label in i["cats"] and i["url"] not in used][:3])
    lines+=["## 近一年索引",""]
    for key,name in TOPICS.items():
        lines+=["<details><summary>"+name+"</summary>",""]
        for i in records:
            if i["topic"]==key and i["kind"]!="观测报告":
                lines.append(f'- {i["date"]}　'+link(i))
        lines+=["","</details>",""]
    lines+=["<details><summary>例行观测报告</summary>",""]
    for i in records:
        if i["kind"]=="观测报告":
            lines.append(f'- {i["date"]}　'+link(i))
    lines+=["","</details>","","---","检索来源包括 "+ "、".join(c.SOURCES)+"。","",
            "以原文发布日期为准，观测时段详见原始报告。会议报告与预印本均标明类型。数据库收录可能有延迟。",""]
    return "\n".join(lines)

def build(data,dt,preview=False):
    day=dt.date().isoformat()
    records=rows(data,day)
    ok=[name for name in c.SOURCES if data.get("state",{}).get(name,{}).get("last")==day]
    pending=[i for i in c.SOURCES if i not in ok]
    stamp="资料预览" if preview else dt.strftime("%H:%M 北京时间")
    quality="尚未启用定时采集" if preview else ("今日已检查全部来源" if not pending else
       ("部分来源待更新" if ok else "本次未能更新，保留已有资料"))
    if not preview:
        quality=f"今日已检查 {len(ok)}/{len(c.SOURCES)} 个来源" if ok else quality
    stations=visuals.decorate(records,data)
    app=(ROOT/'app.txt').read_text('utf-8').strip() if (ROOT/'app.txt').exists() else ''
    context=dict(stations=stations,app=app,items=records,day=day,stamp=stamp,preview=preview,quality=quality,sources=list(c.SOURCES),pending=pending,stats={k:data["state"].get(k,{}).get("last","") for k in c.SOURCES})
    safe=json.dumps(context,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    geo=ROOT/'docs'/'figures'/'land.txt'
    land=geo.read_text("utf-8") if geo.exists() else ""
    html=(ROOT/"template.html").read_text(encoding="utf-8").replace("@@LAND@@",land).replace("@@DATA@@",safe)
    (ROOT/"docs").mkdir(exist_ok=True)
    (ROOT/"docs"/"applications.json").write_text(safe,encoding="utf-8")
    # The immutable atlas-1 reader understands only the original three topics.
    classic=dict(context,items=[r for r in records if r["topic"] in {"SLR","LTT","SDLR"}])
    (ROOT/"docs"/"latest.json").write_text(json.dumps(classic,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print("Views: by topic",{k:sum(x["topic"]==k for x in records) for k in TOPICS})
    (ROOT/"docs"/"index.html").write_text(html,encoding="utf-8")
    (ROOT/"README.md").write_text(brief(records,day,stamp,quality),encoding="utf-8")

# Chinese editorial copy for records previously indexed with literal machine translations.
REVIEWED_TITLES={
    "10.1080/15481603.2026.2772153": ["ICESat-2 测高结合淹没频率校正，重建潮滩地形变化","研究用物理约束处理 ICESat-2 测高数据，结合淹没频率校正重建潮滩地形，并用 SWOT 数据验证结果。"],
    "10.3390/photonics13111000": ["从自由空间光链路观测反演海洋大气边界层的光波导参数","研究将物理约束引入深度学习，利用自由空间光链路的观测数据估计海上大气边界层的光波导参数。"],
    "10.1364/oe.611590": ["星地单程激光授时与定位中的大气折射偏差自补偿","大气折射会同时影响光信号传播时间和定位结果。论文针对星地单程激光链路提出偏差自补偿方法，并通过仿真分析其效果。"],
    "10.1088/1674-4527/aeb6ad": ["用马尔可夫决策过程优化空间碎片白天激光测距","研究将白天的空间碎片激光测距建模为序贯决策问题，讨论如何根据观测状态自适应调整测距策略。"],
    "10.1364/jocn.600337": ["千公里光纤链路实现亚纳秒级时间传递稳定度","该研究通过 1000 公里光纤链路传递意大利国家时间基准 UTC(IT)，报告了亚纳秒级稳定度。"],
    "10.5194/gstm2026-63": ["用卫星激光测距检验全球水文模型，评估时段延伸至上世纪 90 年代","报告采用卫星激光测距资料评估全球水文模型，将模型检验的时间范围延伸到 GRACE 任务开始之前。"],
    "10.3390/electronics15204753": ["光频辅助的微波双向时差测量链路","研究将光频参考引入微波双向时差测量，面向高精度时间同步与钟性能评估。"],
    "10.5194/gstm2026-53": ["用 GRACE-FO 星间激光测距检验格陵兰和南极质量变化产品","报告使用 GRACE-FO 星间激光测距仪观测，从时间和空间两个维度检验两大冰盖的质量变化产品。"],
    "10.5194/gstm2026-81": ["面向未来多星对星座的小卫星激光测距仪","报告讨论如何让星间激光测距仪适配小卫星平台，以服务于未来由多对卫星组成的观测星座。"],
    "10.1117/12.3113227": ["大气湍流下的直接探测时间同步方法与性能评估","研究分析大气湍流环境下直接探测式时间同步的性能，并介绍紧凑型收发设备的设计。"],
    "10.1103/94kl-p7dd": ["不同星历下的激光测月残差如何影响等效原理检验","研究比较采用不同行星和月球星历得到的激光测月残差，考察星历选择对等效原理检验的影响。"],
    "https://arxiv.org/abs/2610.01206": ["分离单光子激光雷达混合回波，重建前景和遮挡场景","这项预印本研究从混合回波中区分前景与被遮挡场景的信号，并用实测数据评估重建效果。"],
}

def review(data):
    # Keep the same editorial choices when an index returns a record again.
    accepted = []
    for row in data["items"]:
        doi = row.get("doi", "").lower()
        polished=REVIEWED_TITLES.get(doi or row["url"])
        if polished:
            row['title'],row['summary']=polished
            if doi=='10.3390/photonics13111000':
                row['topic']='OPTICAL'
            for key in ('to_translate','status_zh'): row.pop(key,None)
        if row.get("channel")=="DataCite":
            raw=row["original"].casefold()
            if raw.startswith(("temporal equivalence principle: lunar laser ranging","jvgphysicsprover:")):
                continue
            if raw.startswith("global time echoes: optical-domain consistency test via satellite laser ranging"):
                row.update(title="五颗卫星的激光测距残差中有哪些低频信号？",
                           summary="这份开放资料比较了 LAGEOS-1/2、Etalon-1/2 和 LARES 的测距残差，列出了各星的残差均方根，并将低频信号与白噪声模拟结果对照。",
                           topic="SLR",kind="研究资料",evidence="开放资料",tags=["测距残差","频谱分析","LAGEOS","LARES"])
                for key in ("to_translate","status_zh"): row.pop(key,None)
                accepted.append(row)
                continue
        # Cloud profiling radar, cloud physics and forestry records with no ranging method.
        if doi in {"10.1117/12.3123406","10.1117/12.3129312","10.1117/12.3130178","10.3390/f17121409"}:
            continue
        if doi in {"10.5281/zenodo.24798909","10.5281/zenodo.25247054",
                   "10.1002/adma.75870","10.21203/rs.3.rs-11679004/v1","10.1186/s43020-026-00233-9","10.48620/103414"}:
            continue
        if row.get("channel")=="NASA NTRS" and row["url"].rsplit("/",1)[-1] in {
              "29821544062324","27824782387823","13220098175869","26654842885117",
              "80496584739402","29673223468419","31558704327926"}:
            continue
        if doi == "10.1117/12.3113516":
            # Uplink signal power time series, not optical clock transfer.
            continue
        if doi == "10.3390/timespace2040013":
            row.update(title="行星际导航中，如何从时间观测量分离钟差和信号传播延迟？",
                       summary="这篇综述结合 Jason-2 激光时间传递实验等案例，说明单程光行时对钟同步约定的依赖，并讨论双程测距和多普勒观测如何约束轨道与引力延迟。",
                       evidence="综述",tags=["相对论","地月与深空","星地钟差","T2L2"])
        if (row["topic"]=="LTT" and row["evidence"]=="自动收录"
                and re.search(r"optical communicat|uplink (data|power)|激光通信",row["original"],re.I)
                and not re.search(r"time[- ](?:frequency|transfer|sync)|clock|frequency transfer|激光测距|时频|时间传递|授时",row["original"]+" "+row.get("summary",""),re.I)):
            continue
        accepted.append(row)
    data["items"]=accepted

def reader_url():
    # Check the public publication without credentials or session cookies.
    import os
    from urllib.request import Request, urlopen
    owner, sep, repo = os.environ.get("GITHUB_REPOSITORY","").partition("/")
    if not sep: return ""
    public = f"https://github.com/{owner}/{repo}"
    pages = f"https://{owner.lower()}.github.io/{repo}/"
    for url in (public, public+"/blob/main/README.md", pages):
        try:
            req = Request(url, headers={'User-Agent':'LaserDaily/1.0 (public edition link verification)'})
            with urlopen(req, timeout=10) as rx:
                if rx.headers.get_content_type() != "text/html": continue
                text=rx.read().decode("utf-8")
                matched="空间激光研究日报" in text and ("近一年索引" in text or "观测报告" in text)
                print("验证阅读链接",url,rx.status,"日报已展示" if matched else "未匹配本期内容")
                if url==pages and matched and "<title>空间激光研究日报</title>" in text:
                    return url
        except Exception as err:
            print("公开版检查",url,str(err)[:100])
    return ""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--collect",action="store_true",help="Update records before building image previews")
    parser.add_argument("--edit",action="store_true",help="Apply editorial changes to the current edition without polling services twice")
    parser.add_argument("--render", action="store_true", help="Reuse the latest checked edition for a layout update")
    args=parser.parse_args()
    dt=c.now()
    data=c.read(FEED)
    if args.render and data.get("checks"): dt=datetime.fromisoformat(data["checks"][0]["updated"])
    known={k:r for r in data["items"] for k in c.identifiers(r)}
    original=json.loads((ROOT/"initial.json").read_text("utf-8"))["items"]
    applications=json.loads((ROOT/"applications.json").read_text("utf-8"))
    for r in original+applications:
        ids=c.identifiers(r)
        previous=next((known[key] for key in sorted(ids) if key in known),None)
        if previous is not None:
            if r.get("institutions"): previous["institutions"]=r["institutions"]
            if (r.get("evidence")!="自动收录" and previous.get("evidence")=="自动收录") or (previous.get("kind")=="预印本" and r.get("kind")=="期刊论文"):
                added=previous.get("added","")
                previous.update(r)
                previous["added"]=added
                known.update({key:previous for key in ids})
                for key in ("to_translate","status_zh"):previous.pop(key,None)
        else:
            r["added"]=dt.date().isoformat() if r.get("connection") else ""
            if r.get("connection"): r["channel"]="专题整理"
            data["items"].append(r)
            known.update({key:r for key in ids})
    if not args.preview and not args.render and not args.edit:
        first=not FEED.exists()
        record=c.harvest(data,c.SOURCES,dt=dt)
        print(record["note"])
        if first:
            for r in data["items"]:
                if r["date"]<dt.date().isoformat(): r["added"]=""
    review(data)
    if args.edit:
        c.atomic(FEED,data)
        return
    if not args.preview and not args.render:
        chinese.localize(data)
        visuals.enrich_reports(data,c.get)
        visuals.discover_new(data,c.get)
        record["new_count"]=sum(r.get("added")==record["day"] and c.identifiers(r).isdisjoint(known) for r in data["items"])
        c.atomic(FEED,data)
    if not args.collect: build(data,dt,args.preview)

if __name__=="__main__":
    main()
