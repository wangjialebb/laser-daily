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

import academic
import observatories
import sources_extra

BEIJING = timezone(timedelta(hours=8))
SOURCES = {"Crossref": academic.crossref, "arXiv": academic.arxiv,
           "NASA ILRS": observatories.ilrs, "上海天文台": observatories.shao,
           "云南天文台": observatories.ynao, **sources_extra.SOURCES}
ROOT = Path(__file__).resolve().parent
_last = {}


def get(url):
    host = urlsplit(url).hostname
    wait = 3.2 if host == "export.arxiv.org" else 1.05 if host == "api.crossref.org" else .55
    time.sleep(max(0, _last.get(host, 0) + wait - time.monotonic()))
    req = Request(url, headers={"User-Agent": "LaserDaily/1.0 (academic research digest)",
                                "Accept": "application/json,application/atom+xml,text/html,*/*"})
    try:
        with urlopen(req, timeout=20) as response:
            return response.read()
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
    def has(pattern, doc=content):
        return bool(re.search(pattern, doc))
    if has(r"withdrawn|retracted|retraction note|job vacancy|employment opportunity|征稿|招聘|逝世|讣告|招标", head):
        return None
    orbit = r"satellit|spaceborne|spacecraft|space station|debris|space object|rocket bod|orbital|cislunar|lunar|interplanetary|geodesy|gnss|galileo|lageos|lares 2|\bslr\b|\bilrs\b|distant retrograde|地月|星地|天基|星间|卫星|空间站|空间碎片|轨道|月球|天都一号"
    debris = r"space (?:object |orbital )?debris|orbital debris|space junk|debris laser|rocket bod|non ?cooperative (?:space|orbital|satellit)|uncooperative (?:space|satellit)|defunct satellite|tumbling satellite|空间碎片|太空碎片|空间垃圾|火箭残骸|非合作(?:空间)?目标|失控卫星"
    ranging = r"laser (?:satellite |distance )?rang(?:ing|e\b|er)|laser based rang|laser track|laser observation|\b[sm]?dlr\b.*laser|\bslr\b|激光.{0,8}(?:测距|测月|测轨|跟踪|精密定轨)|人卫激光"
    timing = r"(?:time|clock|frequency|timing).{0,44}(?:transfer|transmission|dissemination|comparison|sync|link)|time comparison|laser timing|时频|时间传递|时间比对|频率传递|时间同步|授时|钟差|频率比对|引力红移"
    optical = r"laser|optical|photon|frequency comb|激光|光学|光频|光链路"
    if item["kind"] == "观测报告":
        return "SLR"
    if has(debris) and (has(ranging) or item.get("source") in ("EUROLAS SLR-Mail","长春人卫站")) and (has(r"laser|激光") or has(r"\bslr\b",head) or item.get("source")=="EUROLAS SLR-Mail"):
        return "SDLR"
    if has(r"\bt2l2\b|european laser timing|\baces\b.{0,12}\belt\b|laser (?:time|time (?:and )?frequency|frequency) transfer|激光(?:双向|单程|双程)?(?:时间|时频)(?:比对|传递|同步)", head):
        return "LTT"
    if has(timing) and has(optical) and (has(orbit) or has(r"free space|two way optical|自由空间")) and (has(timing,head) or has(optical,head)):
        return "LTT"
    if has(r"satellite laser rang|lunar laser rang|\bilrs\b|laser rang.{0,28}(?:satellit|cislunar|spacecraft|lunar|gnss)|(?:卫星|星地|地月|深空|月球|星间|人卫).{0,10}激光测距|激光测月",head):
        return "SLR"
    if has(orbit) and has(ranging) and (has(ranging, head) or has(r"orbit determination|slr system|lageos|lares 2|retroreflector|geocenter|orbit validation|定轨|地心运动|反射器|测距",head)):
        if has(r"laser|激光|lageos|\bilrs\b",content):
            return "SLR"
    if item.get("source") == "NASA ILRS" and has(r"satellite|laser|station|geodetic|tracking campaign|itrf|earth orientation|new mission|gnss|lageos|lares",head):
        return "SLR"
    if item.get("source") in ("长春人卫站","EUROLAS SLR-Mail"):
        return "SLR"
    if item.get("source") == "国家授时中心" and has(optical) and has(timing):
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
    if not tags:
        tags=[category]
    item["tags"] = tags[:5]
    item["evidence"] = "自动收录"
    body = item.get("summary") or ""
    if not body:
        item["summary"] = ""
    elif re.search(r"[\u4e00-\u9fff]",body):
        item["summary"] = body if len(body)<=105 else body[:104]+"…"
    else:
        sentences=re.split(r"(?<=[.?!])\s+(?=[A-Z])",body)
        lead=next((s for s in sentences if re.search(r"demonstrat|achiev|we (show|find|report|present)|results? (show|indicat)",s,re.I)),sentences[0])
        item["summary"] = lead if len(lead.split())<=24 else " ".join(lead.split()[:24])+"…"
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


def harvest(data, sources, request=get, dt=None):
    dt = dt or now()
    day = dt.date().isoformat()
    known = {i for row in data["items"] for i in identifiers(row)}
    status = data.setdefault("state",{})
    initial = len(data["items"])
    failures, done = [], []
    for name in sources:
        s = status.setdefault(name,{})
        last = date.fromisoformat(s.get("last",day))
        # A rolling overlap catches late indexing. Split long gaps into manageable windows.
        start=min(dt.date()-timedelta(days=13), last-timedelta(days=3))
        if name in ("Crossref","arXiv"):
            start=max(start, dt.date()-timedelta(days=41))
        try:
            while start<=dt.date():
                end = min(dt.date(),start+timedelta(days=13)) if name in ("Crossref","arXiv") else dt.date()
                for raw in SOURCES[name](start.isoformat(),end.isoformat(),request):
                    ids=identifiers(raw)
                    if not ids.isdisjoint(known):
                        continue
                    row=prepare(raw,day)
                    if row is not None:
                        known.update(ids)
                        data["items"].append(row)
                start=end+timedelta(days=1)
            s.clear()
            s.update(last=day,checked=dt.isoformat(timespec="minutes"))
            done.append(name)
        except Exception as exc:
            logging.warning('%s: %s',name,exc)
            failures.append(name)
            s["failed"]=day
    added=len(data["items"])-initial
    data["items"].sort(key=lambda r:(r["added"],r["date"]),reverse=True)
    note=("完成 "+ "、".join(done) if done else "本轮未成功获取数据")
    if failures:
        note+="。待重试："+ "、".join(failures)
    record=dict(day=day,updated=dt.isoformat(timespec="seconds"),new_count=added,note=note,
                success=bool(done),partial=bool(failures))
    data["checks"]=[record,*data.get("checks",[])][:60]
    return record
