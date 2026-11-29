"""地图要素（layers.json）、视角（lenses.json）、来源（sources.json）。"""
import re

import numpy as np
import shapely
from shapely.geometry import LineString, shape

from grid_common import GEO, SOURCES_DIR, first_url, load_geojson, project_geom, round_line
from grid_econ import GDP_W, POP_W
from grid_geo import RELIEF_NOTE, TERRAIN_RULES

SIMPLIFY_KM = {"provinces": 1.2, "border": 1.2, "rivers": 2.0, "nanhai_lines": 0.5}
BANNED_RIVER_WORDS = ["湄公", "布拉马普特拉", "印度河", "恒河", "萨尔温", "伊洛瓦底", "加格拉", "萨普特", "卢希特",
                      "恩梅", "比金", "结雅", "石勒喀"]


def _lines(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    if g.geom_type in ("MultiLineString", "GeometryCollection"):
        out = []
        for x in g.geoms:
            out.extend(_lines(x))
        return out
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return _lines(g.boundary)
    return []


def _coords(lines, min_pts=2):
    out = []
    for ln in lines:
        c = round_line(ln.coords)
        # 去掉相邻重复点
        dd = [c[0]] + [p for a, p in zip(c, c[1:]) if p != a]
        if len(dd) >= min_pts:
            out.append(dd)
    return out


def dash_centerline(poly):
    """十段线在 DataV 里是细长面，取最小外接矩形的中线。"""
    rect = poly.minimum_rotated_rectangle
    c = list(rect.exterior.coords)[:4]
    e = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    ln = [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in e]
    k = int(np.argmin(ln))
    a1 = ((e[k][0][0] + e[k][1][0]) / 2, (e[k][0][1] + e[k][1][1]) / 2)
    o = e[(k + 2) % 4]
    a2 = ((o[0][0] + o[1][0]) / 2, (o[0][1] + o[1][1]) / 2)
    return LineString([a1, a2])


def build_layers():
    prov = load_geojson(GEO / "provinces.geojson")
    pgeoms = [project_geom(shape(f["geometry"])) for f in prov["features"]]
    border = load_geojson(GEO / "border.geojson")
    outline_poly = next(project_geom(shape(f["geometry"])) for f in border["features"] if f["properties"]["kind"] == "outline_polygon")
    outline_line = next(project_geom(shape(f["geometry"])) for f in border["features"] if f["properties"]["kind"] == "outline_line")
    # 省界：所有省界线合并去重，扣掉全国外轮廓（海岸线与国界单独画）
    allb = shapely.union_all(np.array([g.boundary for g in pgeoms], dtype=object))
    inner = allb.difference(outline_line.buffer(0.4))
    inner = shapely.line_merge(inner) if inner.geom_type == "MultiLineString" else inner
    inner = inner.simplify(SIMPLIFY_KM["provinces"], preserve_topology=False)
    prov_lines = _coords(_lines(inner))
    bl = outline_line.simplify(SIMPLIFY_KM["border"], preserve_topology=False)
    border_lines = _coords(_lines(bl))
    # 南海断续线与诸岛
    nh = load_geojson(GEO / "nanhai.geojson")
    dashes, islands, groups = [], [], []
    for f in nh["features"]:
        g = project_geom(shape(f["geometry"]))
        if f["properties"]["kind"] == "dash_line":
            for p in getattr(g, "geoms", [g]):
                dashes.append(round_line(dash_centerline(p).coords))
        else:
            for p in getattr(g, "geoms", [g]):
                rp = p.representative_point()
                islands.append([round(rp.x, 1), round(rp.y, 1)])
            rp = g.centroid
            groups.append({"name": f["properties"]["name"], "xy": [round(rp.x, 1), round(rp.y, 1)]})
    allpts = np.array([p for d in dashes for p in d] + islands)
    pad = 60
    bbox = [round(float(allpts[:, 0].min()) - pad, 1), round(float(allpts[:, 1].min()) - pad, 1),
            round(float(allpts[:, 0].max()) + pad, 1), round(float(allpts[:, 1].max()) + pad, 1)]
    # 河流
    rv = load_geojson(GEO / "rivers.geojson")
    rivers, river_names = [], []
    for f in rv["features"]:
        p = f["properties"]
        name = p.get("name_zh") or ""
        if p.get("name_zh_status") == "unnamed":
            name = ""
        g = project_geom(shape(f["geometry"])).simplify(SIMPLIFY_KM["rivers"], preserve_topology=False)
        for c in _coords(_lines(g)):
            rivers.append({"name": name, "coords": c, "scalerank": p.get("scalerank")})
        if name:
            river_names.append(name)
    npts = {
        "provinces": sum(len(c) for c in prov_lines), "border": sum(len(c) for c in border_lines),
        "rivers": sum(len(r["coords"]) for r in rivers), "nanhai_lines": sum(len(d) for d in dashes),
        "nanhai_islands": len(islands),
    }
    layers = {
        "meta": {
            "crs": "Albers 等积圆锥（公里），与 grid.json 相同",
            "simplify_tolerance_km": SIMPLIFY_KM, "points": npts,
            "sources": {
                "provinces": "DataV.GeoAtlas areas_v3 省级边界（高德数据），合并去重后扣除全国外轮廓",
                "border": "DataV.GeoAtlas 全国外轮廓线（含陆地国界与海岸线，含台湾省、藏南、阿克赛钦）+ 南海断续线",
                "rivers": "Natural Earth 10m 河流中心线，中文名按国内表述修正，无名河段不标注",
                "nanhai_inset": "DataV.GeoAtlas 100000_JD 断续线 + 广东、海南省级面中的南海岛礁",
            },
        },
        "provinces": prov_lines,
        "border": border_lines + dashes,
        "nanhai_inset": {"bbox": bbox, "lines": dashes, "islands": islands, "groups": groups, "label": "南海诸岛"},
        "rivers": rivers,
    }
    return layers, river_names, outline_poly


def check_river_names(names):
    bad = []
    for nm in names:
        if any(b in nm for b in BANNED_RIVER_WORDS):
            bad.append(("境外河名", nm))
        try:
            nm.encode("gb2312")
        except UnicodeEncodeError:
            bad.append(("非简体字或生僻字", nm))
    return bad


# ------------------------------------------------------------------ 视角
SEQ_BLUE = ["#16212c", "#1f3d52", "#2d6272", "#4f8f8a", "#8bbf96", "#d9e5a6"]
SEQ_GOLD = ["#211b12", "#4a3818", "#7f5a1c", "#b88424", "#e2b440", "#fbe08c"]
SEQ_VIOLET = ["#1b1d2e", "#2e3563", "#4a5a96", "#7484c0", "#a9b4dd", "#dfe4f5"]
SEQ_TEAL = ["#18232a", "#1f4048", "#2b6668", "#4b9187", "#87bba6", "#d1e6cf"]
SEQ_ROSE = ["#221a22", "#43283f", "#6d3d5f", "#9c5d7d", "#c88ea2", "#efcfd3"]
SEQ_GREEN = ["#1a2119", "#243d22", "#3b5f2f", "#62823f", "#9fae5c", "#e3dc93"]
SEQ_GREY = ["#1d1f24", "#34373f", "#545862", "#7d818b", "#aeb1b8", "#e4e5e8"]
HYPS = ["#4f7d56", "#8fa86a", "#c2b47a", "#b08f68", "#8c7666", "#b9b4b2", "#f2f2f2"]

SRC_PROV = "31 省（区、市）2025 年统计公报；港澳为特区政府统计机构 2025 年数据；台湾省为台湾地区主计总处数据经中华经济研究院转载"
SRC_PREF = "各地级单元 2025 年统计公报（逐市来源见城市详情）"
SRC_LC = "GLAD 全球土地覆盖 2020（马里兰大学，30m，按约 1.1km 点采样）"
SRC_DEM = "CGIAR-CSI SRTM 90m v4.1（courtesy of CIAT），只发布 25km 格子聚合值"


def _w(weights):
    lab = {"urban": "建成区", "cropland": "耕地", "forest": "林地", "grassland": "草地", "wetland": "湿地",
           "water": "水体", "bare": "荒漠裸地", "snow": "冰雪"}
    return "、".join(f"{lab[k]} {weights[k]:g}" for k in ("urban", "cropland", "forest", "grassland", "wetland", "water", "bare", "snow"))


def build_lenses():
    terr_rule = "；".join(f"{k}：{v}" for k, v in TERRAIN_RULES)
    alloc = ("分摊方法：每个地级单元的值按“格子与该单元相交面积 × 土地权重”分到格子，只分给同省格子；"
             f"人口权重 {_w(POP_W)}；GDP 权重 {_w(GDP_W)}。地级数据缺的单元用“省总量 − 已知地级之和”的残差按同样权重分配"
             "（估算，浮层标“含估算”），最后按省总量校准。格子值是模型分摊结果，不是统计数字。")
    L = [
        ("terrain", "地形", "terrain", "", "category", None, None,
         f"按海拔、起伏和地表覆盖把每格分成平原、丘陵、山地、高原、荒漠、草原、森林、湿地、水域、冰雪、城镇、岛礁。"
         f"判定顺序：{terr_rule}。{RELIEF_NOTE}。", f"{SRC_DEM}；{SRC_LC}"),
        ("landcover", "土地覆盖", "land", "", "category", None, None,
         "每格出现最多的地表覆盖类型。草地含灌丛（数据源不区分）；城镇为遥感建成区，含农村居民点和道路，口径大于官方建设用地统计。",
         SRC_LC),
        ("elevation", "海拔", "elev_m", "米", "linear", HYPS, {"domain": [0, 6000]},
         "每格的平均海拔（格内约 1.85km 高程像元的均值），近海格无海底地形数据。", SRC_DEM),
        ("relief", "地势起伏", "relief_m", "米", "linear", SEQ_ROSE, {"domain": [0, 800]},
         f"格内高程的标准差，数值越大越崎岖。{RELIEF_NOTE}。", SRC_DEM),
        ("cropland", "耕地占比", "crop_pct", "%", "linear", SEQ_GREEN, {"domain": [0, 90]},
         "格内耕地像元占全部陆地像元的比例。", SRC_LC),
        ("builtup", "建成区占比", "built_pct", "%", "log", SEQ_GREY, {"domain": [0.5, 90]},
         "格内遥感建成区像元占全部陆地像元的比例，含农村居民点和道路；对数色阶。", SRC_LC),
        ("pop_density", "人口密度", "pop_density", "人/平方公里", "log", SEQ_BLUE, {"domain": [1, 3000]},
         f"每格分摊人口除以格子面积（约 541 平方公里），对数色阶。人口口径：2025 年末常住人口（台湾省为户籍人口）。{alloc}",
         f"{SRC_PROV}；{SRC_PREF}"),
        ("gdp_density", "GDP 密度", "gdp_density", "万元/平方公里", "log", SEQ_GOLD, {"domain": [10, 100000]},
         f"每格分摊 GDP 除以格子面积，对数色阶。口径：2025 年地区生产总值（当年价）；港澳台按年均汇率折算人民币。{alloc}",
         f"{SRC_PROV}；{SRC_PREF}"),
        ("gdp_pc", "人均 GDP", "pref.gdp_per_capita_yuan", "元", "log", SEQ_VIOLET, {"domain": [25000, 300000]},
         "所在地级单元 2025 年人均地区生产总值；地级缺数据时退回所在省份（浮层标“省级”）。部分城市公报只发布按年平均人口计算的人均值。",
         SRC_PREF),
        ("tertiary", "第三产业占比", "pref.tertiary_share", "%", "linear", SEQ_TEAL, {"domain": [35, 85]},
         "所在地级单元 2025 年第三产业增加值占 GDP 的比重；地级缺数据时退回所在省份。", SRC_PREF),
        ("secondary", "第二产业占比", "prov.secondary_share", "%", "linear", SEQ_ROSE, {"domain": [5, 50]},
         "所在省份 2025 年第二产业增加值占 GDP 的比重（地级公报口径不一，统一用省级）。", SRC_PROV),
        ("primary", "第一产业占比", "prov.primary_share", "%", "linear", SEQ_GREEN, {"domain": [0, 22]},
         "所在省份 2025 年第一产业（农林牧渔）增加值占 GDP 的比重。", SRC_PROV),
        ("urban", "城镇化率", "prov.urbanization_rate", "%", "linear", SEQ_TEAL, {"domain": [40, 92]},
         "所在省份 2025 年末城镇常住人口占常住总人口的比重；港澳台无此口径，显示缺。", SRC_PROV),
        ("income", "人均可支配收入", "prov.disposable_income_per_capita_yuan", "元", "linear", SEQ_GOLD, {"domain": [28000, 92000]},
         "所在省份 2025 年居民人均可支配收入；港澳台无同口径数据，显示缺。", SRC_PROV),
        ("college", "大学学历人口", "prov.college_per_100k", "人/10万人", "linear", SEQ_VIOLET, {"domain": [10000, 42000]},
         "所在省份每 10 万人中大专及以上文化程度人数，口径为 2020 年第七次全国人口普查；不含港澳台。",
         "第七次全国人口普查公报（第六号），国家统计局"),
        ("universities", "高校", "features:university", "", "category", None, None,
         "有普通高校的格子：教育部全国普通高等学校名单 2952 所（本科 1412、高职专科 1540，不含 244 所成人高校）加教育部港澳高校名单 32 所。名单没有校址坐标，高校按名单“所在地”城市的政府驻地落格，所以一个城市的高校都画在同一格；台湾省不在名单内。点城市看本科、专科与双一流数量。",
         "教育部全国普通高等学校名单（截至 2026-06-17）；第二轮双一流建设高校名单（2022）"),
        ("transport", "交通", "features:airport|port|rail_hub", "", "category", None, None,
         "运输机场（2025 年民航局公报所列 270 个 + 港澳台有定期航班的 15 个；2026 年新开航的轮台、蚌埠滕湖、铜仁德江等未计入。机场按名称里的城市归属，所以咸阳、海东、廊坊境内虽有西安咸阳、西宁曹家堡、北京大兴机场，面板里显示为“无”）、主要港口（交通运输部 2025 年口径，坐标为港口所在城市驻地；省级合计行不画点）、八纵八横节点城市（2016 年规划，城市驻地）。",
         "民航局 2025 年机场生产统计公报；交通运输部 2025 年港口吞吐量；中长期铁路网规划（2016）"),
        ("energy", "能源", "features:power|nuclear|hydro_mega", "", "category", None, None,
         "装机 ≥300MW 的电站（WRI 全球电站数据库，约 2019~2020 年口径；2021 年后新建的电站和绝大部分风电、光伏没计入，合计约为国家能源局 2025 年底全国发电装机 38.9 亿千瓦的三分之一，不能当全国装机看），运行核电单独标（中国核能行业协会 2025 年运行机组表），现有装机 ≥5GW 的特大水电单独标（三峡、白鹤滩、溪洛渡、乌东德、向家坝、糯扎渡按运营方官方装机，龙滩现有 4.9GW 不计）；台湾省已停运核电不画。",
         "WRI Global Power Plant Database v1.3；中国核能行业协会 2025 年核电运行情况"),
        ("wonders", "奇观", "features:wonder", "", "category", None, None,
         "按公开名录与可复算规则评选：世界遗产全部、正式设立的国家公园、有官方页面的超级工程、5A 景区按评定年份最早的前 30 个（每省至多 2 个，均为 2007 年首批，只按时间先后取，不代表质量排名；全国 5A 共约 358 家）、双一流学科数前 20 的高校。一格只画一个图标，其余列在奇观详情里。",
         "UNESCO 世界遗产名录；国家林草局；文化和旅游部；教育部；中国政府网"),
        ("clusters", "城市群", "city.clusters", "", "category", None, None,
         "按国家级或省级规划列明的成员给地级单元上色（取第一个所属城市群），部分区县入群的城市也整市上色，详情里标“部分”。未纳入城市群为灰色。",
         "十四五规划纲要城市群表述；各城市群规划文件（逐条见城市详情）"),
        ("specialty", "特色城区", "city.specialty", "", "category", None, None,
         "有官方名单依据的城市主特色：国家先进制造业集群（2022、2024）、集装箱 ≥300 万 TEU 港口、货邮 ≥50 万吨机场、电站装机 ≥15GW、双一流高校 ≥5 所等。没有依据的城市不分配，显示无数据。",
         "工信部国家先进制造业集群名单；交通运输部；民航局；WRI；教育部"),
    ]
    out = []
    for lid, name, field, unit, scale, pal, legend, desc, src in L:
        out.append({"id": lid, "name": name, "field": field, "unit": unit, "scale": scale, "palette": pal,
                    "legend": legend, "description": f"{desc} 口径与来源：{src}。", "source": src})
    return out


# ------------------------------------------------------------------ 来源
DOMAIN = {"geo": "地理底图", "econ": "人口与经济", "facilities": "设施", "wonders": "奇观与城市群"}


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def build_sources():
    out = []
    for fname in ("geo", "econ", "facilities", "wonders"):
        path = SOURCES_DIR / f"{fname}.md"
        if not path.exists():
            continue
        section = ""
        header = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
                header = None
                continue
            if not line.strip().startswith("|"):
                header = None
                continue
            cells = _cells(line)
            if header is None:
                if "名称" in cells and ("URL" in cells or "url" in [c.lower() for c in cells]):
                    header = cells
                continue
            if set("".join(cells)) <= set("-: "):
                continue
            row = dict(zip(header, cells))
            name = row.get("名称", "")
            if not name:
                continue
            url_cell = row.get("URL", "")
            url = first_url(url_cell) or ""
            year = row.get("数据年份", "")
            m = re.search(r"(19|20)\d{2}", year)
            dom = DOMAIN[fname]
            if section and not section.startswith(("清洗", "校验", "水系")):
                sub = re.sub(r"^[一二三四五六七八九十]+、", "", section)
                if fname == "econ":
                    dom = f"{dom} · {sub}"
            out.append({
                "domain": dom, "name": re.sub(r"\s+", " ", name), "org": row.get("发布机构", ""), "url": url,
                "url_text": url_cell if not url else None,
                "year": year or (m.group(0) if m else ""), "basis": row.get("口径/单位", ""),
                "license": row.get("许可或使用说明", ""), "note": row.get("备注", ""),
            })
    for s in out:
        if s["url_text"] is None:
            del s["url_text"]
    # 本项目方法与致谢
    out.insert(0, {
        "domain": "致谢与本页方法", "name": "Elevation: CGIAR-CSI SRTM 90m v4.1, courtesy of CIAT",
        "org": "CGIAR-CSI / CIAT（国际热带农业中心）", "url": "https://srtm.csi.cgiar.org", "year": "2000 年观测，2008 年 v4.1",
        "basis": "海拔、地势起伏两项只发布 25km 六边形格子的聚合值，不发布原始高程栅格",
        "license": "非商业使用；致谢 CIAT；不再分发原始数据", "note": "感谢 CIAT 提供 SRTM 90m 数字高程数据。",
    })
    out.insert(1, {
        "domain": "致谢与本页方法", "name": "25km 六边形网格与人口、GDP 分摊（本页生成方法）", "org": "scripts/build_grid.py",
        "url": "", "year": "2026",
        "basis": "Albers 等积圆锥投影（标准纬线 25°N、47°N，中央经线 105°E），尖顶六边形边心距 12.5km、面积约 541 平方公里",
        "license": "方法说明",
        "note": "格子人口、GDP 是把地级单元统计值按面积 × 土地权重分摊后的模型结果；缺数据的地级单元用省残差估算并标注；逐省误差见 data/grid_report.md。单个格子的数值可能含相邻城市分摊的部分，城市面板用统计值，不加总格子。南海诸岛岛礁的位置与形状以 DataV 边界数据为准：部分南沙岛礁（如永暑礁）不在 DataV 多边形内，主图上没有陆地格，南海诸岛小图按 DataV 要素完整显示。",
    })
    return out
