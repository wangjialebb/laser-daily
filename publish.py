"""Generate an independent mobile edition and a GitHub-readable mirror."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path
import re
from html import escape
import collector as c

ROOT=Path(__file__).resolve().parent
TOPICS={"SLR":"卫星激光测距","SDLR":"碎片激光测距","LTT":"激光时频传递"}
CATS=["新闻","论文","实验","项目","观测报告"]
FEED=ROOT/"archive.json"

def classes(r):
    raw=r["original"]
    e,k=r["evidence"],r["kind"]
    if k=="观测报告": return ["观测报告"]
    cats=[]
    if k in ("机构动态","数据发布","新闻"): cats.append("新闻")
    if k in ("期刊论文","会议报告","预印本"): cats.append("论文")
    if e in ("地面实验","在轨实测","观测实测") or (e=="自动收录" and
       re.search(r"experimen|demonstrat|field trial|in.orbit test|first results|实测|首次观测|实验|试验",raw,re.I)
       and not re.search("simulation|simulated|仿真",raw,re.I)):
        cats.append("实验")
    if e=="任务进展" or r["source"]=="EUROLAS SLR-Mail" or (e=="自动收录" and
       re.search(r"new mission|tracking (support|campaign)|commissioning|deploy(?:ed|ment)|launch of|投入运行|立项|组网|项目启动|发射成功|联测任务",raw,re.I)):
        cats.append("项目")
    return cats or ["新闻"]

def title(r):
    if r["kind"]=="观测报告" and r["evidence"]=="自动收录":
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
        row={k:r.get(k,"") for k in ("date","added","topic","source","original","summary","url","kind","evidence","tags")}
        row.update(title=title(r),cats=classes(r))
        out.append(row)
    return sorted(out,key=lambda r:r["date"],reverse=True)

def md(s):
    return re.sub(r"([\\\[\]*_\x60|])",r"\\\1",escape(" ".join(s.split()),quote=False))

def link(x):
    url=x["url"].replace("(","%28").replace(")","%29").replace(" ","%20")
    return f'[{md(x["title"])}]({url})'

def brief(records,day,stamp,quality):
    lines=["# 空间激光研究日报","卫星激光测距 · 碎片激光测距 · 激光时频传递","",
           f"**{day}**　{stamp}　{quality}",""]
    used=set()
    def section(label,subset,empty=""):
        if not subset and not empty:return
        lines.extend(["## "+label,""])
        if not subset:lines.extend([empty,""])
        for x in subset:
            used.add(x["url"])
            lines.extend(["### "+link(x),f'{x["date"]}　·　{TOPICS[x["topic"]]}　·　{x["kind"]}　·　{md(x["source"])}',""])
            if x["summary"]: lines.extend([md(x["summary"]),""])
    today=[i for i in records if i["date"]==day]
    section("当日发布",[i for i in today if i["kind"]!="观测报告"],"本期暂未收录当天发布的新闻、论文或实验项目进展。")
    section("当日观测报告",[i for i in today if i["kind"]=="观测报告"])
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
    lines+=["---","日期以原始来源为准。例行报告按发布日归档，观测日期详见原文。论文含预印本及会议报告，均标明类型。",""]
    return "\n".join(lines)

def build(data,dt,preview=False):
    day=dt.date().isoformat()
    records=rows(data,day)
    ok=[name for name in c.SOURCES if data.get("state",{}).get(name,{}).get("last")==day]
    pending=[i for i in c.SOURCES if i not in ok]
    stamp="资料预览" if preview else dt.strftime("%H:%M 北京时间")
    quality="尚未启用定时采集" if preview else ("今日已检查全部来源" if not pending else
       ("部分来源待更新" if ok else "本次未能更新，保留已有资料"))
    context=dict(items=records,day=day,stamp=stamp,preview=preview,quality=quality,sources=list(c.SOURCES),pending=pending)
    safe=json.dumps(context,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    html=(ROOT/"template.html").read_text(encoding="utf-8").replace("@@SKY@@",(ROOT/"night.svg").read_text(encoding="utf-8")).replace("@@DATA@@",safe)
    (ROOT/"docs").mkdir(exist_ok=True)
    (ROOT/"docs"/"index.html").write_text(html,encoding="utf-8")
    (ROOT/"README.md").write_text(brief(records,day,stamp,quality),encoding="utf-8")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args()
    dt=c.now()
    data=c.read(FEED)
    if not args.preview:
        first=not FEED.exists()
        record=c.harvest(data,c.SOURCES,dt=dt)
        print(record["note"])
        if first:
            for r in data["items"]:
                if r["date"]<dt.date().isoformat(): r["added"]=""
        c.atomic(FEED,data)
    build(data,dt,args.preview)

if __name__=="__main__":
    main()
