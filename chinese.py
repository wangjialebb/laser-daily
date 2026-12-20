"""Chinese titles and highlights. Retain original metadata for verification."""
import re, json, sys, subprocess
from pathlib import Path

LABELS={
  "SLR":"卫星激光测距","LTT":"激光时频传递","SDLR":"空间碎片激光测距"
}
AGENCIES={
  "NASA Science":"美国航天局科学任务部","NASA JPL":"美国喷气推进实验室","ESA":"欧洲空间局",
  "ESA Earth Observation":"欧洲空间局 · 地球观测","ESA Human Spaceflight":"欧洲空间局 · 载人航天",
  "ESA NAVISP":"欧洲空间局 · 导航创新计划","EUSPA":"欧盟空间计划署","NIST":"美国国家标准与技术研究院",
  "JAXA":"日本宇宙航空研究开发机构","CSA":"加拿大航天局","NASA ILRS":"国际激光测距服务组织",
  "EUROLAS SLR-Mail":"欧洲激光测距数据中心 · 任务通报","EUROLAS SLR-Report":"欧洲激光测距数据中心 · 观测报告",
  "NASA NTRS":"美国航天局技术报告库","NASA Earth Observatory":"美国航天局地球观测站",
  "IWLR 2026":"2026 国际激光测距研讨会","IERS 数据中心":"国际地球自转与参考系服务数据中心",
  "ILRS · Zimmerwald":"国际激光测距服务组织 · 齐美尔瓦尔德站","NASA":"美国航天局"
}
RULES=[
 (r"shanghai astronomical observatory|上海天文台","上海天文台"),
 (r"yunnan observator|云南天文台","云南天文台"),
 (r"changchun observatory|长春人卫站","长春人卫站"),
 (r"national time service center|国家授时中心","国家授时中心"),
 (r"national astronomical observator.*chin|国家天文台","国家天文台"),
 (r"purple mountain observatory|紫金山天文台","紫金山天文台"),
 (r"university of science and technology of china|中国科学技术大学|中国科大","中国科大"),
 (r"wuhan university|武汉大学","武汉大学"),
 (r"technical university of munich|technische universität münchen","慕尼黑工业大学"),
 (r"university of bern|universität bern","伯尔尼大学"),
 (r"austrian academy of sciences|österreichische akademie","奥地利科学院"),
 (r"gfz|helmholtz centre for geosciences","德国地学研究中心"),
 (r"german aerospace center|deutsches zentrum für luft","德国航空航天中心"),
 (r"national institute of standards and technology","美国国家标准与技术研究院"),
 (r"european space agency","欧洲空间局"),
 (r"jet propulsion laboratory","美国喷气推进实验室"),
 (r"goddard space flight center","美国航天局戈达德中心"),
 (r"national aeronautics and space administration|\bNASA\b","美国航天局"),
 (r"hitotsubashi university","日本一桥大学"),
 (r"university of luxembourg","卢森堡大学"),
 (r"delft university of technology","代尔夫特理工大学"),
 (r"wrocław university of environmental","弗罗茨瓦夫环境与生命科学大学"),
 (r"observatoire de paris|paris observatory","巴黎天文台"),
 (r"geospatial information authority of japan","日本国土地理院"),
]
def chinese(text):
    return bool(re.search(r"[\u4e00-\u9fff]{2}",text or ""))
def orgs(r):
    vals=list(r.get("institutions") or [])
    channel=r.get("channel","")
    src=r["source"]
    if channel in AGENCIES and channel not in ("EUROLAS SLR-Report","EUROLAS SLR-Mail"):
        vals.append(AGENCIES[channel].split(" · ")[0])
    if src in AGENCIES and src not in ("NASA NTRS","IWLR 2026"):
        vals.append(AGENCIES[src].split(" · ")[0])
    if any(k in src for k in ("天文台","光机所","测量院","授时中心","国家空间科学中心","中国科大","长春人卫站","中国科学院")):
        vals.append(src)
    for aff in r.get("affiliations") or []:
        for pat,name in RULES:
            if re.search(pat,aff,re.I):
                vals.append(name)
                break
    if r["kind"]=="观测报告":
        if "CODE" in r["original"]: vals.append("伯尔尼大学")
        if re.match("SAO",r["original"]): vals.append("上海天文台")
        if re.search("hit-u",r["original"],re.I): vals.append("日本一桥大学")
    return list(dict.fromkeys(vals))[:5]

def humanize(r):
    t=r["original"]
    if r["kind"]=="观测报告":
        number=re.search(r"No\.(\d+)",t)
        tail=" · 第 "+number[1]+" 号" if number else ""
        if "CODE" in t: return "CODE 导航卫星激光测距残差快报"+tail
        if "Combined Range Bias" in t: return "ILRS 测距偏差联合报告"+tail
        if re.search("hit-u",t,re.I): return "一桥大学测距与时间偏差报告"+tail
        m=re.search(r"SAO\s+LAGEOS[- ]?([12])",t,re.I)
        if m: return "上海天文台 LAGEOS-"+m[1]+" 残差报告"+tail
        return "卫星激光测距联测报告"+tail
    if r.get("channel")=="EUROLAS SLR-Mail":
        m=re.search(r"\b(?:[A-Z]{2,9}[\- ]?\d+[A-Z]?|[A-Z]{2,8}-[A-Z])\b",t)
        if m and "tracking" in t.lower():
            return m[0]+" 激光跟踪任务通报"
    return ""

def polish(zh,original):
    zh=zh.strip().replace(" ,","，").replace(" 。","。")
    for a,b in [("激光射程","激光测距"),("卫星激光测量距离","卫星激光测距"),("激光测程","激光测距"),
                ("激光测距仪测距","激光测距"),("轨道测定","定轨"),("精确轨道确定","精密定轨"),("精密轨道确定","精密定轨"),
                ("轨道确定","定轨"),("空间残骸","空间碎片"),("空间废物","空间碎片"),("激光时间转移","激光时间传递"),
                ("时间和频率转移","时频传递"),("时间转移","时间传递"),("自由空閒","自由空间"),
                ("频率转移","频率传递"),("时间频率传输","时频传递"),("回射器","角反射器")]:
        zh=zh.replace(a,b)
    if not chinese(zh) or re.search(r"(.{3,12})\1{3,}",zh): return ""
    if len(zh)>len(original)*1.6+16:return ""
    # A translated quantitative statement must retain the source numbers.
    nums=lambda v:sorted(re.findall(r"\d+(?:\.\d+)?",v.replace(",","")))
    if nums(zh)!=nums(original): return ""
    return zh

def localize(data):
    sources={}
    for r in data["items"]:
        if r.get("evidence")!="自动收录": continue
        if not chinese(r.get("title","")) or r.get("status_zh")=="主题索引":
            title=humanize(r)
            if title:
                r["title"]=title
                r["status_zh"]="题名整理"
            else:
                sources.setdefault(r["original"],[]).append((r,"title"))
        if not chinese(r.get("summary","")):
            en=r.get("to_translate") or r.get("summary","")
            if en and not en.endswith("…"):sources.setdefault(en,[]).append((r,"summary"))
    if sources:
        try:
            lines=list(sources)
            result=subprocess.run(["node","scripts/translate.mjs"],input=json.dumps(lines),text=True,
                                  encoding="utf-8",capture_output=True,cwd=Path(__file__).parent,timeout=350)
            if result.returncode: raise RuntimeError(result.stderr[-380:])
            values=json.loads(result.stdout.rsplit("TRANSLATED ",1)[1])
            done=0
            for src,raw in zip(lines,values):
                zh=polish(raw,src)
                if not zh:continue
                for row,key in sources[src]:
                    row[key]=zh
                    if key=="summary":row.pop("to_translate",None)
                    row["status_zh"]="机器翻译"
                done+=1
            print("中文翻译",done,"/",len(lines))
        except Exception as e:
            print("翻译服务暂不可用，保留中文主题与原文",str(e)[:440],file=sys.stderr)
    for r in data["items"]:
        if r.get("evidence")!="自动收录": continue
        if not chinese(r["title"]):
            tags=[x for x in r.get("tags",[]) if x!=r["topic"]]
            r["title"]=LABELS[r["topic"]]+" · "+("、".join(tags[:3]) or r["kind"])
            r["status_zh"]="主题索引"
        if not chinese(r.get("summary","")):
            if r.get("summary"):r.setdefault("to_translate",r["summary"])
            r["summary"]=""
        if r.get("status_zh")=="题名整理" and r["kind"]=="观测报告":r.pop("to_translate",None)

