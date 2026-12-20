"""Dated research news from CAS institutes and USTC. Only public institute pages."""
from datetime import date
from functools import partial
from html.parser import HTMLParser
from io import StringIO
import re
import applications
from urllib.parse import urljoin, urlsplit


# The date follows the title except at SIOM and XIOPM. CIOMP includes it in the link.
_SITES = {
    "国家天文台": ("https://nao.cas.cn/news/ky/",),
    "紫金山天文台": ("https://pmo.cas.cn/xwdt2019/kyjz2019/",),
    "国家空间科学中心": ("https://nssc.cas.cn/xwdt2015/kydt2015/",
                       "https://nssc.cas.cn/xwdt2015/xwsd2015/"),
    "精密测量院": ("https://apm.cas.cn/kydt/",),
    "上海光机所": ("https://siom.cas.cn/xwzx/kydt/index.html",),
    "西安光机所": ("https://opt.cas.cn/gb2019/xwzx/kyjz/",),
    "长春光机所": ("https://ciomp.cas.cn/kydt/",),
    "中国科大": ("https://news.ustc.edu.cn/kyjz.htm",
               "https://news.ustc.edu.cn/xwbl.htm"),
}
_STAMP = r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?(?!\d)"
_SKIP = re.compile(r"招聘|招生|纪念会|征稿|采购|招标|中标|公示|讣告|巡察|党建|学习贯彻|培训班")
_SPACE = re.compile(r"卫星|人卫|航天器|空间站|空间目标|星地|星间|星载|地月|月球|测月|深空|"
                    r"天都一号|空间碎片|太空碎片|空间垃圾|非合作目标|火箭残骸|LAGEOS|LARES[- ]?2", re.I)
_RANGE = re.compile(r"激光.{0,12}(?:测距|测轨|测月|精密定轨|跟踪|角反射器)|"
                    r"(?:测距|测月|跟踪).{0,10}激光|人卫激光|(?<![A-Za-z])(?:ILRS|SLR|SDLR)(?![A-Za-z])", re.I)
_TIME = re.compile(r"时频|时间频率|时间传递|时间同步|时间比对|频率传递|频率比对|授时|钟差|"
                   r"(?:时钟|光钟|光频标|原子钟).{0,8}(?:同步|比对|传递)")
_OPTICAL = re.compile(r"激光|光链路|光学|光频|光梳|飞秒光|光钟|光脉冲|光子|光通信")
_HINT = re.compile(applications.CN + r"|空间碎片|太空碎片|空间垃圾|非合作目标|激光链路|激光通信|光学测距|"
                   r"激光反射器|星间测距|精密定轨|地月测距|自由空间光|空间光钟|DRO[- ]?[AB]|T2L2|ILRS", re.I)


def _clean(text):
    return " ".join(text.replace("\u200b", "").split())


class _Page(HTMLParser):
    """Keep text offsets for visible dates that are siblings of the article links."""
    def __init__(self, raw):
        super().__init__()
        self.buf, self.links, self.anchor = StringIO(), [], None
        self.hide = False
        try:
            html = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            html = raw.decode("gb18030", "replace")
        self.feed(html)
        self.close()
        self.text = self.buf.getvalue()

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hide = True
        elif not self.hide:
            if tag == "a":
                self.anchor = (self.buf.tell(), dict(attrs))
            elif tag in ("li", "p", "div", "tr", "h2", "h3", "br"):
                self.buf.write("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.hide = False
        elif not self.hide and tag == "a" and self.anchor:
            start, attrs = self.anchor
            self.links.append((start, self.buf.tell(), attrs))
            self.anchor = None
        elif not self.hide and tag in ("li", "p", "tr", "div"):
            self.buf.write("\n")

    def handle_data(self, data):
        if not self.hide:
            self.buf.write(re.sub(r"\s+", " ", data))


def _entries(page, index):
    base = urlsplit(index)
    folder = base.path.rsplit("/", 1)[0] + "/"
    before = base.hostname in ("siom.cas.cn", "opt.cas.cn")
    for start, end, attrs in page.links:
        href = (attrs.get("href") or "").strip()
        if not href:
            continue
        url = urlsplit(urljoin(index, href))
        if url.scheme not in ("http", "https") or (url.hostname or "").removeprefix("www.") != base.hostname:
            continue
        if base.hostname == "news.ustc.edu.cn":
            if not re.fullmatch(r"/info/\d+/\d+\.html?", url.path):
                continue
        elif not url.path.startswith(folder) or not re.search(r"/t\d{8}_\d+\.s?html?$", url.path):
            continue
        label = _clean(page.text[start:end])
        # The date embedded in a TRS URL may differ from the displayed publication day.
        stamp = re.search(_STAMP + r"\s*$", label)
        if stamp:
            label = label[:stamp.start()].strip()
        elif before:
            stamp = re.search(_STAMP + r"(?:\s+\d\d:\d\d:\d\d)?\s*[\]】)]?\s*$",
                              page.text[max(0, start - 64):start])
        else:
            stamp = re.match(r"\s*[\[【(]?\s*" + _STAMP, page.text[end:end + 64])
        if not stamp:
            continue
        try:
            day = date(*map(int, stamp.groups())).isoformat()
        except ValueError:
            continue
        full = _clean(attrs.get("title") or "")
        if not label or (label.endswith(("...", "…")) and len(full) > len(label)):
            label = full or label
        if len(label) >= 5:
            yield day, label, url._replace(scheme="https", fragment="").geturl()


def _relevant(text):
    if re.search(applications.CN,text): return True
    if _RANGE.search(text) and (_SPACE.search(text) or re.search(r"\b(?:SLR|ILRS|SDLR)\b", text, re.I)):
        return True
    if re.search(r"T2L2|欧洲激光授时|激光(?:双向|单程|双程)?(?:时间|时频|频率)(?:传递|同步|比对)", text, re.I):
        return True
    return bool(_TIME.search(text) and _OPTICAL.search(text)
                and (_SPACE.search(text) or "自由空间" in text))


def _collect(name, since, until, get):
    seen, remaining, errors = set(), 3, []
    for index in _SITES[name]:
        try:
            entries = list(_entries(_Page(get(index)), index))
            if not entries:
                raise ValueError(name + "栏目未识别到带发布日期的原文")
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(exc)
            continue
        for day, title, url in entries:
            if url in seen or title in seen or not since <= day <= until or _SKIP.search(title):
                continue
            seen.update((url, title))
            if not (_RANGE.search(title) or _TIME.search(title) or _HINT.search(title)):
                continue
            summary = ""
            if remaining:
                remaining -= 1
                try:
                    article = _Page(get(url))
                except (OSError, ValueError, RuntimeError):
                    article = None
                if article:
                    for sentence in re.split(r"(?<=[。！？])|\n+", article.text):
                        text = _clean(sentence)
                        if (len(text) >= 18 and title not in text and not _SKIP.search(text)
                                and (_RANGE.search(text) or _TIME.search(text) or _HINT.search(text))
                                and _relevant(title + " " + text)):
                            summary = text if len(text) <= 104 else text[:103] + "…"
                            break
            if _relevant(title + " " + summary):
                yield dict(original=title, date=day, source=name, url=url,
                           kind="机构动态", summary=summary)
    if errors:
        raise errors[0]


SOURCES = {name: partial(_collect, name) for name in _SITES}
