"""Inline mobile graphics. Values, dates and titles come only from published records."""
from html import escape
from unicodedata import east_asian_width as eaw

_W=720
_PAPER="#FBF8F0"
_INK="#102D42"
_TEAL="#006F68"
_AMBER="#C38731"
_SILVER="#506779"
_LINE="#D5DCD7"
_TOPICS={"SLR":"卫星激光测距","SDLR":"碎片激光测距","LTT":"激光时频传递","LIDAR":"激光雷达与测高","OPTICAL":"空间光通信与跟踪","HEL":"高能激光与激光武器"}

def _width(s):
    return sum(1 if eaw(c) in ("W","F") else .33 if c in " .,i:jl'|" else .65 if c.isdigit() else .73 for c in s)

def _text(x,y,value,size=26,color=_INK,weight=500,anchor="start",limit=0):
    text=str(value)
    if limit:
        size=min(size,limit/max(_width(text),1))
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size:.1f}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(text)}</text>')

def _line(x1,y1,x2,y2,color=_LINE,width=1.5):
    return f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" fill="none" stroke="{color}" stroke-width="{width}"/>'

def _box(x,y,w,h,color,r=0):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{color}"/>'

def _circle(x,y,r,color):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color}"/>'

def _svg(title,desc,height,shapes):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_W}" height="{height}" viewBox="0 0 {_W} {height}" role="img">'
            f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>'
            +_box(0,0,_W,height,_PAPER,18)
            +'<g font-family="system-ui, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">'
            +''.join(shapes)+'</g></svg>')

def _num(n):
    return f"{n:g}".replace("-","−")

def chart_svg(chart):
    """Zero-anchored bars on a shared linear scale. Keep signed data on either side of zero."""
    rows=[(str(k),float(v)) for k,v in chart["values"]]
    unit=chart.get("unit","")
    label=chart["label"]
    low=min([0.0]+[n for _,n in rows])
    high=max([0.0]+[n for _,n in rows])
    if "F1" in label and not unit and 0<=high<=1:
        high=1.0
    if high==low:
        high=1.0
    name_width=max((_width(k)*25.5 for k,n in rows),default=0)
    left=max(198,min(293,round(name_width+47)))
    right=568
    step=74 if len(rows)<4 else 65
    bottom=91+step*len(rows)
    def pos(v):
        return left+(v-low)/(high-low)*(right-left)
    zero=pos(0)
    shapes=[_box(28,27,7,32,_AMBER,3),
            _text(50,55,label,31,_INK,720,limit=485 if unit else 628),
            _line(28,77,692,77)]
    if unit:
        shapes += [_box(555,18,136,48,"#E4EFE9",11),
                   _text(623,51,unit,26,_TEAL,680,"middle",115)]
    for i,(name,n) in enumerate(rows):
        y=91+(i+.5)*step
        x=pos(n)
        shapes += [_text(28,y+9,name,26,_INK,550,limit=left-45),
                   _box(left,y-9,right-left,18,"#E6EAE3",3)]
        color=_AMBER if n<0 else _TEAL
        if n:
            shapes.append(_box(min(x,zero),y-9,abs(x-zero),18,color))
        else:
            shapes.append(_circle(zero,y,6,_TEAL))
        shapes.append(_text(690,y+10,_num(n),28,_INK,720,"end",109))
    shapes.append(_line(zero,93,zero,bottom-2,_SILVER,2))
    # An explicit origin remains visible even for negative-only or all-zero series.
    shapes.append(_text(zero,bottom+25,"0",21,_SILVER,550,"middle"))
    for n in (low,high):
        if n and abs(pos(n)-zero)>65:
            shapes.append(_text(pos(n),bottom+25,_num(n),21,_SILVER,550,"middle"))
    desc="。".join(f"{k} {_num(n)} {unit}".strip() for k,n in rows)
    return _svg(label,desc,bottom+45,shapes)

def _wrap(text,limit,maxlines):
    lines=[]
    text=" ".join(str(text).split())
    while text and len(lines)<maxlines:
        end=0
        total=0
        for c in text:
            w=_width(c)
            if total+w>limit:
                break
            total+=w
            end+=1
        if end<len(text) and end and text[end] in "。、，！？）】》：":
            end-=1
        if end<len(text) and len(lines)+1==maxlines:
            lines.append(text[:max(1,end-1)].rstrip()+"…")
            break
        lines.append(text[:end])
        text=text[end:].lstrip()
    return lines or [""]

def timeline_svg(x,records):
    """Show the item with the closest dated records in the same research direction."""
    reports=x["kind"]=="观测报告"
    group="例行观测报告" if reports else _TOPICS.get(x["topic"],x["topic"])
    title=group+" · 时间线"
    ordered={r["url"]:r for r in records
             if r.get("topic")==x["topic"] and (r.get("kind")=="观测报告")==reports
             and r.get("date") and r.get("url") and r.get("title")}
    ordered[x["url"]]=x
    entries=sorted(ordered.values(),key=lambda r:(r["date"],r["url"]))
    current=entries.index(x)
    start=max(0,min(current-1,len(entries)-3))
    subset=entries[start:start+3]
    shapes=[_box(28,27,7,32,_AMBER,3),_text(50,55,title,30,_INK,720,limit=460),
            _circle(570,43,8,_TEAL),_text(587,51,"本条资料",23,_TEAL,620),
            _line(28,76,692,76)]
    rows=[]
    y=88
    for item in subset:
        here=item["url"]==x["url"]
        lines=_wrap(item["title"],17.3 if here else 18.6,4 if here else 2)
        h=max(76,len(lines)*34+26)
        if here:
            shapes.append(_box(15,y,690,h,"#E2EFE9",13))
        rows.append((item,here,lines,y+h/2))
        y+=h+6
    if len(rows)>1:
        shapes.append(_line(48,rows[0][-1],48,rows[-1][-1],"#95B4AE",3))
    for item,here,lines,cy in rows:
        ink=_TEAL if here else _INK
        shapes.append(_circle(48,cy,11 if here else 7,_TEAL if here else _AMBER))
        if here:
            shapes.append(_circle(48,cy,4,_PAPER))
        shapes.append(_text(75,cy+8,item["date"].replace("-","."),23,ink if here else _SILVER,650,limit=144))
        for j,line in enumerate(lines):
            shapes.append(_text(235,cy+9+34*(j-(len(lines)-1)/2),line,
                                26 if here else 24,ink,670 if here else 500,limit=452))
    desc="。".join(r["date"]+" "+r["title"] for r in subset)
    return _svg(title,desc,y+11,shapes)

