"""港口清洗：交通运输部《港口货物、集装箱吞吐量》2025 年 1-12 月累计（全国主要港口口径）。

用法：python -I facilities_ports.py <port_pdf> <city_lookup.csv> <out_dir>
解析 pdftotext -layout 文本，按数字右端所在列位置分配到 6 个数据列（空格即缺列）。
输出：
  ports.csv               港口级（表中“其中”行，或省内无分港口时的省级行）
  ports_province_totals.csv 省级合计行（沿海/内河分开）
"""
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

COLS = ["cargo_wan_tons", "cargo_yoy", "foreign_wan_tons", "foreign_yoy", "teu_wan", "teu_yoy"]
PROV = {"辽宁": "辽宁省", "河北": "河北省", "天津": "天津市", "山东": "山东省", "上海": "上海市", "江苏": "江苏省",
        "浙江": "浙江省", "福建": "福建省", "广东": "广东省", "广西": "广西壮族自治区", "海南": "海南省",
        "黑龙江": "黑龙江省", "安徽": "安徽省", "江西": "江西省", "河南": "河南省", "湖北": "湖北省",
        "湖南": "湖南省", "重庆": "重庆市", "四川": "四川省", "贵州": "贵州省", "云南": "云南省"}
# 港口名 -> 用来定坐标的城市（北部湾港含防城港、钦州、北海三港，取钦州）
PORT_CITY = {"宁波舟山": "宁波市", "北部湾港": "钦州市", "南通(沿海)": "南通市", "南通(沿江)": "南通市",
             "嘉兴内河": "嘉兴市", "洋浦": "儋州市", "黄骅": "沧州市"}


def parse(pdf):
    txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    rows, section = [], None
    for page in txt.split("\f"):
        lines = page.splitlines()
        # 用该页第一条 6 列齐全的数据行确定列右端位置
        anchors = None
        for ln in lines:
            nums = list(re.finditer(r"-?\d[\d ]*\d(?:\.\d+)?|-?\d(?:\.\d+)?|…|–", ln))
            if len(nums) == 6 and re.match(r"^\s*\S", ln) and re.search(r"[一-鿿]", ln):
                anchors = [m.end() for m in nums]
                break
        if not anchors:
            continue
        for ln in lines:
            m = re.match(r"^(\s*)((?:\d\.)?(?:其中：)?[一-鿿][一-鿿 \(\)（）]*?[一-鿿\)）])\s{2,}(.*)$", ln)
            if not m:
                continue
            indent, raw_name, rest = m.groups()
            name = re.sub(r"\s+", "", raw_name)
            if name in ("港口", "累计", "货物吞吐量", "自年初", "港口货物、集装箱吞吐量"):
                continue
            vals = {c: None for c in COLS}
            off = len(ln) - len(rest)
            for t in re.finditer(r"-?\d{1,3}(?: \d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?|…|–", rest):
                end = off + t.end()
                j = min(range(6), key=lambda k: abs(anchors[k] - end))
                s = t.group().replace(" ", "")
                vals[COLS[j]] = s
            if name.startswith("1.沿海") or name.startswith("沿海"):
                section = "沿海"
            if name.startswith("2.内河") or name.startswith("内河"):
                section = "内河"
            rows.append(dict(raw=name, indent=len(indent), section=section, **vals))
    return rows


def num(v):
    if v in (None, "…", "–"):
        return None
    return float(v)


def main(pdf, lookup, out):
    out = Path(out)
    rows = parse(pdf)
    lk = pd.read_csv(lookup, dtype=str)
    prov, recs, totals = None, [], []
    for r in rows:
        n = r["raw"]
        if n in ("全国总计",) or n.endswith("合计"):
            totals.append(dict(level="total", name=n.replace("1.", "").replace("2.", ""), province="", section=r["section"],
                               **{c: num(r[c]) for c in COLS}))
            continue
        is_sub = n.startswith("其中：") or (r["indent"] >= 5 and n not in PROV)
        n2 = n.replace("其中：", "")
        if not is_sub and n2 in PROV:
            prov = PROV[n2]
            totals.append(dict(level="province", name=n2, province=prov, section=r["section"],
                               **{c: num(r[c]) for c in COLS}))
            continue
        recs.append(dict(name=n2, province=prov, section=r["section"], **{c: num(r[c]) for c in COLS}))
    tot = pd.DataFrame(totals)
    ports = pd.DataFrame(recs)
    # 省内没有列出分港口的，用省级行代表（天津、上海、重庆、贵州、云南、福建内河等）
    ports["row_kind"] = "port"
    have = set(zip(ports.province, ports.section))
    keep = pd.Series([(p, s) not in have for p, s in zip(tot.province, tot.section)], index=tot.index)
    extra = tot[(tot.level == "province") & keep].copy()
    extra["name"] = extra["name"] + extra.section + "（省级合计，未分港口）"
    extra["row_kind"] = "province_total"
    # 省内列了分港口、但省级合计大于所列港口之和的，差额单独成行，避免地图上看不到
    rem = []
    pt = tot[tot.level == "province"]
    for _, t in pt.iterrows():
        sub = ports[(ports.province == t.province) & (ports.section == t.section)]
        if not len(sub):
            continue
        d_c = (t.cargo_wan_tons or 0) - sub.cargo_wan_tons.fillna(0).sum()
        d_t = (t.teu_wan or 0) - sub.teu_wan.fillna(0).sum() if pd.notna(t.teu_wan) else None
        if d_c >= 1:
            rem.append(dict(name=f"{t['name']}{t.section}其他港口（省级合计减所列港口）", province=t.province,
                            section=t.section, cargo_wan_tons=round(d_c, 1),
                            teu_wan=(round(d_t, 1) if d_t is not None and d_t >= 0.5 else None), row_kind="remainder",
                            remainder_note=f"省级{t.section}合计 {t.cargo_wan_tons:.0f} 万吨，所列港口合计 {sub.cargo_wan_tons.sum():.0f} 万吨"))
    ports = pd.concat([ports, extra.drop(columns=["level"]), pd.DataFrame(rem)], ignore_index=True)
    ports["is_province_total"] = ports.row_kind.isin(["province_total", "remainder"])

    lons, lats, cities, adcs, approx, ph = [], [], [], [], [], []
    for _, r in ports.iterrows():
        base = r["name"].split("（")[0]
        cname = PORT_CITY.get(base, base if base.endswith("市") else base + "市")
        sub = lk[(lk.province == r.province) & (lk.name == cname)] if r.row_kind != "remainder" else lk.iloc[0:0]
        placeholder = False
        if not len(sub):
            sub = lk[(lk.province == r.province) & (lk.level == "province")]
            placeholder = r.province not in ("天津市", "上海市", "重庆市", "北京市")
        s_ = sub.iloc[0]
        lons.append(float(s_.lon)); lats.append(float(s_.lat))
        if placeholder:
            cities.append(""); adcs.append("")
        else:
            cities.append(s_.city_name if isinstance(s_.city_name, str) and s_.city_name else s_["name"])
            adcs.append(s_.city_adcode if isinstance(s_.city_adcode, str) else s_.adcode6)
        approx.append(True); ph.append(placeholder)
    ports["city"], ports["city_adcode"], ports["lon"], ports["lat"], ports["approx"] = cities, adcs, lons, lats, approx
    ports["coord_is_placeholder"] = ph
    ports["coord_note"] = ["省级合计/差额，没有对应的具体港口，坐标仅为省会占位，网页应单独处理（不要当作省会的港口）"
                           if x else "港口所在城市政府驻地坐标，非码头精确位置" for x in ph]
    ports["type"] = ports.section
    ports["source"] = "交通运输部 港口货物、集装箱吞吐量 2025年1-12月 https://xxgk.mot.gov.cn/jigou/zhghs/202601/P020260130498887936897.pdf"
    ports["cargo_basis"] = "港口货物吞吐量（交通运输部全国主要港口口径）"
    # 港澳台：交通运输部表不含
    hk = lk[lk.adcode6 == "810000"].iloc[0]
    mo = lk[lk.adcode6 == "820000"].iloc[0]
    tw = lk[lk.adcode6 == "710000"].iloc[0]
    # 香港：政府统计处《香港统计年刊2026》表11.7 2025 年水运进口 54,824 + 抵港转运 45,262 + 出口 27,256 + 离港转运 42,294
    #       = 169,636 千公吨；表11.6 货柜总吞吐量 12,995 千 TEU。
    hk_cargo_kt = 54824 + 45262 + 27256 + 42294
    extra_rows = [
        dict(name="香港港", province="香港特别行政区", city="香港特别行政区", city_adcode="810000",
             cargo_wan_tons=round(hk_cargo_kt / 10, 1), teu_wan=1299.5, lon=float(hk.lon), lat=float(hk.lat),
             type="沿海", approx=True, coord_is_placeholder=False, coord_note="香港特区政府驻地坐标，非码头精确位置",
             row_kind="region", is_province_total=False,
             cargo_basis="港口货物吞吐量（水运进口+抵港转运+出口+离港转运）",
             source=("香港政府统计处《香港统计年刊2026》(B10100032026AN26) 表11.7、表11.6，存档 data/raw/econ/hk_annual_digest_2026/；"
                     f"表11.7 四项合计 {hk_cargo_kt:,} 千公吨。另：海事处《2025 香港港口统计年报》摘要为 169,637 千公吨（未存档），"
                     "统计处 2026-03-05 新闻稿临时数为 16,960 万公吨，差异为四舍五入/修订")),
        dict(name="澳门港", province="澳门特别行政区", city="澳门特别行政区", city_adcode="820000",
             cargo_wan_tons=18.7, teu_wan=12.0, lon=float(mo.lon), lat=float(mo.lat), type="沿海", approx=True,
             coord_is_placeholder=False, coord_note="澳门特区政府驻地坐标", row_kind="region", is_province_total=False,
             cargo_basis="只含经港口的货柜货物毛重 187,090 公吨（非全部货物），与内地港口货物吞吐量口径不同",
             source="澳门统计暨普查局《澳门特区资料2025年主要指标》(C_MN_PUB_2026_Y)：港口货柜总吞吐量 120,205 TEU、经港口货柜货物毛重 187,090 公吨；存档 data/raw/econ/mo_dsec_2025/"),
        dict(name="台湾省港口", province="台湾省", city="台湾省", city_adcode="710000", lon=float(tw.lon), lat=float(tw.lat),
             type="沿海", approx=True, coord_is_placeholder=True, coord_note="台北坐标占位", row_kind="region",
             is_province_total=False, cargo_basis="", source="缺：未取得可直连下载的官方吞吐量数据，数值留空"),
    ]
    ports = pd.concat([ports, pd.DataFrame(extra_rows)], ignore_index=True)
    ports["data_year"] = 2025
    cols = ["name", "province", "city", "city_adcode", "cargo_wan_tons", "teu_wan", "foreign_wan_tons",
            "cargo_yoy", "teu_yoy", "lon", "lat", "type", "row_kind", "is_province_total", "approx",
            "coord_is_placeholder", "coord_note", "remainder_note", "cargo_basis", "data_year", "source"]
    ports[cols].to_csv(out / "ports.csv", index=False, encoding="utf-8")
    tot["data_year"] = 2025
    tot.to_csv(out / "ports_province_totals.csv", index=False, encoding="utf-8")
    print(tot.to_string())
    print(len(ports), ports.row_kind.value_counts().to_dict())
    print(ports[ports.row_kind != "port"][["name", "cargo_wan_tons", "teu_wan", "city", "coord_is_placeholder"]].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
