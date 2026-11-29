"""机场清洗：民航局《2025年全国民用运输机场生产统计公报》吞吐量排名表 + OurAirports 坐标/IATA。

用法：python -I facilities_airports.py <raw_facilities_dir> <clean_facilities_dir> [manual_map.csv]
匹配：机场名“城市/机场”转拼音，与 OurAirports 中国机场的英文名、所在城市比对打分；
      manual_map.csv（caac_name,ident）用于人工核对后的覆盖。
"""
import csv
import re
import sys
from pathlib import Path

import pandas as pd
from pypinyin import lazy_pinyin

POLYPHONE = {"重庆": "chongqing", "厦门": "xiamen", "长沙": "changsha", "长春": "changchun", "蚌埠": "bengbu",
             "六盘水": "liupanshui", "大理": "dali", "乐山": "leshan", "长治": "changzhi", "长白山": "changbaishan",
             "长海": "changhai", "朝阳": "chaoyang", "沙市": "shashi", "番禺": "panyu", "单县": "shanxian",
             "黄平": "huangping", "宜春明月山": "yichunmingyueshan", "大同": "datong", "长江": "changjiang"}


def py(s):
    for k, v in POLYPHONE.items():
        s = s.replace(k, "|" + v + "|")
    parts = []
    for seg in s.split("|"):
        if re.fullmatch(r"[a-z]+", seg):
            parts.append(seg)
        else:
            parts.append("".join(lazy_pinyin(seg)))
    return "".join(parts)


def norm(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def main(raw, clean, manual=None):
    raw, clean = Path(raw), Path(clean)
    x = pd.read_excel(raw / "caac_airports/P020260226360830390937.xlsx", header=None)
    total = x.iloc[4]
    data = x.iloc[5:]
    data = data[data[0].notna() & ~data[0].astype(str).str.startswith("注")]
    note = [str(v) for v in x[0] if str(v).startswith("注")]
    rows = []
    for _, r in data.iterrows():
        rows.append(dict(name=str(r[0]).strip(), pax_rank=r[1], passengers=r[2], cargo_tons=r[6], movements=r[10]))
    print("排名表机场数", len(rows), "注：", note)
    # 公报注：已颁证尚未通航
    for n in ("铜仁/德江", "蚌埠/滕湖"):
        rows.append(dict(name=n, pax_rank=None, passengers=None, cargo_tons=None, movements=None,
                         remark="已颁证尚未正式通航（排名表注）"))

    oa = pd.read_csv(raw / "ourairports/airports.csv", keep_default_na=False)
    cn = oa[(oa.iso_country == "CN") & oa.type.isin(["large_airport", "medium_airport", "small_airport"])].copy()
    cn["nn"] = cn.name.map(norm)
    cn["nm"] = cn.municipality.map(norm)
    cn["nk"] = cn.keywords.map(norm)
    manual_map, manual_iata = {}, {}
    if manual and Path(manual).exists():
        for r in csv.DictReader(open(manual, encoding="utf-8")):
            manual_map[r["caac_name"]] = r["ident"]
            if r.get("iata_override"):
                manual_iata[r["caac_name"]] = (r["iata_override"], r.get("note", ""))

    out = []
    for r in rows:
        city, _, ap = r["name"].partition("/")
        pc, pa = py(city), py(ap) if ap else ""
        best, score = None, 0
        if r["name"] in manual_map:
            m = oa[oa.ident == manual_map[r["name"]]]
            if len(m):
                best, score = m.iloc[0], 9
        if best is None:
            for _, c in cn.iterrows():
                s = 0
                if pa and pa in c.nn:
                    s += 3
                if pa and pa in c.nk:
                    s += 2
                if pc and (pc in c.nn or pc in c.nm):
                    s += 2
                if c.iata_code:
                    s += 0.5
                if c.type != "small_airport":
                    s += 0.2
                if s > score:
                    best, score = c, s
        rec = dict(name=r["name"], iata="", icao="", oa_ident="", oa_name="", city=city,
                   passengers_wan=None if pd.isna(r["passengers"]) else round(float(r["passengers"]) / 1e4, 2),
                   cargo_tons=None if pd.isna(r["cargo_tons"]) else round(float(r["cargo_tons"]), 1),
                   movements=None if pd.isna(r["movements"]) else int(r["movements"]),
                   pax_rank=r["pax_rank"], lon=None, lat=None, match_score=score, remark=r.get("remark", ""))
        if best is not None and score >= 4.5:
            rec.update(iata=best.iata_code, icao=best.icao_code or best.gps_code, oa_ident=best.ident,
                       oa_name=best["name"], lon=float(best.longitude_deg), lat=float(best.latitude_deg),
                       oa_region=best.iso_region)
        elif best is not None:
            rec.update(cand_ident=best.ident, cand_name=best["name"])
        out.append(rec)
    o = pd.DataFrame(out)
    for n, (code, note_) in manual_iata.items():
        o.loc[o.name == n, "iata"] = code
        o.loc[o.name == n, "remark"] = note_
    o.to_csv(clean / "_airports_match_debug.csv", index=False, encoding="utf-8")
    print("匹配成功", int(o.lon.notna().sum()), "/", len(o))

    # 省份、城市代码：按城市名前缀在区划表里找，多候选取离机场最近的
    lk = pd.read_csv(clean / "_city_lookup.csv", dtype={"adcode6": str, "city_adcode": str, "prov_adcode": str})
    lk = lk[(lk.level != "province") | (lk.city_adcode == lk.adcode6)]
    lk = lk[~lk.prov_adcode.isin(["710000", "810000", "820000"])]
    provs, cadc, approx = [], [], []
    for i, r in o.iterrows():
        c = lk[lk.name.str.startswith(r.city)]
        if len(c) > 1:
            cc = c[c.level == "city"]
            c = cc if len(cc) else c
        if len(c) > 1 and pd.notna(r.lon):
            d = (c.lon.astype(float) - r.lon) ** 2 + (c.lat.astype(float) - r.lat) ** 2
            c = c.loc[[d.idxmin()]]
        if not len(c) and pd.notna(r.lon):  # 名称查不到（如建三江），取最近的县级驻地
            d = (lk.lon.astype(float) - r.lon) ** 2 + (lk.lat.astype(float) - r.lat) ** 2
            c = lk.loc[[d.idxmin()]]
        if len(c):
            provs.append(c.iloc[0].province)
            cadc.append(c.iloc[0].city_adcode)
            if pd.isna(r.lon):
                o.at[i, "lon"], o.at[i, "lat"] = float(c.iloc[0].lon), float(c.iloc[0].lat)
                approx.append(True)
                o.at[i, "remark"] = ((r.remark or "") + "；OurAirports 无此机场，坐标用所在市县政府驻地").strip("；")
            else:
                approx.append(False)
        else:
            provs.append("")
            cadc.append("")
            approx.append(pd.isna(r.lon))
    o["province"], o["city_adcode"], o["approx"] = provs, cadc, approx
    cols = ["name", "iata", "icao", "city", "province", "city_adcode", "passengers_wan", "cargo_tons", "movements",
            "pax_rank", "lon", "lat", "approx", "oa_ident", "oa_name", "remark", "data_year"]
    o["data_year"] = 2025
    o = o[cols]
    o.to_csv(clean / "airports.csv", index=False, encoding="utf-8")
    print("机场数", len(o), "旅客合计(万人次)", round(o.passengers_wan.sum(), 1), "货邮合计(吨)", round(o.cargo_tons.sum(), 1))
    print("排名表合计 旅客", total[2], "货邮", total[6])
    print("无省份", o[o.province == ""].name.tolist(), "approx", o[o.approx].name.tolist())
    print("重复 ident", o[o.oa_ident.notna() & o.duplicated("oa_ident", keep=False)].name.tolist())

    # 港澳台机场：民航局公报不含。坐标/代码取 OurAirports；只收有 IATA 代码、有定期航班的民用机场
    #（Pingtung Air Force Base North 等无 IATA 的军用机场不收）。中文名按 IATA 对照（ZH 表）。
    reg = {"HK": "香港特别行政区", "MO": "澳门特别行政区", "TW": "台湾省"}
    ZH = {"KNH": ("金门机场", "金门县"), "LZN": ("马祖南竿机场", "连江县"), "MFK": ("马祖北竿机场", "连江县"),
          "TTT": ("台东机场", "台东县"), "KHH": ("高雄机场", "高雄市"), "CYI": ("嘉义机场", "嘉义县"),
          "KYD": ("兰屿机场", "台东县"), "RMQ": ("台中机场", "台中市"), "TNN": ("台南机场", "台南市"),
          "MZG": ("澎湖马公机场", "澎湖县"), "TSA": ("台北松山机场", "台北市"), "TPE": ("桃园机场", "桃园市"),
          "HUN": ("花莲机场", "花莲县"), "HKG": ("香港国际机场", "香港特别行政区"), "MFM": ("澳门国际机场", "澳门特别行政区")}
    h = oa[oa.iso_country.isin(reg) & oa.type.isin(["large_airport", "medium_airport"]) & (oa.scheduled_service == "yes")
           & (oa.iata_code != "")]
    h = pd.DataFrame(dict(name=h.iata_code.map(lambda c: ZH[c][0]), name_en=h["name"], iata=h.iata_code, icao=h.icao_code,
                          city=h.iata_code.map(lambda c: ZH[c][1]), province=h.iso_country.map(reg),
                          passengers_wan=None, cargo_tons=None, lon=h.longitude_deg, lat=h.latitude_deg,
                          data_year=None, stat_basis="", source="",
                          remark="民航局公报不含港澳台；台湾省机场吞吐量缺，未填"))
    # 香港：政府统计处《香港统计年刊2026》表11.18（抵港/离港旅客按交通模式）、表11.4（空运货物吞吐量），2025 年
    hk = h.iata == "HKG"
    h.loc[hk | (h.iata == "MFM"), "data_year"] = 2025
    h.loc[hk, ["passengers_wan", "cargo_tons"]] = [(22.9 + 22.4) * 100, 5034 * 1000]
    h.loc[hk, "stat_basis"] = ("旅客=航空抵港 22.9 百万人次 + 离港 22.4 百万人次（统计处口径，不含过境/转机旅客，"
                               "比机场管理局的客运量小，也与民航局“旅客吞吐量”口径不完全一致）；货邮=空运货物吞吐量 5,034 千公吨")
    h.loc[hk, "source"] = "香港政府统计处《香港统计年刊2026》(B10100032026AN26) 表11.18、表11.4；存档 data/raw/econ/hk_annual_digest_2026/"
    h.loc[hk, "remark"] = "民航局公报不含港澳台；数字取特区政府统计处年刊"
    # 澳门：统计暨普查局《澳门特区资料2025年主要指标》：空运货物毛重 109,292 公吨；旅客人次该文件未列，留空
    mo = h.iata == "MFM"
    h.loc[mo, "cargo_tons"] = 109292
    h.loc[mo, "stat_basis"] = "货邮=空运货物毛重 109,292 公吨（2025）；旅客吞吐量该文件未列，留空"
    h.loc[mo, "source"] = "澳门统计暨普查局《澳门特区资料2025年主要指标》(C_MN_PUB_2026_Y)；存档 data/raw/econ/mo_dsec_2025/"
    h.loc[mo, "remark"] = "民航局公报不含港澳台；数字取特区统计暨普查局；旅客缺"
    h.to_csv(clean / "airports_hk_mo_tw.csv", index=False, encoding="utf-8")
    print("港澳台机场", len(h), h.province.value_counts().to_dict())
    return o


if __name__ == "__main__":
    main(*sys.argv[1:])
