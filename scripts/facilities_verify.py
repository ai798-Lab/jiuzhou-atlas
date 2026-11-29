"""设施数据校验：总数核对 + 随机 5 条回查原始出处原文。

用法：python -I facilities_verify.py <raw_facilities_dir> <clean_facilities_dir> [seed]
"""
import random
import subprocess
import sys
from pathlib import Path

import pandas as pd


def main(raw, clean, seed="20261128"):
    raw, clean = Path(raw), Path(clean)
    rnd = random.Random(int(seed))
    u = pd.read_csv(clean / "universities.csv", dtype=str)
    a = pd.read_csv(clean / "airports.csv")
    p = pd.read_csv(clean / "ports.csv")
    pp = pd.read_csv(clean / "power_plants.csv")
    cs = pd.read_csv(clean / "city_specialties.csv", dtype=str)
    print("## 总数核对")
    print(f"- 本科院校：{(u.level == '本科').sum()} 行；教育部《全国普通高等学校名单（截至2026年6月17日）》公告原文：含本科学校1412所")
    print(f"- 机场：{len(a)} 行；民航局《2025年全国民用运输机场生产统计公报》原文：境内颁证运输机场共有 270 个（排名表 268 个 + 注明已颁证未通航 2 个）")
    print(f"- 机场旅客合计 {a.passengers_wan.sum():.1f} 万人次；公报原文 152904.6 万人次")
    print(f"- 港口：省级行合计货物 {pd.read_csv(clean / 'ports_province_totals.csv').query('level==\"province\"').cargo_wan_tons.sum():.0f} 万吨；表内全国总计 1 833 806 万吨（差额为四舍五入）")
    nuc = pp[pp.is_nuclear_operating]
    print(f"- 运行核电：{len(nuc)} 座核电厂，装机合计 {nuc.capacity_mw.sum():.2f} MWe；中国核能行业协会《全国核电运行情况（2025年1-12月）》原文：运行核电机组共59台（不含台湾地区），装机容量为62518.74MWe")
    print(f"- 电站重复登记：{pp.dup_group.notna().sum()} 行属于 {pp.dup_group.nunique()} 个坐标+燃料完全相同的组，其中 {(~pp.count_in_totals).sum()} 行不计入汇总")
    print("\n## 随机 5 条回查")
    xls = pd.read_excel(raw / "moe_univ/W020260618416094865984.xls", header=None, engine="xlrd")
    r = u[u.level == "本科"].sample(1, random_state=rnd.randint(0, 9999)).iloc[0]
    row = xls[xls[2].astype(str) == r.code].iloc[0]
    print(f"1. 高校 {r['name']}（{r.code}）→ 原表行：{' | '.join(str(v) for v in row.tolist())}")
    x = pd.read_excel(raw / "caac_airports/P020260226360830390937.xlsx", header=None)
    r = a[a.passengers_wan.notna()].sample(1, random_state=rnd.randint(0, 9999)).iloc[0]
    row = x[x[0] == r["name"]].iloc[0]
    print(f"2. 机场 {r['name']}：清洗后旅客 {r.passengers_wan} 万人次、货邮 {r.cargo_tons} 吨 → 原表行：{' | '.join(str(v) for v in row.tolist()[:8])}")
    txt = subprocess.run(["pdftotext", "-layout", str(raw / "mot_ports/P020260130498887936897.pdf"), "-"],
                         capture_output=True, text=True).stdout
    r = p[(p.row_kind == "port")].sample(1, random_state=rnd.randint(0, 9999)).iloc[0]
    key = r["name"]
    line = next(ln for ln in txt.splitlines() if key == "".join(ln.split()[:3]).replace("其中：", "")[:len(key)] or
                ("".join(ln.replace("其中：", "").split())[:len(key)] == key))
    print(f"3. 港口 {key}：清洗后货物 {r.cargo_wan_tons} 万吨、集装箱 {r.teu_wan} 万TEU → 原 PDF 行：{line.strip()}")
    g = pd.read_csv(raw / "wri_gppd/global_power_plant_database.csv", low_memory=False)
    r = pp[pp.gppd_idnr.notna() & (pp.capacity_source == "WRI GPPD v1.3")].sample(1, random_state=rnd.randint(0, 9999)).iloc[0]
    row = g[g.gppd_idnr == r.gppd_idnr].iloc[0]
    print(f"4. 电站 {r['name']}：清洗后 {r.capacity_mw} MW {r.primary_fuel} → 原 CSV：{row['name']}, {row.capacity_mw}, {row.primary_fuel}, lat {row.latitude}, lon {row.longitude}, {row.commissioning_year}")
    r = cs[cs.rule.str.startswith("R1a")].sample(1, random_state=rnd.randint(0, 9999)).iloc[0]
    t22 = subprocess.run(["pdftotext", "-layout", str(raw / "miit_clusters/govcn_2022_45_list.pdf"), "-"],
                         capture_output=True, text=True).stdout
    no = r.evidence.split("第 ")[1].split(" 号")[0]
    line = next(ln for ln in t22.splitlines() if ln.strip().startswith(no + " ") or ln.strip().split(" ")[0] == no)
    print(f"5. 特色城区 {r.city}={r.district_type}（{r.label}）→ 原 PDF 行：{line.strip()}")


if __name__ == "__main__":
    main(*sys.argv[1:])
