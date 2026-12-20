"""Build a read-only Jupyter edition from the published daily snapshot."""
from pathlib import Path
from html import escape
from datetime import date, timedelta
from urllib.request import Request, urlopen
import json, os, sys

ROOT = Path(__file__).resolve().parents[1]
TOPICS = {"SLR":"卫星激光测距", "SDLR":"碎片激光测距", "LTT":"激光时频传递"}
COLORS = {"SLR":"#175997","SDLR":"#974816","LTT":"#007268"}

def record(x, compact=False):
    topic=x["topic"]
    url=escape(x["url"],quote=True)
    if not url.startswith("https://"): return ""
    title=escape(x["title"])
    day=escape(x["date"])
    if compact:
        return f'<p style="margin:10px 0">{day}　<a href="{url}" rel="noreferrer">{title}</a></p>'
    source=escape(x["source"])
    kind=escape(x["kind"])
    summary=escape(x.get("summary",""))
    color=COLORS[topic]
    return (f'<div style="padding:16px 0;border-bottom:1px solid #d9e3ed;overflow-wrap:anywhere">'
            f'<div style="font-size:14px;color:#51667c"><strong style="color:{color}">{TOPICS[topic]}</strong> · {kind} · {day}</div>'
            f'<div style="font-size:19px;font-weight:650;line-height:1.5;margin:6px 0"><a href="{url}" rel="noreferrer" style="color:#143757">{title}</a></div>'
            f'<div style="color:#253e52;line-height:1.8;font-size:16px">{summary}</div>'
            f'<div style="font-size:14px;margin:7px 0 0;color:#526c83">{source}　<a href="{url}" rel="noreferrer">阅读原文</a></div></div>')

def build():
    html=(ROOT/"docs/index.html").read_text(encoding="utf-8")
    data=json.loads(html.split('type="application/json">',1)[1].split("</script>",1)[0])
    rows=data["items"]
    day=data["day"]
    since=(date.fromisoformat(day)-timedelta(days=6)).isoformat()
    obs=[x for x in rows if x["kind"]=="观测报告"]
    research=[x for x in rows if x["kind"]!="观测报告"]
    today=[x for x in research if x["date"]==day]
    reports=[x for x in obs if x["date"]==day]
    recent=[x for x in research if since<=x["date"]<=day]
    stamp=escape(data["stamp"])
    cells=[]
    def cell(key, body):
        cells.append({"cell_type":"markdown","id":key,"metadata":{},"source":body.splitlines(keepends=True)})
    cell("title",f'<div style="padding:20px 16px;background:#102d4f;color:#fff;border-radius:12px">'
        f'<div style="color:#83dcd3;font-size:13px;letter-spacing:2px">LASER RANGING &amp; TIMING</div>'
        f'<div style="font-size:26px;font-weight:bold;line-height:1.6;margin:4px 0">空间激光研究日报</div>'
        f'<div style="font-size:15px;color:#e5f1ff">{day}　{stamp}</div></div>\n\n'
        f'**{escape(data["quality"])}**　·　近 7 日发布研究动态 {len(recent)} 条\n\n'
        '[新闻](#news)　 [论文](#papers)　 [实验](#tests)　 [项目](#missions)　 [索引](#archive)')
    seen=set()
    def section(key,name,items,blank=""):
        if not items and not blank:return
        rows_html="".join(record(x) for x in items)
        body=rows_html or '<p style="font-size:16px;line-height:1.7">'+blank+'</p>'
        cell(key, f'<div id="{key}"><h2 style="font-size:21px;color:#133657;margin:18px 0 8px">{name}</h2>{body}</div>')
        seen.update(x["url"] for x in items)
    section("today","当日发布",today,"本期暂未收录当天发布的研究动态。")
    section("late","当日补录",[x for x in research if x["date"]<day and x.get("added")==day])
    section("reports","当日观测报告" if reports else "最近一期观测报告",reports or obs[:1])
    for key,label,heading in [("news","新闻","近期新闻"),("papers","论文","近期论文"),("tests","实验","近期实验进展"),("missions","项目","近期项目进展")]:
        section(key,heading,[x for x in research if label in x["cats"] and x["url"] not in seen][:3],"本期无其他记录。")
    archive=[f'<div id="archive"><h2>近一年索引</h2><p>研究动态 {len(research)} 条，例行观测报告 {len(obs)} 份。各条按原文发布日期排序。</p>']
    for key,label in list(TOPICS.items()) + [("obs","例行观测报告")]:
        subset=obs if key=="obs" else [r for r in research if r["topic"]==key]
        archive.append(f'<details style="margin:15px 0"><summary style="font-size:17px;cursor:pointer"><strong>{label}（{len(subset)}）</strong></summary>')
        archive.extend(record(x,True) for x in subset)
        archive.append("</details>")
    archive.append('</div>')
    cell("archive","".join(archive))
    cell("about","---\n\n**检索来源**　"+"、".join(map(escape,data["sources"]))+"。\n\n观测日期以原始报告为准。会议报告与预印本均标明类型。数据库收录可能有延迟。")
    notebook={"cells":cells,"metadata":{"title":"空间激光研究日报"},"nbformat":4,"nbformat_minor":5}
    (ROOT/"daily.ipynb").write_text(json.dumps(notebook,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
    print(day,len(rows),"records")

def check_one(url):
    from urllib.error import HTTPError
    try:
        req=Request(url,headers={"User-Agent":"LaserDaily/1.0 (public edition verification)"})
        with urlopen(req,timeout=30) as response:
            body=response.read().decode("utf-8","replace")
            print("Public reader",response.status,response.geturl(),response.headers.get_content_type())
            valid = all(t in body for t in ["空间激光研究日报","近期新闻","近期实验进展","近期项目进展","近一年索引"])
            import re
            print("Read-only digest",valid, "source links",body.count("阅读原文"),"date",re.findall(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}.{1,6}:[0-9]{2} 北京时间",body)[:1])
            return valid
    except HTTPError as e:
        import re
        problem = re.findall(r'<(?:h1|p)[^>]*>([^<]+)',e.read(40000).decode('utf-8','replace'))
        print("Public reader",url,e.code, " ".join(problem)[:180])
    except Exception as e:
        print("Public reader unavailable:",str(e)[:180])

def check():
    repo=os.environ["GITHUB_REPOSITORY"]
    # The notebook viewer URL-encodes @ inside paths. This project uses its default branch.
    url="https://nbviewer.org/urls/cdn.jsdelivr.net/gh/"+repo+"/daily.ipynb"
    check_one(url)

if __name__=="__main__":
    check() if "--check" in sys.argv else build()
