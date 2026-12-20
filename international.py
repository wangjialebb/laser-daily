"""International agency feeds. Each source is checked and reported independently."""

from datetime import date
from email.utils import parsedate_to_datetime
from functools import partial
from html import unescape
import re
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET


# Direct publisher feeds. ESA migrated from /rssfeed/ to /rss/ in 2026.
FEEDS = {
    "EOS 项目公告":"https://eos-aus.com/feed/",
    "MBDA 项目公告":"https://newsroom.mbda-systems.com/feed/?lang=en",
    "NASA 新闻": "https://www.nasa.gov/feed/",
    "NASA Science": "https://science.nasa.gov/feed/",
    "NASA JPL": "https://www.jpl.nasa.gov/feeds/news/",
    "ESA": "https://www.esa.int/rss/latest-news-homepage.rss",
    "ESA Earth Observation": "https://www.esa.int/rss/earth-observation-programmes.rss",
    "ESA Human Spaceflight": "https://www.esa.int/rss/human-and-robotic-exploration.rss",
    "ESA NAVISP": "https://navisp.esa.int/rss/latest-news",
    "EUSPA": "https://www.euspa.europa.eu/newsroom-events/news/rss.xml",
    "NIST": "https://www.nist.gov/news-events/news/rss.xml",
    "JAXA": "https://global.jaxa.jp/rss/press.rdf",
    "CSA": "https://www.asc-csa.gc.ca/rss/default_eng.xml",
}


def _plain(value):
    # RSS descriptions are frequently CDATA containing HTML, including WordPress embeds.
    value = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", " ", value)
    value = re.sub(r"(?s)</?[a-zA-Z][^>]*>", " ", value)
    return " ".join(unescape(value).split())


def _field(item, *names):
    for name in names:
        for elem in item.findall("{*}" + name):
            value = _plain(" ".join(elem.itertext()))
            if value:
                return value
    return ""


def _link(item, feed):
    for link in item.findall("{*}link"):
        if link.get("rel", "alternate") != "alternate":
            continue
        target = (link.get("href") or link.text or "").strip()
        if target:
            break
    else:
        target = item.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about") or _field(item, "guid", "id")
        if not target.startswith(("https://", "http://")):
            return ""
    parts = urlsplit(urljoin(feed, target))
    if parts.scheme in ("http", "https") and parts.hostname:
        return parts._replace(scheme="https").geturl()
    return ""


def _day(item):
    # Preserve the publisher's calendar date. Use modification time only as a fallback.
    for field in ("pubDate", "published", "date", "updated"):
        stamp = _field(item, field)
        if stamp:
            try:
                if re.match(r"^\d{4}-\d{2}-\d{2}", stamp):
                    return date.fromisoformat(stamp[:10]).isoformat()
                return parsedate_to_datetime(stamp).date().isoformat()
            except (ValueError, TypeError, OverflowError):
                continue
    return ""


def _news(source, since, until, get):
    feed = FEEDS[source]
    response=get(feed)
    try:
        root = ET.fromstring(response)
    except ET.ParseError:
        # Some feeds contain bare ampersands in their link URLs.
        fixed=re.sub(rb"&(?!#\d+;|#x[a-fA-F0-9]+;|amp;|lt;|gt;|quot;|apos;)",b"&amp;",response)
        root=ET.fromstring(fixed)
    # RSS 2.0, RSS 1.0/RDF (JAXA), and Atom, respectively.
    kind = root.tag.rsplit("}", 1)[-1].lower()
    path = {"rss": "{*}channel/{*}item", "rdf": "{*}item", "feed": "{*}entry"}.get(kind)
    if not path:
        raise ValueError(f"{source}: expected an RSS/RDF/Atom feed")
    entries = root.findall(path)
    valid = 0
    for item in entries:
        day = _day(item)
        title = _field(item, "title")
        url = _link(item, feed)
        if not (day and title and url):
            continue
        valid += 1
        if since <= day <= until:
            summary = _field(item, "encoded", "content", "description", "summary")
            yield dict(original=title, date=day, source=source, kind="机构动态",
                       summary=summary[:3500], url=url)
    if not valid:
        raise ValueError(f"{source}: no usable news dates, titles or links")


SOURCES = {name: partial(_news, name) for name in FEEDS}
