"""Find adjacent optical applications without changing the three SLR research categories."""
import json
import re
from urllib.parse import urlencode, urljoin
from academic import _crossref_entry

LABELS={"LIDAR":"激光雷达与测高","OPTICAL":"空间光通信与跟踪","HEL":"高能激光与激光武器"}
OFFICIAL={"英国政府公告","EOS 项目公告","MBDA 项目公告","美国海军研究实验室"}
CN=r"激光测高|激光雷达|单光子测距|单光子三维|光子计数测距|星地光通信|激光通信|星地激光链路|星间光通信"
SPECIAL=r"single photon|photon counting|time of flight|photon timing|space ?borne|satellite|lunar|planetary|long range|full waveform|time correlated|atmospheric|altimet|doppler wind|aerosol|spad\b|单光子|光子计数|星载|星上|卫星|深空|测高|测风|云层|气溶胶|光子回波|高光谱|全波形|远距|大气"
INSTRUMENT=r"calibrat|validation|accuracy|pointing|retrieval|noise|geolocat|photon|receiver|timing|bias|altimeter|laser radar|detector|profil|ranging|cloud|flight|instrument|correction|performance|evaluation|标定|检验|精度|光子|反演|仪器|发射|升空|探测|校准|校正|试验|测距|测高|雷达"
IGNORE=r"autonomous driving|self driving|automotive|vehicular|vehicle detection|traffic|indoor positioning|lidar odometry|point cloud segmentation|smartphone|medical imaging|bathroom|forestry inventory|自动驾驶|无人驾驶|车载|道路交通|征稿|招聘|撤稿|retract|withdrawn|conference announcement|erratum|correction to:"
DEFENCE=r"dragon ?fire|iron beam|laser (?:weapon|directed energy)|high (?:power|energy) lasers?\b|激光武器|高能激光系统"
COMM=r"optical communication|optical (?:ground station|downlink|feeder link|satellite link)|laser communication|free space optical|lasercom\b|optical intersatellite|激光通信|光通信|光学地面站|空间光链路|星地激光链路|光学链路"
SPACE=r"satellite|spacecraft|deep space|space to ground|ground to space|spaceborne|earth orbit|lunar|inter satellite|intersatellite|\bleo\b|\bgeo\b|星间|卫星|星地|星载|地月|深空|空间站|低轨|高轨"
TRACK=r"beam wander|acquisition|adaptive optics|turbulence|pointing|tracking|wavefront|atmospheric|optical ground station|in orbit|demonstrat|field trial|beacon|downlink|testbed|激光通信|在轨|捕获|信标|跟踪|验证|指向|大气|湍流|自适应光学|地面站"

def classify(item,head,doc):
    has=lambda pattern,text=head: re.search(pattern,text,re.I)
    if has(IGNORE) or has(r"satellite laser ranging|lunar laser ranging|space debris laser ranging|optical time transfer|laser time transfer|卫星激光测距|激光测月|激光时频传递|碎片激光测距"):
        return None
    if has(r"understory|vegetation cover|stem density|forest biomass|crop yield|climate trend|land use classification|habitat mapping") and not has(r"photon (?:denois|filter)|sensor calibration|ranging precision"):
        return None
    if has(r"earthcare") and not has(r"\batlid\b|lidar|laser|calibration|altimetry|height error|激光") and not has(r"\batlid\b",doc):
        return None
    if item["source"] in OFFICIAL and has(DEFENCE,head+" "+doc[:300]):
        return "HEL"
    if has(r"quantum key|密钥分发|加密|terrestrial laser scanning|object detection for|beam weapon|unmanned aerial|uav |mobile robot"):
        return None
    if has(r"laser altimeter|laser altimetry|激光测高|星载.{0,8}激光雷达|光子计数测距|单光子测距"):
        return "LIDAR"
    if has(r"(?:icesat ?2|atl03|atl06|atl08|\bgedi\b|earthcare|\batlid\b|\bcaliop\b|\bcalipso\b)") and has(INSTRUMENT) and has(r"laser|lidar|photon|altimet|激光|光子|atlid",doc):
        return "LIDAR"
    if has(r"\blidar\b|laser radar|激光雷达|单光子三维|single photon (?:imaging|ranging)") and has(SPECIAL) and has(INSTRUMENT):
        return "LIDAR"
    if has(COMM) and has(SPACE,head+" "+doc[:250]) and has(TRACK) and not has("allocation|routing|schedul|capacity analysis|resource management|path planning|network topology|investor"):
        return "OPTICAL"
    if has(r"adaptive optics|wavefront sensing|自适应光学|波前探测") and has(SPACE) and has(COMM,doc):
        return "OPTICAL"

def explain(category,content):
    if category=="HEL":
        return ["激光武器","高能激光","项目动态"],"此处关注公开项目的工程进展。其光电跟踪和大气传播问题与地面测距有关，项目指标与 SLR 测距精度不可直接比较。"
    if category=="OPTICAL":
        if re.search("turbulence|wavefront|adaptive optics|湍流|自适应光学|波前",content,re.I):
            return ["自适应光学","大气传播"],"星地光链路与 SLR 都会受到湍流和波前畸变的影响，可对照光束传播与接收稳定性研究。"
        return ["星地光链路","光学跟踪"],"光通信和激光测距都涉及光束指向、目标捕获和光学跟踪。通信速率与测距精度分属不同观测指标。"
    if re.search("ICESat|GEDI|laser altimet|激光测高|星载测高",content,re.I):
        return ["星载测高","飞行时间"],"激光测高与 SLR 都需标定脉冲飞行时间、系统延迟和指向误差，地表散射回波与星载角反射器回波的形态不同。"
    if re.search("single.photon|SPAD|photon.count|单光子|光子计数",content,re.I):
        return ["单光子探测","弱回波"],"单光子探测中的背景噪声、计时偏差和回波筛选同样影响 SLR 弱信号观测。"
    return ["激光雷达","大气传播"],"激光雷达与卫星测距都依赖大气中的激光传播。可关注回波、背景光和仪器标定对测量结果的影响。"

def crossref(since,until,get):
    seen=set()
    errors=[]
    for term in ("single photon counting lidar ranging","spaceborne laser altimeter geolocation calibration",
            "satellite optical communication adaptive optics pointing tracking","ICESat-2 photon denoising",
            "EarthCARE ATLID lidar calibration","long range single photon laser radar"):
        params={"query.bibliographic":term,"filter":f"from-pub-date:{since},until-pub-date:{until}","rows":60}
        try:
            result=json.loads(get("https://api.crossref.org/works?"+urlencode(params)))
            for work in result["message"]["items"]:
                row=_crossref_entry(work,since,until)
                if row and row["doi"].lower() not in seen:
                    seen.add(row["doi"].lower())
                    yield row
        except (OSError, ValueError, KeyError) as exc:
            errors.append(str(exc)[:50])
    if errors: raise RuntimeError("应用论文检索部分失败 "+errors[0])

def uk(since,until,get):
    params={"q":"laser weapon","count":35,"filter_format":"press_release","fields":["link","title","description","public_timestamp"]}
    result=json.loads(get("https://www.gov.uk/api/search.json?"+urlencode(params,doseq=True)))
    for x in result["results"]:
        day=x.get("public_timestamp","")[:10]
        if since<=day<=until and x.get("link","").startswith("/government/news/") and x.get("title"):
            yield dict(original=x['title'],source="英国政府公告",url=urljoin("https://www.gov.uk",x['link']),
                       date=day,kind="机构动态",summary=x.get("description") or "")

SOURCES={"激光应用论文 · Crossref":crossref,"英国政府公告":uk}

