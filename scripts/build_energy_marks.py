"""能源视角的命名标注：运行核电站与 ≥5GW 特大水电站，输出 web/data/energy_marks.json。

只读 data/clean/facilities/power_plants.csv，不改动 grid.json。
同一位置（同一格）的几座电站在前端合并成一个标注。
特大水电站在 WRI 数据库里只有英文名，这里补通用中文名（只是译名，不涉及数字）。

运行：.venv/bin/python -I scripts/build_energy_marks.py
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_common import FAC, WEB_DATA, proj_xy  # noqa: E402

ZH = {
    "Three Gorges Dam": "三峡水电站",
    "Baihetan Dam": "白鹤滩水电站",
    "Xiluodu": "溪洛渡水电站",
    "Xiangjiaba": "向家坝水电站",
    "Longtan": "龙滩水电站",
    "Nuozhadu": "糯扎渡水电站",
}
T = lambda v: str(v).strip().lower() in ("true", "1")  # noqa: E731

out = []
for r in csv.DictReader(open(FAC / "power_plants.csv", encoding="utf-8")):
    nuke, hydro = T(r["is_nuclear_operating"]), T(r["is_mega_hydro"])
    if not (nuke or hydro):
        continue
    name = r["name_zh"] or ZH.get(r["name"]) or r["name"]
    x, y = proj_xy(float(r["lon"]), float(r["lat"]))
    cap_src = r["capacity_source"] or ""
    if cap_src.startswith("WRI"):
        cap_src = "WRI GPPD v1.3（最后更新 2021 年，之后的投产与扩容未反映）"
    out.append({
        "name": name,
        "name_src": r["name"],
        "kind": "nuclear" if nuke else "hydro_mega",
        "three_gorges": T(r["is_three_gorges"]),
        "capacity_mw": round(float(r["capacity_mw"]), 1) if r["capacity_mw"] else None,
        "capacity_note": cap_src,
        "lonlat": [round(float(r["lon"]), 4), round(float(r["lat"]), 4)],
        "approx": T(r["approx"]),
        "xy": [round(x, 1), round(y, 1)],
        "city": r["city"],
        "province": r["province"],
        "source_url": r["source_url"],
    })
out.sort(key=lambda d: (d["kind"], -(d["capacity_mw"] or 0)))
(WEB_DATA / "energy_marks.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(out), "marks;", sum(d["kind"] == "nuclear" for d in out), "nuclear,", sum(d["kind"] == "hydro_mega" for d in out), "hydro")
