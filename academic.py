"""Academic discovery for LaserWatch. Both sources use an inclusive ISO date span."""

import json
import re
from datetime import date, timedelta
from html import unescape
from urllib.parse import quote, urlencode
from xml.etree import ElementTree as ET


def _plain(value):
    # Crossref uses JATS tags in abstracts. Preserve inline super/subscripts.
    text = re.sub(r"</?(?:jats:)?(?:p|title|br)\b[^>]*>", " ", value or "", flags=re.I)
    text = re.sub(r"</?[A-Za-z][\w:.-]*(?:\s[^<>]*)?/?>", "", text)
    return " ".join(unescape(text).split())


def _doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (value or "").strip(), flags=re.I)


def _publication_day(work):
    # Never assign 1 Jan or the day of indexing to a paper with an incomplete date.
    for field in ("published-online", "posted", "issued", "published", "published-print"):
        parts = (work.get(field) or {}).get("date-parts") or []
        if parts and len(parts[0]) == 3:
            try:
                return date(*parts[0]).isoformat()
            except (TypeError, ValueError):
                continue
    return ""


def _crossref_entry(work, since, until):
    day = _publication_day(work)
    doi = _doi(work.get("DOI"))
    title = _plain((work.get("title") or [""])[0])
    if not (title and doi and since <= day <= until):
        return None
    source = _plain((work.get("container-title") or [work.get("publisher")])[0])
    kind = {"journal-article": "期刊论文", "posted-content": "预印本",
            "proceedings-article": "会议报告"}.get(work.get("type"))
    if work.get("type") == "book-chapter" and re.search(r"symposi|proceedings|会议", source, re.I):
        kind = "会议报告"
    if not kind:
        return None
    authors = [a.get("name") or " ".join(filter(None, [a.get("given"), a.get("family")]))
               for a in work.get("author") or []]
    affiliations = list(dict.fromkeys(_plain(org["name"]) for author in (work.get("author") or [])
                        for org in (author.get("affiliation") or []) if org.get("name")))
    return dict(original=title, date=day, summary=_plain(work.get("abstract")), affiliations=affiliations[:10],
                source=source or "Crossref", url="https://doi.org/" + quote(doi, safe="/:().;-_"),
                authors=", ".join(filter(None, authors)), kind=kind, doi=doi)


def crossref(since, until, get, *, new_deposits=False):
    """Run topic-oriented bibliographic queries, returning each DOI once."""
    since, until = str(since), str(until)
    seen, errors = set(), []
    # Crossref retired query.title. Bibliographic search sorts by relevance.
    phrases=("satellite laser ranging", "space debris laser ranging",
                   "laser time transfer", "optical time frequency transfer satellite",
                   "卫星 激光测距 激光时频传递", "lunar laser ranging retroreflector",
                   "non cooperative orbital debris laser tracking",
                   "free space optical two way time frequency transfer",
                   "one way laser ranging deep space orbit determination",
                   "laser ranging LAGEOS geodesy", "ACES European laser timing T2L2",
                   "optical clock comparison optical satellite link",
                   "space debris ranging multistatic laser tracking","GNSS SLR validation orbit geocenter")
    field="pub"
    lower=since
    if new_deposits:
        phrases=("satellite laser ranging","lunar laser ranging","laser ranging space debris",
                 "optical time transfer","laser time frequency transfer")
        lower=str(date.fromisoformat(until)-timedelta(days=364))
        field="created"
    for phrase in phrases:
        params = {
            "query.bibliographic": phrase,
            "filter": f"from-{field}-date:{since},until-{field}-date:{until}",
            "rows": 100,
        }
        try:
            result = json.loads(get("https://api.crossref.org/works?" + urlencode(params)))
            for work in result["message"]["items"]:
                record = _crossref_entry(work, lower, until)
                if record and record["doi"].lower() not in seen:
                    seen.add(record["doi"].lower())
                    yield record
        except Exception as exc:
            errors.append(f"{phrase}: {exc}")
    if errors:
        raise RuntimeError("Crossref 部分查询未完成：" + "；".join(errors))


def arxiv(since, until, get):
    """One Atom request. The shared HTTP client must space any retries by >=3 s."""
    since, until = str(since), str(until)
    stamp = f"[{since.replace('-', '')}0000 TO {until.replace('-', '')}2359]"
    phrases = ("laser ranging", "laser time transfer", "laser timing", "laser time and frequency transfer",
               "optical time transfer", "optical two-way time",
               "free-space time-frequency transfer", "laser time-frequency transfer",
               "optical frequency transfer", "two-way optical time", "laser clock synchronization",
               "laser tracking of space debris", "satellite laser range", "European Laser Timing",
               "single photon lidar","photon counting lidar","satellite laser communication","spaceborne laser altimetry")
    terms = " OR ".join(f'{field}:"{phrase}"' for phrase in phrases for field in ("ti", "abs"))
    params = {"search_query": f"({terms}) AND submittedDate:{stamp}",
              "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 100}
    root = ET.fromstring(get("https://export.arxiv.org/api/query?" + urlencode(params)))
    atom = "{http://www.w3.org/2005/Atom}"
    if root.tag != atom + "feed":
        raise ValueError("arXiv 未返回 Atom 数据")
    for entry in root.findall(atom + "entry"):
        title = _plain(entry.findtext(atom + "title"))
        abstract = _plain(entry.findtext(atom + "summary"))
        raw_id = entry.findtext(atom + "id", "")
        if title.lower() == "error" or "/api/errors" in raw_id:
            raise RuntimeError("arXiv: " + abstract[:200])
        identifier = re.sub(r"v\d+$", "", raw_id.partition("/abs/")[2])
        day = entry.findtext(atom + "published", "")[:10]
        if not (identifier and title and since <= day <= until):
            continue
        names = entry.findall(atom + "author/" + atom + "name")
        yield dict(original=title, date=day, summary=abstract, source="arXiv",
                   url="https://arxiv.org/abs/" + identifier, authors=", ".join(_plain(n.text) for n in names),
                   kind="预印本", doi=_doi(entry.findtext("{http://arxiv.org/schemas/atom}doi")),
                   identifier=identifier)
