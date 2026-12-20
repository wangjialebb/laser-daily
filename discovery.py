"""Public NASA STI, Europe PMC and DataCite metadata. Dates are inclusive ISO days."""
import json
import re
from datetime import date, timedelta
from html import unescape
from urllib.parse import quote, urlencode


_TERMS = (
    "laser ranging", "laser time transfer", "laser frequency transfer",
    "laser timing", "optical time transfer", "optical two-way time",
    "optical time-frequency transfer", "free-space time-frequency transfer",
    "laser time-frequency transfer", "debris laser tracking",
    "single-photon lidar","laser altimeter","laser altimetry","spaceborne lidar","satellite laser communication",
)


def _text(s):
    return " ".join(unescape(re.sub(r"</?[a-zA-Z][^>]*>", " ", s or "")).split())


def _day(raw):
    try:
        return date.fromisoformat((raw or "")[:10]).isoformat()
    except ValueError:
        return ""


def _doi(s):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (s or "").strip(), flags=re.I)


def _doi_link(doi):
    return "https://doi.org/" + quote(doi, safe="/:().;-_")


def _names(values):
    # Some affiliations contain contact details; keep only the organization text.
    clean = (re.sub(r"\S+@\S+", "", _text(v)).strip(" .,;") for v in values)
    return list(dict.fromkeys(v for v in clean if v))


def ntrs(since, until, get):
    """NASA STI: https://sti.nasa.gov/docs/20221122_OpenAPI_Documentation.pdf"""
    # Many presentations have a repository release date but no publication date.
    # A second creation-date search finds these; never display creation as release.
    start = date.fromisoformat(since) - timedelta(days=45)
    stop = date.fromisoformat(until) + timedelta(days=1)
    query = "|".join(f'"{term}"' for term in _TERMS)
    seen, errors = set(), []
    for field, first in (("published", since), ("created", start.isoformat())):
        params = {"q": query, field + ".gte": first, field + ".lt": stop.isoformat(),
                  "page.size": 100}
        try:
            url = "https://ntrs.nasa.gov/api/citations/search?" + urlencode(params)
            items = json.loads(get(url))["results"]
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            errors.append(f"{field}: {exc}")
            continue
        for item in items:
            record = str(item.get("id", ""))
            title = _text(item.get("title"))
            if not title or not record.isdigit() or record in seen:
                continue
            pubs = item.get("publications") or []
            published = [_day(p.get("publicationDate")) for p in pubs]
            published.append(_day(item.get("publicationDate")))
            day = min(filter(None, published), default="")
            # Bulk journal imports often carry a recent release date years after publication.
            if not day and len(record)==11 and not (item.get("stiType") or "").startswith(("JOURNAL","REPRINT")):
                day = _day(item.get("distributionDate"))
                if day[:4] != record[:4]: continue
            if not since <= day <= until:
                continue
            seen.add(record)
            kind = item.get("stiType") or ""
            if kind.startswith(("CONFERENCE", "MEETING", "PRESENTATION")):
                kind = "会议报告"
            elif kind.startswith(("JOURNAL", "REPRINT")):
                kind = "期刊论文"
            else:
                kind = "预印本" if kind == "PREPRINT" else "技术报告"
            people = [a.get("meta") or {} for a in item.get("authorAffiliations") or []]
            doi = next((p["doi"] for p in pubs if p.get("doi")), item.get("doi"))
            yield dict(original=title, date=day, kind=kind, source="NASA NTRS",
                       url="https://ntrs.nasa.gov/citations/" + record, doi=_doi(doi),
                       summary=_text(item.get("abstract")),
                       authors="; ".join(_names((a.get("author") or {}).get("name") for a in people)),
                       affiliations=_names((a.get("organization") or {}).get("name") for a in people))
    if errors:
        raise RuntimeError("NASA NTRS 查询未完成：" + "；".join(errors))


def europe_pmc(since, until, get):
    """https://europepmc.org/RestfulWebService — full abstracts, including optics journals."""
    terms = " OR ".join(f'TITLE_ABS:"{term}"' for term in _TERMS)
    params = {"query": f"({terms}) AND FIRST_PDATE:[{since} TO {until}]",
              "resultType": "core", "format": "json", "pageSize": 100}
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(params)
    try:
        hits=json.loads(get(url))["resultList"].get("result", [])
    except OSError:
        # Retry a shorter, title-only query if the full abstract service times out.
        params.update(query=f'({terms.replace("TITLE_ABS:", "TITLE:")}) AND FIRST_PDATE:[{since} TO {until}]',
                      resultType="lite",pageSize=50)
        hits=json.loads(get(url.split("?")[0]+"?"+urlencode(params)))["resultList"].get("result", [])
    for hit in hits:
        day = _day(hit.get("firstPublicationDate"))
        title = _text(hit.get("title"))
        if not title or not since <= day <= until:
            continue
        doi = _doi(hit.get("doi"))
        src, uid = hit.get("source"), hit.get("id")
        if not doi and not (src and uid):
            continue
        journal = (hit.get("journalInfo") or {}).get("journal") or {}
        authors = (hit.get("authorList") or {}).get("author") or []
        affiliations = _names(a.get("affiliation") for person in authors
                              for a in (person.get("authorAffiliationDetailsList") or {})
                              .get("authorAffiliation", []))
        yield dict(original=title, date=day, doi=doi, summary=_text(hit.get("abstractText")),
                   url=_doi_link(doi) if doi else f"https://europepmc.org/article/{src}/{uid}",
                   source=_text(journal.get("title") or hit.get("journalTitle")) or "Europe PMC",
                   kind="预印本" if src == "PPR" else "期刊论文",
                   authors=_text(hit.get("authorString")),
                   affiliations=affiliations or _names([hit.get("affiliation")]))


def datacite(since, until, get):
    """https://support.datacite.org/docs/queries — repository deposits and datasets."""
    terms = " OR ".join(f'"{term}"' for term in (*_TERMS, "ILRS", "激光测距", "激光时频传递"))
    query = (f"(titles.title:({terms}) OR descriptions.description:({terms})) "
             f"AND updated:[{since} TO {until}]")
    params = {"query": query, "page[size]": 100}
    kinds = {"Preprint": "预印本", "ConferencePaper": "会议报告",
             "ConferenceProceeding": "会议报告", "Presentation": "会议报告",
             "JournalArticle": "期刊论文", "Report": "技术报告", "Dissertation": "学位论文",
             "Software": "软件发布", "Dataset": "数据发布", "Collection": "数据发布"}
    url = "https://api.datacite.org/dois?" + urlencode(params)
    for row in json.loads(get(url))["data"]:
        obj = row["attributes"]
        doi = _doi(obj.get("doi") or row.get("id"))
        title = next((_text(t["title"]) for t in obj.get("titles") or [] if t.get("title")), "")
        if not title or not doi or doi.lower().startswith("10.48550/arxiv."):
            continue
        # The update filter is solely for discovery, not evidence of publication.
        day = _day(obj.get("published"))
        if not day:
            dates = {x.get("dateType"): _day(x.get("date")) for x in obj.get("dates") or []}
            day = dates.get("Issued") or dates.get("Available")
        source = "DataCite"
        if not day:
            day = _day(obj.get("registered"))
            if str(obj.get("publicationYear")) != day[:4]:
                continue
            source = "DataCite（DOI 注册日）"
        if not since <= day <= until:
            continue
        if (obj.get("types") or {}).get("resourceTypeGeneral")=="JournalArticle":
            # Institutional uploads can postdate a paper by years. Crossref covers journal publications.
            continue
        descriptions = [d for d in obj.get("descriptions") or [] if d.get("description")]
        descriptions.sort(key=lambda d: d.get("descriptionType") != "Abstract")
        people = obj.get("creators") or []
        institutions = (a for p in people for a in p.get("affiliation") or [])
        yield dict(original=title, date=day, doi=doi, url=_doi_link(doi), source=source,
                   kind=kinds.get((obj.get("types") or {}).get("resourceTypeGeneral"), "研究资料"),
                   summary=_text(descriptions[0]["description"]) if descriptions else "",
                   authors="; ".join(_names(p.get("name") for p in people)),
                   affiliations=_names(a.get("name") if isinstance(a, dict) else a for a in institutions))


def pubmed(since, until, get):
    """Look up optics journals by title/abstract and read their public PubMed XML records."""
    from xml.etree import ElementTree as ET
    from datetime import datetime
    base="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    words=("satellite laser ranging","lunar laser ranging","debris laser ranging","laser time transfer",
           "optical time transfer","optical two-way time","laser frequency transfer","free-space time-frequency transfer")
    term=" OR ".join(f'"{s}"[Title/Abstract]' for s in words)
    params=dict(db="pubmed",term="("+term+")",datetype="pdat",mindate=since.replace("-","/"),
                maxdate=until.replace("-","/"),retmax=75,retmode="json",tool="LaserDaily")
    ids=json.loads(get(base+"esearch.fcgi?"+urlencode(params)))["esearchresult"]["idlist"]
    if not ids: return
    params=dict(db="pubmed",id=",".join(ids),retmode="xml",tool="LaserDaily")
    root=ET.fromstring(get(base+"efetch.fcgi?"+urlencode(params)))
    def inner(node):
        return " ".join("".join(node.itertext()).split()) if node is not None else ""
    for item in root.findall("PubmedArticle"):
        art=item.find("MedlineCitation/Article")
        if art is None:continue
        dates=[]
        for part in art.findall("ArticleDate")+art.findall("Journal/JournalIssue/PubDate"):
            try:
                y,m,dd=[part.findtext(k,"") for k in ("Year","Month","Day")]
                mm=int(m) if m.isdigit() else datetime.strptime(m[:3],"%b").month
                dates.append(date(int(y),mm,int(dd)).isoformat())
            except ValueError:pass
        day=min(dates,default="")
        title=inner(art.find("ArticleTitle")).rstrip(".")
        if not title or not since<=day<=until:continue
        doi=_doi(item.findtext("PubmedData/ArticleIdList/ArticleId[@IdType='doi']"))
        no=item.findtext("MedlineCitation/PMID")
        authors=[(" ".join([a.findtext("ForeName",""),a.findtext("LastName","")]).strip() or
                  a.findtext("CollectiveName","")) for a in art.findall("AuthorList/Author")]
        yield dict(original=title,date=day,doi=doi,kind="期刊论文",
                   url=_doi_link(doi) if doi else f"https://pubmed.ncbi.nlm.nih.gov/{no}/",
                   source=art.findtext("Journal/Title") or "PubMed",authors=", ".join(_names(authors)),
                   affiliations=_names(inner(a) for a in art.findall("AuthorList/Author/AffiliationInfo/Affiliation"))[:10],
                   summary=" ".join(inner(t) for t in art.findall("Abstract/AbstractText")))


SOURCES = {"NASA NTRS": ntrs, "Europe PMC": europe_pmc, "DataCite": datacite, "PubMed": pubmed}
