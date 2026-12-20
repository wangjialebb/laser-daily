"""Collect public research updates and maintain a deduplicated index."""
import json
import logging
import os
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

import academic, applications
import observatories
import sources_extra
import cas_more, international, discovery
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from threading import Lock

BEIJING = timezone(timedelta(hours=8))
SOURCES = {"Crossref": academic.crossref, "arXiv": academic.arxiv,
           "NASA ILRS": observatories.ilrs, "上海天文台": observatories.shao,
           "云南天文台": observatories.ynao, **sources_extra.SOURCES, **cas_more.SOURCES,
           **international.SOURCES, **discovery.SOURCES, **applications.SOURCES}
ROOT = Path(__file__).resolve().parent
_last = {}


_locks = defaultdict(Lock)

def get(url):
    with _locks[urlsplit(url).hostname]:
        return _fetch(url)

def _fetch(url):
    host = urlsplit(url).hostname
    wait = 3.2 if host == "export.arxiv.org" else 1.05 if host == "api.crossref.org" else .55
    time.sleep(max(0, _last.get(host, 0) + wait - time.monotonic()))
    req = Request(url, headers={"User-Agent": "LaserDaily/1.0 (academic research digest)",
                                "Accept": "application/json,application/atom+xml,text/html,*/*"})
    try:
        with urlopen(req, timeout=14) as response:
            return response.read(16000000)
    finally:
        _last[host] = time.monotonic()


def normalized(text):
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", text).casefold())


def identifiers(item):
    url = unquote(item["url"]).strip().rstrip("/")
    ids = {"u:" + url, "t:" + normalized(item["original"])}
    doi = item.get("doi", "")
    if "doi.org/" in url:
        doi = url.split("doi.org/")[-1]
    if doi:
        ids.add("d:" + doi.casefold())
    return ids


def topic(item):
    title = item["original"]
    body = item.get("summary") or ""
    def norm(s):
        return re.sub(r"[-‐‑−–—_/]", " ", unicodedata.normalize("NFKC", s).lower())
    head, content = norm(title), norm(title+" "+body)
    app=applications.classify(item,head,content)
    if app: return app
    def has(pattern, doc=content):
        return bool(re.search(pattern, doc))
    if has(r"sea level rise|systematic literature review|slr camera|lidar odometry|lunar landing|laser induced plasma|lunar terrain navigation|laser altimetry|laser ablation|terrestrial laser scann|光纤传感",head) and not has(r"satellite laser ranging|lunar laser ranging|laser time transfer|卫星激光测距",head):
        return None
    if has(r"optical flow|optical interconnect|optical data transfer|ippp time link|fifth force|lunar landing velocity|光流测速",head) and not has(r"satellite laser ranging|laser time transfer|卫星激光测距",head):
        return None
    if has(r"withdrawn|retracted|retraction note|job vacancy|employment opportunity|征稿|招聘|逝世|讣告|招标", head):
        return None
    orbit = r"satellit|spaceborne|spacecraft|space station|debris|space object|rocket bod|orbital|cislunar|lunar|interplanetary|geodesy|gnss|galileo|lageos|lares 2|\bslr\b|\bilrs\b|distant retrograde|地月|星地|天基|星间|卫星|空间站|空间碎片|轨道|月球|天都一号"
    debris = r"space (?:object |orbital )?debris|orbital debris|space junk|debris laser|rocket bod|non ?cooperative (?:space|orbital|satellit)|uncooperative (?:space|satellit)|defunct satellite|tumbling satellite|空间碎片|太空碎片|空间垃圾|火箭残骸|非合作(?:空间)?目标|失控卫星"
    ranging = r"laser (?:satellite |distance )?rang(?:ing|e\b|er)|laser based rang|laser track|laser observation|\b[sm]?dlr\b.*laser|\bslr\b|激光.{0,8}(?:测距|测月|测轨|跟踪|精密定轨)|人卫激光"
    timing = r"(?:time|clock|frequency|timing).{0,44}(?:transfer|transmission|dissemination|comparison|sync|link)|time comparison|laser timing|时频|时间传递|时间比对|频率传递|时间同步|授时|钟差|频率比对|引力红移"
    optical = r"laser|optical|photon|frequency comb|激光|光学|光频|光链路"
    if item["kind"] == "观测报告":
        return "SLR"
    if has(r"dual comb|frequency comb|光频梳",head) and has(r"space station|in orbit|星间|在轨|空间站") and has(r"ranging|absolute distance|激光测距|绝对测距",head):
        return "SLR"
    if has(debris) and (has(ranging) or has(r'laser radar|satellite laser|激光雷达|激光测量') or item.get("source") in ("EUROLAS SLR-Mail","长春人卫站")) and (has(r"laser|激光") or has(r"\bslr\b",head) or item.get("source")=="EUROLAS SLR-Mail"):
        return "SDLR"
    if has(r"\bt2l2\b|european laser timing|\baces\b.{0,12}\belt\b|laser (?:time|time (?:and )?frequency|frequency) transfer|激光(?:双向|单程|双程)?(?:时间|时频)(?:比对|传递|同步)", head):
        return "LTT"
    if has(r"optical (?:two way )?time (?:and )?frequency transfer|free space (?:optical |laser )?(?:time|frequency) transfer|optical two way time|two way optical time|o twft|lunar laser time|自由空间.{0,8}(?:时间|频率|时频)(?:传递|比对)|星地光钟比对",head):
        return "LTT"
    if has(r"quantum key distribution|quantum cryptography|laser induced breakdown|laser ablation|激光烧蚀|量子密钥|海平面上升|sea level rise",head) and not has(r"laser rang|激光测距|time transfer|时间传递",head):
        return None
    if has(r"satellite laser ranging|lunar laser ranging|卫星激光测距|月球激光测距",head) and not has(r"time transfer|frequency transfer|clock comparison|时频传递|时间传递",head):
        return "SLR"
    if has(r"optical time transfer|laser clock synchronization|optical frequency transfer|time and frequency transfer.{0,20}optical",head):
        return "LTT"
    precise_timing = r"clock (?:comparison|synchron|offset)|time (?:and frequency )?(?:transfer|synchron|disseminat)|frequency (?:transfer|disseminat)|time frequency transfer|laser timing|time link|时频(?:比对|传递)|时间(?:同步|传递|比对)|光钟比对|频率传递|激光授时"
    if has(precise_timing) and has(optical) and (has(orbit) or has(r"free space|two way optical|自由空间")) and (has(timing,head) or has(optical,head)):
        return "LTT"
    if has(r"(?:laser|lunar) retroreflector|laser transponder|laser ranging interferometer|激光角反射器|激光应答器|激光反射器|激光测距干涉",head) and has(orbit):
        return "SLR"
    if has(r"satellite laser rang|lunar laser rang|\bilrs\b|laser rang.{0,28}(?:satellit|cislunar|spacecraft|lunar|gnss)|(?:卫星|星地|地月|深空|月球|星间|人卫).{0,10}激光测距|激光测月",head):
        return "SLR"
    if has(orbit) and has(ranging) and (has(ranging, head) or has(r"orbit determination|slr system|lageos|lares 2|retroreflector|geocenter|orbit validation|定轨|地心运动|反射器|测距",head)):
        if has(r"laser|激光|lageos|\bilrs\b",content):
            return "SLR"
    if item.get("source") == "NASA ILRS" and has(r"satellite|laser|station|geodetic|tracking campaign|itrf|earth orientation|new mission|gnss|lageos|lares",head):
        return "SLR"
    if item.get("source") in ("长春人卫站","EUROLAS SLR-Mail"):
        return "SLR"
    if item.get("source") == "国家授时中心" and has(optical) and has(timing) and has(r"空间|自由空间|星地|地月|卫星"):
        return "LTT"
    return None


TAG_MAP = [(r"pod\b|orbit determination|定轨", "精密定轨"),
           (r"cislunar|lunar|地月|月球", "地月空间"), (r"\bDRO[\s‐‑-]?A\b", "DRO-A"),
           (r"one.way|单程","单程激光"), (r"multi.static|multistatic|bi.static|bistatic|分布式|多基地", "多基地"),
           (r"daylight|daytime|白天", "白天测距"), (r"free.space|自由空间","自由空间"),
           (r"redshift|红移","引力红移"), (r"LAGEOS","LAGEOS"), (r"\bGNSS\b","GNSS"),
           (r"\bBDS\b|北斗|BeiDou","北斗"), (r"\bACES\b","ACES"), (r"\bELT\b","ELT"),
           (r"space station|空间站","空间站"), (r"clock|时钟|钟差","星地钟差"),
           (r"frequency stability|频率稳定度","频率稳定度")]


def prepare(item, day):
    category = topic(item)
    if not category or urlsplit(item["url"]).scheme != "https":
        return None
    item = dict(item, title=item.get("title") or item["original"], added=day, topic=category)
    corpus = item["original"]+" "+item.get("summary","")
    tags = [tag for pat,tag in TAG_MAP if re.search(pat,corpus,re.I)]
    if category in applications.LABELS:
        more,item["connection"]=applications.explain(category,corpus)
        tags=list(dict.fromkeys(more+tags))
    if not tags:
        tags=[category]
    item["tags"] = tags[:5]
    item["evidence"] = item.get("evidence") or "自动收录"
    body = item.get("summary") or ""
    if not body:
        item["summary"] = ""
    elif re.search(r"[\u4e00-\u9fff]",body):
        item["summary"] = body if len(body)<=105 else body[:104]+"…"
    else:
        sentences=re.split(r"(?<=[.?!])\s+(?=[A-Z])",body)
        lead=next((s for s in sentences if re.search(r"demonstrat|achiev|we (show|find|report|present)|results? (show|indicat)|accuracy|precision|residuals?",s,re.I)),sentences[0])
        if len(lead)<=450: item["to_translate"]=lead
        item["summary"] = lead if len(lead.split())<=24 and len(lead)<=450 else " ".join(lead.split()[:24])+"…"
    return item


def now():
    return datetime.now(BEIJING)


def atomic(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    os.replace(tmp,path)


def read(path):
    src = path if path.exists() else ROOT / "initial.json"
    data=json.loads(src.read_text(encoding="utf-8"))
    data.setdefault("state",{})
    data.setdefault("checks",[])
    return data


def collect_one(name, state, dt, request):
    day=dt.date()
    # Start with a wider window and revisit delayed papers each Sunday morning.
    papers=name in {"Crossref","arXiv"}
    backfill=papers and (not state.get("extended") or
                         (day.weekday()==6 and dt.hour<12 and state.get("extended")!=str(day)))
    horizon=56 if backfill else (30 if not state.get("last") else 14)
    start=min(day-timedelta(days=horizon-1),date.fromisoformat(state.get("last",str(day)))-timedelta(days=3))
    start=max(start,day-timedelta(days=55))
    items=[]
    error=None
    try:
        while start<=day:
            end=min(day,start+timedelta(days=13)) if papers else day
            for item in SOURCES[name](str(start),str(end),request):
                if not (str(start)<=item["date"]<=str(end)): continue
                if row:=prepare(item,str(day)):
                    row["channel"]=name
                    items.append(row)
            start=end+timedelta(days=1)
    except Exception as exc:
        logging.warning("%s: %s",name,str(exc)[:180])
        error=type(exc).__name__
    slot=None
    already_scanned="scan" in state and state.get("checked","")[:10]==str(day)
    if papers and not error and not already_scanned:
        # Sweep one 28-day slice per edition. Store the cursor only on a complete response.
        number=(int(state.get("scan",-1))+1)%12
        stop=day-timedelta(days=29+28*number)
        first=max(day-timedelta(days=364),stop-timedelta(days=27))
        try:
            n=0
            for item in SOURCES[name](str(first),str(stop),request):
                if not str(first)<=item["date"]<=str(stop): continue
                row=prepare(item,str(day))
                if row:
                    row["channel"]=name
                    items.append(row)
                    n+=1
            print("轮查",name,first,stop,n)
            slot=number
        except Exception as exc:
            logging.warning("轮查 %s: %s",name,str(exc)[:120])
    if name=="Crossref":
        try:
            for item in academic.crossref(str(day-timedelta(days=3)),str(day),request,new_deposits=True):
                row=prepare(item,str(day))
                if row:
                    row["channel"]=name
                    items.append(row)
        except Exception as exc:
            logging.warning("Crossref 补录查询: %s",str(exc)[:120])
    return items,error,backfill,slot

def harvest(data,sources,request=get,dt=None):
    dt=dt or now()
    day=str(dt.date())
    state=data.setdefault("state",{})
    rows=data["items"]
    lookup={i:r for r in rows for i in identifiers(r)}
    done,failed=[],[]
    initial=len(rows)
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks={k:pool.submit(collect_one,k,state.get(k,{}),dt,request) for k in sources}
        for name,task in tasks.items():
            items,error,backfill,slot=task.result()
            s=state.setdefault(name,{})
            if error:
                failed.append(name)
                s.update(failed=day,error=error)
            else:
                done.append(name)
                s.update(last=day,checked=dt.isoformat(timespec="minutes"))
                s.pop("error",None)
                s.pop("failed",None)
                if backfill: s["extended"]=day
            if slot is not None: s["scan"]=slot
            s["matches"]=len(items)
            for row in items:
                ids=identifiers(row)
                old=next((lookup[i] for i in sorted(ids) if i in lookup),None)
                if old is not None:
                    for field in ("authors","affiliations","channel","doi"):
                        if not old.get(field) and row.get(field): old[field]=row[field]
                    continue
                lookup.update({i:row for i in ids})
                rows.append(row)
    rows.sort(key=lambda x:(x["date"],x["added"]),reverse=True)
    note="完成 "+"、".join(done)
    if failed: note+="。未完整获取 "+"、".join(failed)
    record=dict(day=day,updated=dt.isoformat(timespec="seconds"),new_count=len(rows)-initial,
                note=note,success=bool(done),partial=bool(failed))
    data["checks"]=[record,*data.get("checks",[])][:60]
    return record
