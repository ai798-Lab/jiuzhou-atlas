"""构建城市查找表：行政区名称 -> 省、地级市 adcode、坐标。

输入：cpca 包自带的 adcodes.csv（12 位区划代码 + 政府驻地经纬度，MIT 许可）
输出：data/clean/facilities/_city_lookup.csv
列：adcode6 name level province prov_adcode city_adcode city_name lon lat
level: province / city / county
直辖市（京津沪渝）与港澳台：city_adcode 用省级代码（如 110000）。
省直辖县级市（如仙桃、石河子）：city_adcode 用自身代码。

用法：python -I facilities_city_lookup.py <adcodes.csv> <out.csv>
"""
import csv
import sys

MUNI = {"11", "12", "31", "50", "71", "81", "82"}


def main(src, out):
    rows = []
    with open(src, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            code = r["adcode"][:6]
            rows.append((code, r["name"], r["longitude"], r["latitude"]))
    by_code = {c: (n, lo, la) for c, n, lo, la in rows}
    out_rows = []
    for code, name, lo, la in rows:
        p2 = code[:2]
        prov_code = p2 + "0000"
        prov_name = by_code.get(prov_code, ("",))[0]
        if code.endswith("0000"):
            level = "province"
            city_code, city_name = (code, name) if p2 in MUNI else ("", "")
        elif code.endswith("00"):
            if name in ("市辖区", "县", "省直辖县级行政区划", "自治区直辖县级行政区划"):
                continue
            level = "city"
            city_code, city_name = code, name
        else:
            level = "county"
            if p2 in MUNI:
                city_code, city_name = prov_code, prov_name
            else:
                pc = code[:4] + "00"
                pn = by_code.get(pc, ("",))[0]
                if pc in by_code and pn not in ("省直辖县级行政区划", "自治区直辖县级行政区划", "市辖区", "县"):
                    city_code, city_name = pc, pn
                else:
                    city_code, city_name = code, name
        if not lo:
            continue
        out_rows.append([code, name, level, prov_name, prov_code, city_code, city_name, lo, la])
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["adcode6", "name", "level", "province", "prov_adcode", "city_adcode", "city_name", "lon", "lat"])
        w.writerows(out_rows)
    print("rows", len(out_rows))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
