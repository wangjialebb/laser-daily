"""Daily ILRS and CAS research notices. Dates are local publication days."""

from datetime import date, datetime
from html.parser import HTMLParser
from io import StringIO
import re
from urllib.parse import quote, urljoin, urlsplit


_ILRS = "https://ilrs.gsfc.nasa.gov/about/news/"
_SHAO = "https://shao.cas.cn/2020Ver/xwdt/kyjz/"
_YNAO = "https://ynao.cas.cn/xwzx/kyjz/"
_LASER = re.compile(
    r"激光|光频|光钟|时频|时间传递|时间比对|星地授时|测距|空间碎片|"
    r"地月空间|DRO[-－]|SLR|ACES|LAGEOS|LARES|ILRS|T2L2", re.I
)


def _clean(text):
    return " ".join(text.replace("\u200b", "").split())


class _Page(HTMLParser):
    """Collect visible text and anchor positions, preserving block boundaries."""

    def __init__(self, raw, base):
        super().__init__(convert_charrefs=True)
        self.base, self.links = base, []
        self.buf, self.anchor, self.hidden = StringIO(), None, False
        try:
            html = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            html = raw.decode("gb18030" if "cas.cn" in base else "cp1252", "replace")
        self.feed(html)
        self.close()
        self.text = self.buf.getvalue()

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "noscript"):
            self.hidden = True
        elif not self.hidden:
            if tag == "a":
                self.anchor = (self.buf.tell(), dict(attrs))
            elif tag in ("br", "h1", "h2", "h3", "h4", "p", "tr", "td", "li", "div", "hr"):
                self.buf.write("\n")
            elif tag == "img":
                self.buf.write("\f")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "noscript"):
            self.hidden = False
        elif not self.hidden and tag == "a" and self.anchor:
            start, attrs = self.anchor
            self.anchor = None
            href = (attrs.get("href") or "").strip()
            label = _clean(self.buf.getvalue()[start:] or attrs.get("title") or "")
            if label and href and not href.startswith("#"):
                link = urljoin(self.base, href)
                parts = urlsplit(link)
                if parts.scheme in ("http", "https") and parts.hostname:
                    self.links.append((start, label, parts._replace(scheme="https").geturl()))
        elif not self.hidden and tag in ("p", "li", "td", "div", "h2", "h3", "h4"):
            self.buf.write("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.buf.write(re.sub(r"\s+", " ", data))


def _notice(source, title, day, link, text):
    return dict(original=title, date=day, source=source, url=link,
                kind="机构动态", summary=_clean(text)[:480])


def ilrs(since, until, get):
    """ILRS usually publishes full announcements together on one news page."""
    page = _Page(get(_ILRS), _ILRS)
    headers = []
    for m in re.finditer(r"Release\s+Date\s*:\s*(\d{1,2}/\d{1,2}/\d{4})", page.text, re.I):
        day = datetime.strptime(m[1], "%m/%d/%Y").date().isoformat()
        # A news image precedes the heading. Some text-only entries omit it.
        prefix = page.text[:m.start()].rstrip()
        start = prefix.rfind("\f") + 1
        if start == 0 or len(prefix) - start > 300 or (headers and start < headers[-1][1]):
            start = prefix.rfind("\n") + 1
        title = _clean(prefix[start:])
        if title:
            headers.append((start, m.end(), title, day))
    if not headers:
        raise ValueError("ILRS 新闻页未识别到带发布日期的条目")
    for i, (start, body, title, day) in enumerate(headers):
        if not since <= day <= until or re.match(r"Passing of |Tribute to |In Memoriam", title, re.I):
            continue
        end = headers[i + 1][0] - 1 if i + 1 < len(headers) else len(page.text)
        url = _ILRS + "#:~:text=" + quote(title, safe="").replace("-", "%2D")
        for pos, label, link in page.links:
            if start <= pos < end and (label == title or re.search(
                    r"press release|read (?:more|the full)|full article|full announcement", label, re.I)):
                url = link
                break
        yield _notice("NASA ILRS", title, day, url, page.text[body:end])


def _cas(base, name, since, until, get):
    # CAS uses index.html, index_1.html, ... and dated links in each list.
    seen = set()
    for suffix in ("", "_1", "_2", "_3"):
        index = base + "index" + suffix + ".html"
        page = _Page(get(index), index)
        days = []
        for start, title, link in page.links:
            stamp = re.search(r"(\d{4}-\d{2}-\d{2})[\s\]】]*$", page.text[max(0, start-40):start])
            path_date = re.search(r"/t(\d{8})_\d+\.s?html?", link)
            if stamp:
                day = date.fromisoformat(stamp[1]).isoformat()
            elif path_date:
                day = datetime.strptime(path_date[1], "%Y%m%d").date().isoformat()
            else:
                continue
            days.append(day)
            if link in seen or not since <= day <= until:
                continue
            seen.add(link)
            summary = ""
            if _LASER.search(title) and urlsplit(link).hostname == urlsplit(base).hostname:
                # Only fetch likely matches. A missing article must not hide its title.
                try:
                    story = _Page(get(link), link)
                    summary = next((_clean(p) for p in story.text.splitlines()
                                    if len(_clean(p)) > 38 and _LASER.search(p)), "")
                except (OSError, ValueError):
                    pass
            yield _notice(name, title, day, link, summary)
        if not days:
            raise ValueError(name + "科研进展页未识别到带日期的文章")
        if len(days) < 15 or min(days) < since:
            break


def shao(since, until, get):
    return _cas(_SHAO, "上海天文台", since, until, get)


def ynao(since, until, get):
    return _cas(_YNAO, "云南天文台", since, until, get)
