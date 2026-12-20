"""Public research updates: two CAS institutes and the EUROLAS SLR archive."""
from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit


_NTSC = "https://ntsc.cas.cn/xwzx_/kyjz/"
_CHO = "https://cho.cas.cn/dtxw/kydt_01/"
_EDC = "https://edc.dgfi.tum.de/en/mailing-lists/"
_RANGE = re.compile(r"(?:I?SLR|激光.{0,8}(?:测距|测轨|测月|跟踪)|(?:空间碎片|非合作目标).{0,12}(?:激光|测距))", re.I)
_CLOCK = re.compile(r"(?:时频|授时|钟差|时间(?:比对|传递|同步)|频率(?:比对|传递)|光钟比对)")
_OPTICAL = re.compile(r"激光|光学|光频|光链路|光梳|光钟|自由空间光")
_MISSION = re.compile(
    r"tracking (?:support|campaign|request|priority)|(?:support|tracking) (?:of|for) "
    r"|decommission|retroreflector|laser ranging campaign|space debris|laser timing|T2L2"
    r"|\b(?:ACES|LAGEOS|LARES)\b|new (?:satellite|mission)", re.I)
_SKIP = re.compile(r"abstract|registration|deadline|workshop|call for|vacancy|passing of|meeting", re.I)


def _tidy(value):
    return " ".join(value.replace("\u200b", "").split())


class _Page(HTMLParser):
    """Collect linked headlines, body paragraphs and public mailing-list rows."""
    def __init__(self, raw, base):
        super().__init__()
        self.base = base
        self.links, self.rows, self.paragraphs, self.text = [], [], [], []
        self.anchor, self.row, self.cell, self.par = None, None, None, None
        self.hidden = False
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030", "replace")
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden = True
        if self.hidden:
            return
        if tag == "a":
            self.anchor = (dict(attrs), [])
        elif tag == "tr":
            self.row = ([], [])
        elif tag == "td" and self.row is not None:
            self.cell = []
        elif tag == "p":
            self.par = []
        elif tag == "br":
            self.handle_data(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)
            for buf in (self.anchor and self.anchor[1], self.cell, self.par):
                if buf is not None:
                    buf.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.hidden = False
        if self.hidden:
            return
        if tag == "a" and self.anchor is not None:
            attrs, parts = self.anchor
            self.anchor = None
            href = (attrs.get("href") or "").strip()
            link = urlsplit(urljoin(self.base, href))
            if (href and link.scheme in ("http", "https")
                    and (link.hostname or "").removeprefix("www.") == urlsplit(self.base).hostname.removeprefix("www.")):
                title = _tidy("".join(parts)) or _tidy(attrs.get("title") or "")
                url = link._replace(scheme="https", fragment="").geturl()
                self.links.append((title, url))
                if self.row is not None:
                    self.row[1].append(url)
        elif tag == "td" and self.cell is not None and self.row is not None:
            self.row[0].append(_tidy("".join(self.cell)))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == "p" and self.par is not None:
            self.paragraphs.append(_tidy("".join(self.par)))
            self.par = None


def _excerpt(get, link):
    try:
        article = _Page(get(link), link)
    except (OSError, ValueError, RuntimeError):
        return ""
    for para in article.paragraphs:
        for sentence in re.split(r"(?<=[。！？])", para):
            if len(sentence) >= 20 and re.search(r"获得|获取|实现|首次|提出|研制|完成|观测到|测距|传递", sentence):
                return sentence if len(sentence) <= 88 else sentence[:87] + "…"
    return ""


def _research(base, name, since, until, get):
    # These two CAS sites put the publication date in their permanent article URLs.
    seen = set()
    for i in range(4):
        index = base if not i else base + "index_%d.html" % i
        page = _Page(get(index), index)
        dates = []
        for title, url in page.links:
            match = re.search(r"/t(\d{8})_\d+\.s?html?$", urlsplit(url).path)
            if not match or not title:
                continue
            day = datetime.strptime(match[1], "%Y%m%d").date().isoformat()
            dates.append(day)
            if url in seen or not since <= day <= until:
                continue
            if not (_RANGE.search(title) or (_CLOCK.search(title) and _OPTICAL.search(title))):
                continue
            seen.add(url)
            yield dict(original=title, date=day, source=name, url=url,
                       kind="机构动态", summary=_excerpt(get, url))
        if not dates:
            raise ValueError(name + "科研进展页未找到带日期的原文")
        if min(dates) <= since or not any("下一页" in t for t, _ in page.links):
            break


def ntsc(since, until, get):
    return _research(_NTSC, "国家授时中心", since, until, get)


def changchun(since, until, get):
    return _research(_CHO, "长春人卫站", since, until, get)


def _edc_rows(archive, since, until, get):
    """Use the archive's publication day. Never publish sender fields or addresses."""
    base = _EDC + "slr-" + archive + "/"
    current = _Page(get(base), base)
    year_label = re.search(r"SLR-(?:Mail|Report) Archive\s+(\d{4})", " ".join(current.text), re.I)
    current_year = int(year_label[1]) if year_label else int(until[:4])
    pattern = re.compile(r"/slr[-_]" + archive + r"/no(\d+)/?$")
    for year in range(int(until[:4]), int(since[:4]) - 1, -1):
        index = base + str(year) + "/"
        page = current if year == current_year else _Page(get(index), index)
        dated = False
        for cells, links in page.rows:
            if len(cells) < 4 or not re.match(r"^\d{4}-\d\d-\d\d\b", cells[1]):
                continue
            day, subject = cells[1][:10], cells[3]
            for link in links:
                match = pattern.search(urlsplit(link).path)
                if match:
                    dated = True
                    if subject and since <= day <= until:
                        yield day, subject, link, match[1]
                    break
        if not dated and not re.search(r"\b0 message\(s\) found", " ".join(page.text)):
            raise ValueError("EUROLAS 归档页未识别到带日期的条目")


def eurolas(since, until, get):
    for day, subject, link, number in _edc_rows("mail", since, until, get):
        if not _MISSION.search(subject) or _SKIP.search(subject):
            continue
        label = "卫星激光测距任务动态"
        if re.search(r"no longer needed|decommission|end of tracking", subject, re.I):
            label = "卫星激光测距跟踪结束或任务退役通报"
        elif re.search(r"tracking support|tracking campaign|support of", subject, re.I):
            label = "卫星激光测距联测支持通报"
        yield dict(original=subject, date=day, source="EUROLAS SLR-Mail", url=link,
                   kind="机构动态", summary=f"{label}，详见 ILRS 第 {number} 号邮件。")


def slr_report(since, until, get):
    """Daily and weekly measurement reports, indexed by posting date, not observation date."""
    for day, subject, link, number in _edc_rows("report", since, until, get):
        lageos = re.search(r"SAO\s+LAGEOS[- ]?([12])\b", subject, re.I)
        if re.search(r"CODE\s+SLR[- ]GNSS", subject, re.I):
            summary = "欧洲定轨中心对照微波定轨结果，按站列出导航卫星激光测距残差的均值和标准差。"
        elif re.search(r"ILRS Combined Range Bias", subject, re.I):
            summary = "ILRS 汇总多家分析中心的测距偏差估计，供各站比对观测结果。"
        elif lageos:
            summary = f"上海天文台汇总 LAGEOS-{lageos[1]} 卫星的激光测距残差及各观测弧段的统计结果。"
        elif re.search(r"hit-u bias report", subject, re.I):
            summary = "日本一桥大学按观测弧段列出卫星激光测距的距离偏差、时间偏差及拟合后残差。"
        elif re.search(r"campaign status|tracking report", subject, re.I):
            summary = "卫星激光测距联测任务的例行跟踪情况报告。"
        else:
            continue
        yield dict(original=f"{subject} (No.{number})", date=day, source="EUROLAS SLR-Report",
                   url=link, kind="观测报告", summary=summary)


SOURCES = {"国家授时中心": ntsc, "长春人卫站": changchun,
           "EUROLAS SLR-Mail": eurolas, "EUROLAS SLR-Report": slr_report}
