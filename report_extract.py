"""Read chart data from the numerical tables of public EDC SLR reports."""
import re
from collections import defaultdict
from html import unescape

_REPORT = re.compile(r"https://edc\.dgfi\.tum\.de/en/mailing-lists/slr-report/no\d+/?$")
_CODE = re.compile(
    r"^(\d{4}) +\w+ +([GRECJ]\d\d)E? +(\d\d/\d\d/\d\d) +(\d\d:\d\d)"
    r" +\d+ +(\d+) +[-+]?\d+(?:\.\d+)? +(\d+(?:\.\d+)?)\b")
_HIT = re.compile(
    r"^(LAG[12]|LAR2|LARS|AJI1|SARL) +(\d{4}) +(\d{4}/\d\d/\d\d) +(\d\d:\d\d)"
    r" +\d+ +[-+.\d]+ *\([^)]*\) +[-+.\d]+ *\([^)]*\) +(\d+(?:\.\d+)?)"
    r" +(\d+) */ *(\d+) +.+? +(\d+)$")
_ARC = re.compile(
    r"^(LAGEOS-[12]) +3-DAY +ARC *\d+ *: *\d{2,4}/(\d\d/\d\d) +\d\d:\d\d +- +"
    r"\d{2,4}/\d\d/\d\d +\d\d:\d\d +(\d+(?:\.\d+)?)$", re.I)
_AVG = re.compile(r"^(\d{4}) +Average +532 +(.+)$", re.I)


def _passes(lines, hit):
    # Each series must describe a single station and spacecraft. Hit-U also gives wavelength.
    groups = defaultdict(dict)
    for line in lines:
        if hit:
            m = _HIT.match(line)
            if not m:
                continue
            sat, station, day, hour, sigma, bad, total, wave = m.groups()
            count = int(total) - int(bad)
            if sat in ("LAG1", "LAG2"):
                sat = "LAGEOS-" + sat[-1]
        else:
            m = _CODE.match(line)
            if not m:
                continue
            station, sat, day, hour, count, sigma = m.groups()
            count, wave = int(count), ""
        if count >= 3:
            groups[station, sat, wave][(day, hour)] = (float(sigma), count)
    choices = [k for k, rows in groups.items() if len(rows) >= 2]
    if not choices:
        return None
    # Choose a well-sampled series, then its four most recent passages.
    key = max(choices, key=lambda k: (
        max(groups[k]), len(groups[k]), sum(p[1] for p in groups[k].values())))
    station, sat, wave = key
    selected = sorted(groups[key].items())[-4:]
    values = [[day[-5:] + " " + hour, v] for (day, hour), (v, _) in selected]
    counts = "、".join(str(row[1]) for _, row in selected)
    if hit:
        label = f"{station} 站 {sat} 拟合后残差 RMS"
        note = f"{wave} nm 波长，采用一桥大学报告的 prec 列。各弧有效标准点数依次为 {counts}。"
    else:
        label = f"{station} 站 {sat} 测距残差标准差"
        note = f"按过站起始时刻列示。各弧有效观测数依次为 {counts}，标准差取自 GOOD 数据。"
    return label, "mm", values, note


def _combined(lines):
    # Blank centre columns are lost in some HTML renderings. Compare only two reported rb values.
    by_station = {}
    for line in lines:
        m = _AVG.fullmatch(line)
        if not m:
            continue
        fields = m[2].split()
        if len(fields) % 2:
            continue
        rb = [float(v) for v in fields[::2] if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", v)]
        if len(rb) == 2:
            by_station[m[1]] = abs(rb[0] - rb[1])
    priority = ["7090", "7105", "7110", "7237"]
    order = [s for s in priority if s in by_station] + sorted(set(by_station) - set(priority))
    if len(order) < 2:
        return None
    values = [[s + " 站", by_station[s]] for s in order[:4]]
    return ("两组平均测距偏差的绝对差", "mm", values,
            "按 532 nm 的 Average 行，取两组有效 rb 之差的绝对值，反映分析结果间的差异。")


def _arcs(lines):
    rows = [m.groups() for line in lines if (m := _ARC.match(line))]
    if len(rows) < 2 or len({r[0] for r in rows}) != 1:
        return None
    values = [[d + " 起", float(rms)] for _, d, rms in rows[:4]]
    note = "按三天弧段的起始日列示，采用报告中的 wtd rms。"
    if len(rows) == 5:
        note = f"按起始日列出前四个三天弧段。第五弧段自 {rows[4][1]} 起，结果为 {rows[4][2]} cm。"
    return rows[0][0] + " 测距残差加权均方根", "cm", values, note


def extract(item, get):
    """Return one provenance-linked series, or None for a missing/unsupported report."""
    url = item.get("url", "")
    if not _REPORT.fullmatch(url) or item.get("kind") != "观测报告":
        return None
    try:
        page = get(url).decode("utf-8", errors="replace")
    except (OSError, ValueError, RuntimeError, AttributeError):
        return None
    page = re.sub(r"<(?:br\b|/p\b|/tr\b|/div\b|/pre\b)[^>]*>", "\n", page, flags=re.I)
    page = unescape(re.sub(r"<[^>]+>", " ", page)).replace("−", "-")
    lines = [" ".join(s.split()) for s in page.splitlines() if s.strip()]
    if "GNSS Quick-Look Residual Analysis" in page and "GOOD" in page and "STD" in page:
        result = _passes(lines, False)
    elif "post-fit scattering rms (mm)" in page and "prec" in page:
        result = _passes(lines, True)
    elif "ILRS Combined Range Bias Report" in page and "Range bias (mm)" in page:
        result = _combined(lines)
    elif "wtd rms" in page.lower() and "(cm)" in page.lower():
        result = _arcs(lines)
    else:
        return None
    if not result:
        return None
    label, unit, values, note = result
    return dict(key=url, label=label, unit=unit, values=values, note=note)

