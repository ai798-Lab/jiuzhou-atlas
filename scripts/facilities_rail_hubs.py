"""高铁节点城市：《中长期铁路网规划》（2016，国家发展改革委 交通运输部 中国铁路总公司）“八纵八横”主通道节点。

用法：python -I facilities_rail_hubs.py <rail_plan.pdf> <city_lookup.csv> <out_dir>
输出：
  rail_hubs.csv       节点城市；corridor_count = 该城市出现在几条主通道上（含支线）。
  rail_corridors.csv  每行一段可连线的有序节点序列：
                      segment_kind = main（通道主线，原文第一条“……高速铁路”）
                                   | branch（原文“包括……”“同时通过……”“另一支线为……”的支线，各自独立成行）
                                   | alt_spur（原文括号里的并列节点，如“大连（丹东）”，示意为与括号前节点相连的两点短线）
                      同一行内节点按原文顺序排列，可以按顺序连线；不同行之间不要首尾相连。
坐标：城市政府驻地（approx=true），非具体高铁站。
"""
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

ALIAS = {"九龙": "香港", "台北": "台湾省", "海拉尔": "海拉尔区", "黔江": "黔江区", "万州": "万州区"}
DISPLAY = {"台湾省": "台湾省（台北）", "香港": "香港"}
REGION = {"香港": "810000", "澳门": "820000", "台湾省": "710000"}
SRC = "中长期铁路网规划（2016）八纵八横主通道 https://www.ndrc.gov.cn/xxgk/zcfb/tz/201607/W020190905517106627032.pdf"


def parse_chain(text):
    """'大连（丹东）～秦皇岛～…' -> 主序列 + [(括号前节点, 括号内节点), ...]"""
    main, alts = [], []
    for piece in text.split("～"):
        m = re.match(r"^([^（]+)(?:（([^）]+)）)?$", piece)
        if not m:
            raise ValueError(piece)
        a = ALIAS.get(m.group(1), m.group(1))
        main.append(a)
        if m.group(2):
            b = ALIAS.get(m.group(2), m.group(2))
            if b != a:  # “香港（九龙）”只是同一节点的说明
                alts.append((a, b))
    return main, alts


def main(pdf, lookup, out):
    t = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout.replace("\n", "")
    seg = t[t.find("“八纵”通道"): t.find("2. 拓展区域铁路连接线")]
    seg = re.sub(r"(?<=[。）])\d+(?=[一-鿿])", "", seg)  # 去掉页码
    parts = re.findall(r"([一-鿿（）\(\)～]+?通道)。(.*?)。", seg)
    lk = pd.read_csv(lookup, dtype=str)
    nodes, segs = {}, []
    for cname, body in parts:
        cname = cname.replace("（1）“八纵”通道", "").replace("（2）“八横”通道", "")
        group = "八纵" if seg.find(cname) < seg.find("“八横”") else "八横"
        body = re.sub(r"（其中[^）]*）", "", body)
        body = body.split("，连接")[0]
        # 每段“……（高速）铁路”是一条独立线路；“以及”“、”分隔并列线路
        chains = re.findall(r"([一-鿿（）～、]+?)(?:高速铁路|铁路)", body)
        k = 0
        for raw in chains:
            raw = re.sub(r"^(包括|同时通过|另一支线为|以及)", "", raw)
            for sub in re.split(r"以及|、", raw):
                sub = re.sub(r"^(包括|同时通过|另一支线为)", "", sub)
                if not sub or "～" not in sub:
                    if sub:
                        print("跳过非城市序列:", cname, sub)  # 如“海南环岛”
                    continue
                seq, alts = parse_chain(sub)
                k += 1
                segs.append(dict(group=group, corridor=cname, segment_id=f"{cname}-{k}",
                                 segment_kind="main" if k == 1 else "branch", nodes=seq, raw_text=sub))
                for a, b in alts:
                    k += 1
                    segs.append(dict(group=group, corridor=cname, segment_id=f"{cname}-{k}", segment_kind="alt_spur",
                                     nodes=[a, b], raw_text=f"{a}（{b}）"))
        for s in segs:
            if s["corridor"] == cname:
                for nm in s["nodes"]:
                    nodes.setdefault(nm, set()).add(cname)

    def locate(nm):
        if nm in REGION:
            return lk[lk.adcode6 == REGION[nm]].iloc[0]
        m = lk[(lk.name == nm + "市") | (lk.name == nm) | (lk.name == nm + "地区")].sort_values("level")
        return m.iloc[0] if len(m) else None

    rows = []
    for nm, cs in nodes.items():
        s = locate(nm)
        rows.append(dict(name=DISPLAY.get(nm, nm), kind="八纵八横节点城市", city=nm,
                         city_adcode=None if s is None else s.city_adcode,
                         province=None if s is None else s.province,
                         lon=None if s is None else float(s.lon), lat=None if s is None else float(s.lat),
                         corridor_count=len(cs), corridors="、".join(sorted(cs, key=lambda x: [p[0] for p in parts].index(x)
                                                                             if x in [p[0] for p in parts] else 99)),
                         approx=True,
                         coord_note=("规划原文写“台北”，坐标为台北市" if nm == "台湾省" else "城市政府驻地，非高铁站"),
                         data_year=2016, source=SRC))
    o = pd.DataFrame(rows).sort_values(["corridor_count", "name"], ascending=[False, True])
    o.to_csv(Path(out) / "rail_hubs.csv", index=False, encoding="utf-8")
    sc = pd.DataFrame(segs)
    sc["n_nodes"] = sc.nodes.map(len)
    sc["nodes"] = sc.nodes.map(lambda xs: "～".join(DISPLAY.get(x, x) for x in xs))
    sc["drawable"] = True
    sc["note"] = sc.segment_kind.map({
        "main": "通道主线，节点按原文顺序，可按顺序连线",
        "branch": "通道支线/并行线，单独连线，不与其他行首尾相接",
        "alt_spur": "原文括号并列节点，示意为与括号前节点相连的两点短线"})
    sc["data_year"] = 2016
    sc["source"] = SRC
    sc[["group", "corridor", "segment_id", "segment_kind", "nodes", "n_nodes", "drawable", "raw_text", "note",
        "data_year", "source"]].to_csv(Path(out) / "rail_corridors.csv", index=False, encoding="utf-8")
    print("通道数", sc.corridor.nunique(), "线段行数", len(sc), sc.segment_kind.value_counts().to_dict())
    print("节点城市", len(o), "未定位", o[o.lon.isna()].city.tolist())
    print(sc[["segment_id", "segment_kind", "nodes"]].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
