"""九州图鉴网格管线的公共常量与工具（投影、六边形、读写）。

被 scripts/build_grid.py 及 scripts/grid_*.py 引用，不单独运行。
"""
import json
import math
import re
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
GEO = CLEAN / "geo"
ECON = CLEAN / "econ"
FAC = CLEAN / "facilities"
WON = CLEAN / "wonders"
SOURCES_DIR = ROOT / "data" / "sources"
RAW_DATAV = ROOT / "data" / "raw" / "geo" / "datav_areas_v3"
WEB_DATA = ROOT / "web" / "data"
WEB_MOCK = ROOT / "web" / "data_mock"
REPORT = ROOT / "data" / "grid_report.md"

# 与 scripts/mock_data.py 相同的投影参数
HEX_KM = 25.0
SIZE = HEX_KM / math.sqrt(3)  # 外接圆半径
CELL_AREA = HEX_KM * HEX_KM * math.sqrt(3) / 2  # 约 541.27 平方公里
ORIGIN = (105.0, 36.0)
PROJ = f"+proj=aea +lat_1=25 +lat_2=47 +lat_0={ORIGIN[1]} +lon_0={ORIGIN[0]} +datum=WGS84 +units=km +no_defs"
FWD = Transformer.from_crs("EPSG:4326", PROJ, always_xy=True)
INV = Transformer.from_crs(PROJ, "EPSG:4326", always_xy=True)

SQ3 = math.sqrt(3)


def proj_xy(lon, lat):
    return FWD.transform(lon, lat)


def project_geom(g):
    """经纬度几何 -> Albers 公里坐标几何。"""
    def f(arr):
        x, y = FWD.transform(arr[:, 0], arr[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(g, f)


def axial_xy(q, r):
    """尖顶六边形轴坐标 -> 公里坐标（格心）。"""
    q = np.asarray(q, dtype=float)
    r = np.asarray(r, dtype=float)
    return HEX_KM * (q + r / 2.0), HEX_KM * SQ3 / 2.0 * r


def xy_axial(x, y):
    """公里坐标 -> 所在格子的轴坐标（立方取整），支持数组。"""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    fq = (SQ3 / 3.0 * x - y / 3.0) / SIZE
    fr = (2.0 / 3.0 * y) / SIZE
    fs = -fq - fr
    q = np.round(fq)
    r = np.round(fr)
    s = np.round(fs)
    dq = np.abs(q - fq)
    dr = np.abs(r - fr)
    ds = np.abs(s - fs)
    m1 = (dq > dr) & (dq > ds)
    m2 = ~m1 & (dr > ds)
    q = np.where(m1, -r - s, q)
    r = np.where(m2, -q - s, r)
    return q.astype(np.int64), r.astype(np.int64)


def hex_polygons(xs, ys):
    """批量生成尖顶六边形（顶点角 30°+60°k）。"""
    ang = np.deg2rad(30 + 60 * np.arange(6))
    vx = xs[:, None] + SIZE * np.cos(ang)[None, :]
    vy = ys[:, None] + SIZE * np.sin(ang)[None, :]
    coords = np.stack([vx, vy], axis=-1)
    coords = np.concatenate([coords, coords[:, :1, :]], axis=1)
    return shapely.polygons(coords)


HEX_NEIGHBORS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]


def load_geojson(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(path, obj, compact=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        if compact:
            json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        else:
            json.dump(obj, fh, ensure_ascii=False, indent=1, allow_nan=False)
    return path.stat().st_size


URL_RE = re.compile(r"https?://[^\s，。；;、）)\]\"'<>|]+")


def first_url(text):
    if not isinstance(text, str):
        return None
    m = URL_RE.search(text)
    return m.group(0).rstrip(".,") if m else None


def nnum(v, digits=None):
    """NaN/None -> None；否则转 float（可四舍五入）。"""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return round(f, digits) if digits is not None else f


def truthy(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    if isinstance(v, float) and math.isnan(v):
        return False
    return str(v).strip().lower() in ("true", "1", "yes")


def round_line(coords, nd=1):
    return [[round(float(x), nd), round(float(y), nd)] for x, y in coords]
