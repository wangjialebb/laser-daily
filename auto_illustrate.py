"""Find an attributed, reusable first figure on a publisher's article page."""
import hashlib
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

# Only article URLs are fetched. Construct them directly for DOI records.
_MDPI = dict(rs="2072-4292", aerospace="2226-4310", s="1424-8220",
             photonics="2304-6732", electronics="2079-9292", universe="2218-1997",
             timespace="2813-9526", app="2076-3417", optics="2673-3269")
_COP = {"essd", "angeo", "amt", "gmd", "se", "gi", "adgeo", "egusphere", "epsd"}
_SPRINGER = r"10\.(?:1007|1186)/s[\d\w-]+"
_DENY = re.compile(
    r"adapted (?:from|by|with)|(?:reproduced|reprinted|modified|redrawn|taken|borrowed|obtained) (?:from|with|by)"
    r"|used (?:by|with)|courtesy|copyright|©|credit[s]?\b|permission|provided by|source\s*:|third.party|licensed by"
    r"|google (?:earth|maps)|openstreetmap|(?:after|from)\s*\[|(?:image|photo|map) by\b", re.I)
_LICENSE = re.compile(r"https?://creativecommons\.org/licenses/by/4\.0/?(?:[?#]|$)", re.I)


def _url(value):
    if not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f]", value):
        return None
    u = urlsplit(value)
    if u.scheme != "https" or u.netloc != u.hostname or ".." in unquote(u.path):
        return None
    return u


def _article(item):
    raw = item["url"]
    u = _url(raw)
    if not u:
        return None
    if u.hostname in ("doi.org", "dx.doi.org"):
        doi = unquote(u.path[1:]).lower()
        if re.fullmatch(_SPRINGER, doi):
            return "https://link.springer.com/article/" + doi
        m = re.fullmatch(r"10\.5194/([a-z]+)-(\d+)-(\d+)-(20\d\d)", doi)
        if m and m[1] in _COP:
            return f"https://{m[1]}.copernicus.org/articles/{m[2]}/{m[3]}/{m[4]}/"
        m = re.fullmatch(r"10\.3390/([a-z]+)(\d{1,2})(\d{2})(\d{4})", doi)
        if m and m[1] in _MDPI and 1 <= int(m[3]) <= 24:
            return f"https://www.mdpi.com/{_MDPI[m[1]]}/{int(m[2])}/{int(m[3])}/{int(m[4])}"
        if re.fullmatch(r"10\.3390/[a-z]+\d{6,10}", doi):
            return "https://www.mdpi.com/doi/" + doi
        return None
    if ((u.hostname in ("mdpi.com", "www.mdpi.com") and
         re.fullmatch(r"/\d{4}-\d{3}[\dX]/\d+/\d+/\d+/?", u.path)) or
        (u.hostname == "link.springer.com" and re.fullmatch(r"/article/" + _SPRINGER, u.path, re.I)) or
        (u.hostname in {j+".copernicus.org" for j in _COP} and
         re.fullmatch(r"/articles/\d+/\d+/20\d\d/?", u.path))):
        return "https://" + u.hostname + u.path


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.blocks, self.authors, self.licenses = [], [], [], []
        self.block = None
        self.doi = ""
        self.depth = 0

    def handle_starttag(self, name, attrs):
        a = dict(attrs)
        if name == "meta":
            key = (a.get("name") or "").lower()
            value = a.get("content") or ""
            if key == "citation_author" and value:
                self.authors.append(value)
            if key == "citation_doi":
                self.doi = value.lower()
        if name in ("link","a") and _LICENSE.fullmatch(a.get("href") or ""):
            context = " ".join(self.text[-10:])
            if "license" in (a.get("rel") or "").lower() or re.search(
                    r"open access|creative commons|cc by|license|©|copyright",context,re.I):
                self.licenses.append(a["href"])
        if name in ("div","figure"):
            self.depth += 1
            if self.block is None and (name == "figure" or re.search(
                    r"(?:^|\s)(?:html-|article-)?fig(?:ure)?(?:\s|$)|^fig\d|^F\d", 
                    ((a.get("class") or "") + " " + (a.get("id") or "")).strip(), re.I)):
                self.block = (self.depth, [], [])
        if self.block and name in ("img","a"):
            self.block[1].extend(a.get(k) for k in ("src","data-src","href") if a.get(k))
            self.block[2].append(a.get("alt") or "")

    def handle_endtag(self, name):
        if name in ("div","figure"):
            if self.block and self.depth == self.block[0]:
                self.blocks.append(self.block)
                self.block = None
            self.depth = max(0,self.depth-1)

    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())
            if self.block:
                self.block[2].append(data.strip())


def _first(src, url):
    u = _url(src)
    host = urlsplit(url).hostname
    if not u:
        return False
    path = unquote(u.path)
    if host.endswith("mdpi.com"):
        return u.hostname == "mdpi-res.com" and bool(re.search(
            r"/article_deploy/html/images/[\w-]+-g001(?:-\d+)?\.(?:png|jpe?g)$", path, re.I))
    if host == "link.springer.com":
        return (u.hostname == "media.springernature.com" and url.split("/article/")[1].lower() in path.lower()
                and bool(re.search(r"/MediaObjects/[\w-]+_Fig1_HTML\.(?:png|jpe?g)$", path,re.I)))
    return (u.hostname == host and path.startswith(urlsplit(url).path)
            and bool(re.search(r"-f01(?:-web)?\.(?:png|jpe?g)$",path,re.I)))


def discover(item, get):
    """Return a figures.json entry or None. Unclear licenses fall back to illustration."""
    try:
        url = _article(item)
        if not url:
            return None
        parser = _Page()
        parser.feed(get(url).decode("utf-8","replace"))
        parser.close()
        article = " ".join(parser.text)
        if not (parser.licenses or re.search(
                r"Creative Commons Attribution (?:\(CC BY\) )?4\.0(?: International)? Licen[sc]e",article,re.I)):
            return None
        if re.search(r"CC BY[- ](?:NC|ND|SA)|Attribution[- ]NonCommercial|"
                     r"(?:fig(?:ure)?\.?\s*1\b|third.party material)[^.]{0,100}?(?:not included|excluded|reproduced with)",article,re.I):
            return None
        if parser.doi and item.get("doi") and parser.doi != item["doi"].lower():
            return None
        if not parser.authors:
            return None
        for _,links,content in parser.blocks:
            caption = " ".join(content)
            if not re.search(r"\bFig(?:ure)?\.?\s*1\b",caption,re.I):
                continue
            if _DENY.search(caption):
                return None
            candidates = [urljoin(url,link) for link in links]
            image = next((s for s in candidates if _first(s,url)),None)
            if image:
                author = parser.authors[0] + (" 等" if len(parser.authors)>1 else "")
                return dict(name="auto-"+hashlib.sha256(item["url"].encode()).hexdigest()[:16],
                            key=item["url"],image=image,caption="论文原图 1，图注与符号说明见原文。",
                            credit=f"{author}，{item['date'][:4]}，图 1",source=url,license="CC BY 4.0")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
        return None
    return None
