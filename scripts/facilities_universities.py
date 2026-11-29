"""高校清洗：教育部《全国普通高等学校名单》（截至2026年6月17日）全部普通高校（本科 1412 + 高职专科 1540 = 2952）+ 港澳名单 + 985/211/双一流标记。
不含附件 2 成人高等学校（244 所）。2026-11-29 起收录专科，之前只收本科，网页“高校”数因此偏少。

用法：
python -I facilities_universities.py <raw_facilities_dir> <clean_facilities_dir>

坐标：OSM Nominatim 在本机网络不可达，全部用学校所在地（名单“所在地”列）的政府驻地坐标兜底，approx=true。
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

RENAMES_DFC = {"上海体育学院": "上海体育大学"}  # 2023 年更名，名单为 2022 年口径
# 211/985 名单是 2005/2006 年口径，以下名字在 2026 名单中拆成两个独立办学单位
SPLIT_211 = {
    "中国石油大学": ["中国石油大学（北京）", "中国石油大学（华东）"],
    "中国地质大学": ["中国地质大学（北京）", "中国地质大学（武汉）"],
    "中国矿业大学": ["中国矿业大学", "中国矿业大学（北京）"],
}
MILITARY = {"第二军医大学", "第四军医大学", "国防科学技术大学", "国防科技大学", "海军军医大学", "空军军医大学"}


def html_text(p):
    t = Path(p).read_bytes().decode("utf-8", "ignore")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t.replace("&nbsp;", " "))


def names_from_list_page(p, start_kw, end_kw):
    x = html_text(p)
    i = x.find(start_kw, x.find("内容概述"))
    seg = x[i + len(start_kw): x.find(end_kw, i)]
    return [s for s in seg.split(" ") if s and not s.startswith("注") and "名单" not in s and ("大学" in s or "学院" in s or "学校" in s)]


def load_lookup(path):
    lk = pd.read_csv(path, dtype=str)
    return lk


# 名单“所在地”写法和查表名对不上的（2026-11-29 补，收录专科后出现）
# 新星市（兵团十三师，2021 年设）DataV 边界里没有，归所在的哈密市
PLACE_FIX = {"临夏州": "622900", "可克达拉市": "659008", "昆玉市": "659009", "双河市": "659007",
             "胡杨河市": "659010", "新星市": "650500"}
BINGTUAN_SEAT = {"659007": ("双河市", 82.3537, 44.8405), "659008": ("可克达拉市", 80.6358, 43.6832),
                 "659009": ("昆玉市", 79.2874, 37.208), "659010": ("胡杨河市", 84.8276, 44.6929)}


def locate(lk, prov, place):
    if place in PLACE_FIX:
        m = lk[lk.adcode6 == PLACE_FIX[place]]
        if len(m):
            r = m.iloc[0]
            how = "city_seat_host_unit" if place == "新星市" else "city_seat"
            return r.city_adcode, r.city_name, float(r.lon), float(r.lat), how, r.province
        if PLACE_FIX[place] in BINGTUAN_SEAT:  # 查表里没有的兵团师市，用 DataV 中心点
            nm, lon, lat = BINGTUAN_SEAT[PLACE_FIX[place]]
            return PLACE_FIX[place], nm, lon, lat, "city_seat", "新疆维吾尔自治区"
    sub = lk[lk.province == prov]
    for cand in (place, place + "市"):
        m = sub[sub.name == cand]
        if len(m):
            r = m.iloc[0]
            return r.city_adcode, r.city_name, float(r.lon), float(r.lat), "city_seat", r.province
    for cand in (place, place + "市"):
        m = lk[(lk.name == cand) & (lk.city_adcode.notna())]
        if len(m) == 1:  # 学校所在地跨省（如河北工业大学在天津）
            r = m.iloc[0]
            return r.city_adcode, r.city_name, float(r.lon), float(r.lat), "city_seat_other_province", r.province
    m = sub[sub.level == "province"]
    if len(m):
        r = m.iloc[0]
        return "", "", float(r.lon), float(r.lat), "province_seat_fallback", r.province
    return "", "", None, None, "missing", ""


def main(raw, clean):
    raw, clean = Path(raw), Path(clean)
    lk = load_lookup(clean / "_city_lookup.csv")

    # --- 教育部名单 ---
    df = pd.read_excel(raw / "moe_univ/W020260618416094865984.xls", header=None, engine="xlrd")
    title = str(df.iloc[1, 0]).replace("\n", "")
    prov = None
    recs = []
    for _, r in df.iloc[3:].iterrows():
        c0 = str(r[0])
        m = re.match(r"^(.+?)（(\d+)所）$", c0)
        if m:
            prov = m.group(1)
            continue
        if str(r[5]) not in ("本科", "专科"):
            continue
        recs.append(dict(code=str(r[2]).strip(), name=str(r[1]).strip(), province=prov, level=str(r[5]),
                         place=str(r[4]).strip(), authority=str(r[3]).strip(),
                         remark="" if pd.isna(r[6]) else str(r[6]).strip()))
    print("title:", title, "普通高校行数:", len(recs), "本科:", sum(r["level"] == "本科" for r in recs))

    # --- 985 / 211 ---
    l211 = names_from_list_page(raw / "moe_211_985/t20051223_82762_211.html", "“211工程”学校名单", "点击右上角")
    l985 = names_from_list_page(raw / "moe_211_985/t20061206_128833_985.html", "“985工程”学校名单", "点击右上角")
    print("211 名单条数", len(l211), "985 名单条数", len(l985))

    def expand(lst):
        out = set()
        for n in lst:
            out.update(SPLIT_211.get(n, [n]))
        return out

    s211, s985 = expand(l211), expand(l985)

    # --- 双一流（第二轮）---
    txt = subprocess.run(["pdftotext", "-layout", str(raw / "moe_dfc/W020220214318455516037.pdf"), "-"],
                         capture_output=True, text=True).stdout
    body = txt[txt.find("（按学校代码排序）") + 9:]
    body = re.sub(r"\n\s*-?\s*\d+\s*-?\s*\n", "\n", body)
    entries = {}
    cur = None
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^([^：:、]{2,20}?)：(.*)$", s)
        if m and ("大学" in m.group(1) or "学院" in m.group(1)):
            cur = m.group(1)
            entries[cur] = m.group(2)
        elif cur:
            entries[cur] += s
    dfc = {}
    for n, subj in entries.items():
        n2 = RENAMES_DFC.get(n, n)
        if "自主确定" in subj:
            dfc[n2] = None
        else:
            dfc[n2] = len([x for x in subj.split("、") if x.strip()])
    print("双一流高校条数", len(entries))

    names = {r["name"] for r in recs}
    unmatched = {
        "211": sorted(s211 - names - MILITARY),
        "985": sorted(s985 - names - MILITARY),
        "dfc": sorted(set(dfc) - names - MILITARY),
    }
    print("未匹配（非军队）:", unmatched)

    out = []
    for r in recs:
        acode, cname, lon, lat, how, seat_prov = locate(lk, r["province"], r["place"])
        n = r["name"]
        out.append(dict(
            code=r["code"], name=n, province=r["province"], seat_province=seat_prov, city=r["place"], city_adcode=acode,
            level=r["level"], is_985=n in s985, is_211=n in s211, is_double_first_class=n in dfc,
            dfc_discipline_count=(None if (n not in dfc or dfc[n] is None) else dfc[n]),
            dfc_self_determined=(n in dfc and dfc[n] is None),
            authority=r["authority"], remark=r["remark"],
            lon=lon, lat=lat, approx=True, coord_method=how, source_list="教育部全国普通高等学校名单2026",
        ))
    # --- 港澳（教育部港澳高校名单）---
    hk = names_from_list_page(raw / "moe_hkmo/t20240619_1136588.html", "依笔画排序）", "注：")
    mo = names_from_list_page(raw / "moe_hkmo/t20240619_1136589.html", "更新）", "注：")
    for lst, prov, code6 in ((hk, "香港特别行政区", "810000"), (mo, "澳门特别行政区", "820000")):
        m = lk[lk.adcode6 == code6].iloc[0]
        for n in lst:
            out.append(dict(code="", name=n, province=prov, seat_province=prov, city=prov, city_adcode=code6, level="港澳高校",
                            is_985=False, is_211=False, is_double_first_class=False, dfc_discipline_count=None,
                            dfc_self_determined=False,
                            authority="", remark="", lon=float(m.lon), lat=float(m.lat), approx=True,
                            coord_method="region_seat", source_list="教育部港澳高等学校名单"))
    print("香港", len(hk), "澳门", len(mo))

    cols = ["code", "name", "province", "seat_province", "city", "city_adcode", "level", "is_985", "is_211",
            "is_double_first_class", "dfc_discipline_count", "dfc_self_determined", "authority", "remark", "lon", "lat",
            "approx", "coord_method", "source_list", "data_year"]
    o = pd.DataFrame(out)
    o["dfc_discipline_count"] = o.dfc_discipline_count.astype("Int64")
    # province = 教育部名单所属省份（主管/统计口径）；seat_province = 学校所在地实际所在省份（坐标所在省）。
    # 两者不同的学校按省汇总用 province，按格子汇总用坐标，会对不上，网页需注意。
    o["data_year"] = 2026
    o = o[cols]
    print("province 与 seat_province 不一致:", o[o.province != o.seat_province][["name", "province", "seat_province", "city"]].values.tolist())
    o.to_csv(clean / "universities.csv", index=False, encoding="utf-8")

    # 双一流学科数代替科研经费（奇观用）
    d = o[o.is_double_first_class].copy()
    d["rank_basis"] = d.dfc_discipline_count.fillna(999).astype(int)
    d = d.sort_values(["rank_basis", "code"], ascending=[False, True])
    d[["name", "province", "seat_province", "city", "dfc_discipline_count", "dfc_self_determined", "is_985", "is_211"]].assign(
        data_year=2022,
        note="教育部第二轮双一流建设学科数（2022）；北京大学、清华大学自主确定建设学科，dfc_discipline_count 留空、dfc_self_determined=True，排首位"
    ).to_csv(clean / "universities_dfc_ranking.csv", index=False, encoding="utf-8")

    # 省级覆盖汇总（含港澳台）
    provs = list(dict.fromkeys([r["province"] for r in recs])) + ["香港特别行政区", "澳门特别行政区", "台湾省"]
    rows = []
    for p in provs:
        s = o[o.province == p]
        rows.append(dict(province=p, n_rows=len(s), n_benke=int((s.level == "本科").sum()), n_zhuanke=int((s.level == "专科").sum()),
                         n_985=int(s.is_985.sum()), n_211=int(s.is_211.sum()), n_dfc=int(s.is_double_first_class.sum()),
                         status=("缺：教育部名单不含台湾地区高校，未收录" if p == "台湾省" else "ok")))
    pd.DataFrame(rows).assign(data_year=2026).to_csv(clean / "universities_province_summary.csv", index=False, encoding="utf-8")
    print(o.level.value_counts().to_dict(), "985:", int(o.is_985.sum()), "211:", int(o.is_211.sum()),
          "dfc:", int(o.is_double_first_class.sum()), "coord:", o.coord_method.value_counts().to_dict())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
