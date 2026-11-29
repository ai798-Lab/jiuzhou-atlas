"""城市特色城区：只用公开事实，按规则生成，不凭印象。

用法：python -I facilities_city_specialties.py <raw_facilities_dir> <clean_facilities_dir>

规则（每条都写进 evidence 与 source_url）：
 R1 工信部国家先进制造业集群（2022 年 45 个 + 2024 年 35 个）：集群名称里点名的城市 -> 按集群领域给类型。
    2024 名单里的地名简称（如“成德绵自凉”）展开为城市，标 rule=R1b_abbr_expanded。
 R2 港口：交通运输部 2025 年 1-12 月集装箱吞吐量 ≥300 万 TEU 的港口所在城市 -> 港口枢纽（香港用香港政府统计处数字）。
 R3 机场货运：民航局 2025 年货邮吞吐量 ≥50 万吨的机场所在城市 -> 商贸物流（香港用特区政府统计处空运货物吞吐量）。
 R4 电力：power_plants.csv 中 count_in_totals=True 的电站按坐标归市，市内合计装机 ≥15GW -> 能源基地。
 R5 高校：教育部名单中第二轮双一流高校 ≥5 所的城市 -> 高校学府。
 R6 金融：国发〔2009〕19 号明确上海建设国际金融中心 -> 金融中心。
每个城市可以有多条；is_primary 按 R1(具体到单个城市的集群优先) > R6 > R2 > R5 > R4 > R3 选一条。
"""
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

SRC_2022 = "https://www.gov.cn/xinwen/2022-11/30/5729722/files/4f50411cc5a144669fea2c3f47afd94e.pdf"
SRC_2024 = "https://www.miit.gov.cn/cms_files/filemanager/1226211233/attach/202412/dab6bd3540c04ab2b92d83aeb443e0e3.pdf"
SRC_PORT = "https://xxgk.mot.gov.cn/jigou/zhghs/202601/P020260130498887936897.pdf"
SRC_HK = "https://www.info.gov.hk/gia/general/202603/05/P2026030500325.htm"
SRC_CAAC = "https://www.caac.gov.cn/XXGK/XXGK/TJSJ/202602/t20260226_230119.html"
SRC_GPPD = "https://github.com/wri/global-power-plant-database"
SRC_MOE = "http://www.moe.gov.cn/srcsite/A22/s7065/202202/t20220211_598710.html"
SRC_IFC = "https://www.gov.cn/zhengce/zhengceku/2009-04/29/content_3068.htm"

# 2024 名单地名简称 -> 城市（只展开把握大的；“京津冀”“长三角”“浙东”“苏南”“环杭州湾”“滇中”等区域名不展开）
ABBR = {
    "成德绵自凉": ["成都", "德阳", "绵阳", "自贡", "凉山彝族自治州"],
    "青烟威": ["青岛", "烟台", "威海"], "潍临日": ["潍坊", "临沂", "日照"], "金台": ["金华", "台州"],
    "衡长株潭": ["衡阳", "长沙", "株洲", "湘潭"], "宝汉天": ["宝鸡", "汉中", "天水"], "沈大": ["沈阳", "大连"],
    "大盘": ["大连", "盘锦"], "金白兰武": ["金昌", "白银", "兰州", "武威"], "郑南商许": ["郑州", "南阳", "商丘", "许昌"],
    "鹰饶抚昌": ["鹰潭", "上饶", "抚州", "南昌"], "绥哈大齐": ["绥化", "哈尔滨", "大庆", "齐齐哈尔"],
    "乌昌石": ["乌鲁木齐", "昌吉回族自治州", "石河子"], "盐常宿淮": ["盐城", "常州", "宿迁", "淮安"],
    "广深佛惠莞中": ["广州", "深圳", "佛山", "惠州", "东莞", "中山"], "哈尔滨": ["哈尔滨"], "沈阳": ["沈阳"],
    "上海": ["上海"], "洛阳": ["洛阳"], "苏州": ["苏州"], "青岛": ["青岛"], "北京海淀": ["北京"], "包头": ["包头"],
    "泉州": ["泉州"], "成渝地区": ["成都", "重庆"],
}

TYPE_RULES = [
    (r"航空|航天|大飞机", "航空航天"),
    (r"汽车", "汽车城"),
    (r"石化|煤化工", "化工基地"),
    (r"特钢", "钢铁基地"),
    (r"集成电路|电子|信息通信|移动终端|光电子|超高清|物联网|智能家电|数字安防", "电子城"),
    (r"软件|人工智能|智能语音|计算系统|信息技术应用创新", "科技园区"),
]


def ctype(industry):
    for pat, t in TYPE_RULES:
        if re.search(pat, industry):
            return t
    return "制造重镇"


def pdf_lines(p):
    t = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout
    out = []
    for ln in t.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\S.*?集群)\s*$", ln)
        if m:
            out.append((int(m.group(1)), m.group(2).strip()))
    return out


def main(raw, clean):
    raw, clean = Path(raw), Path(clean)
    lk = pd.read_csv(clean / "_city_lookup.csv", dtype=str)
    cities = lk[(lk.level == "city") | (lk.adcode6 == lk.city_adcode)]

    def find_city(nm):
        for cand in (nm, nm + "市"):
            m = cities[cities.name == cand]
            if len(m):
                return m.iloc[0].city_adcode, m.iloc[0]["name"]
        m = lk[(lk.name == nm + "市") | (lk.name == nm)]
        if len(m):
            return m.iloc[0].city_adcode, m.iloc[0].city_name
        return None, None

    rows = []

    def add(nm, dtype, label, evidence, url, rule, prio):
        code, full = find_city(nm)
        if code is None:
            print("未定位城市", nm, label)
            return
        rows.append(dict(city_adcode=code, city=full, district_type=dtype, label=label, evidence=evidence,
                         source_url=url, rule=rule, prio=prio))

    # R1a 2022 年 45 个
    l22 = pdf_lines(raw / "miit_clusters/govcn_2022_45_list.pdf")
    assert len(l22) == 45, len(l22)
    for i, name in l22:
        m = re.match(r"^((?:[一-鿿]+?市、)*[一-鿿]+?市)(.+)$", name)
        if m:
            cs = [c[:-1] for c in m.group(1).split("、")]
            ind = m.group(2)
        elif name.startswith("成渝地区"):
            cs, ind = ABBR["成渝地区"], name[4:]
        else:
            print("跳过（区域名不展开）:", name)
            continue
        for c in cs:
            add(c, ctype(ind), ind.replace("集群", "") + "（国家先进制造业集群）",
                f"工信部 2022 年公布的 45 个国家先进制造业集群第 {i} 号：{name}", SRC_2022,
                "R1a_miit_2022" if len(cs) == 1 else "R1a_miit_2022_multi_city", 1 if len(cs) == 1 else 2)
    # R1b 2024 年 35 个
    l24 = pdf_lines(raw / "miit_clusters/list_2024_35.pdf")
    assert len(l24) == 35, len(l24)
    for i, name in l24:
        hit = None
        for k in sorted(ABBR, key=len, reverse=True):
            if name.startswith(k):
                hit = k
                break
        if not hit:
            print("跳过（区域名不展开）:", name)
            continue
        ind = name[len(hit):]
        ind = re.sub(r"^（含江西）", "", ind)
        cs = ABBR[hit]
        expanded = len(cs) > 1 and hit not in ("成渝地区",)
        for c in cs:
            add(c, ctype(ind), ind.replace("集群", "") + "（国家先进制造业集群）",
                f"工信部 2024 年国家先进制造业集群名单第 {i} 号：{name}" + (f"（简称“{hit}”展开为：{'、'.join(cs)}）" if expanded else ""),
                SRC_2024, "R1b_abbr_expanded" if expanded else "R1b_miit_2024", 2 if expanded else 1)

    # R2 港口
    ports = pd.read_csv(clean / "ports.csv", dtype={"city_adcode": str})
    big = ports[(ports.teu_wan >= 300) & ports.row_kind.isin(["port", "province_total", "region"]) & ~ports.coord_is_placeholder]
    for _, r in big.iterrows():
        if r.city_adcode == "810000":
            rows.append(dict(city_adcode="810000", city="香港特别行政区", district_type="港口枢纽", label="集装箱大港",
                             evidence=f"香港政府统计处《香港统计年刊2026》表11.6、11.7：2025 年港口货柜吞吐量 {r.teu_wan:.0f} 万 TEU、港口货物吞吐量 {r.cargo_wan_tons:.0f} 万吨",
                             source_url="https://www.censtatd.gov.hk/en/data/stat_report/product/B1010003/att/B10100032026AN26B0100.pdf",
                             rule="R2_port_teu300", prio=3))
            continue
        add(r.city.replace("市", ""), "港口枢纽", "集装箱大港",
            f"交通运输部 2025 年 1-12 月：{r['name']}港集装箱吞吐量 {r.teu_wan:.0f} 万 TEU、货物吞吐量 {r.cargo_wan_tons:.0f} 万吨",
            SRC_PORT, "R2_port_teu300", 3)
    # R3 机场货运
    ap = pd.read_csv(clean / "airports.csv", dtype={"city_adcode": str})
    for _, r in ap[ap.cargo_tons >= 500000].iterrows():
        code = r.city_adcode
        full = lk[lk.adcode6 == code].iloc[0]["name"] if (lk.adcode6 == code).any() else r.city
        rows.append(dict(city_adcode=code, city=full, district_type="商贸物流", label="航空货运枢纽",
                         evidence=f"民航局 2025 年机场吞吐量排名：{r['name']}机场货邮吞吐量 {r.cargo_tons/1e4:.1f} 万吨",
                         source_url=SRC_CAAC, rule="R3_air_cargo50", prio=6))
    hkap = pd.read_csv(clean / "airports_hk_mo_tw.csv")
    for _, r in hkap[hkap.cargo_tons >= 500000].iterrows():
        code = {"香港特别行政区": "810000", "澳门特别行政区": "820000"}[r.province]
        rows.append(dict(city_adcode=code, city=r.province, district_type="商贸物流", label="航空货运枢纽",
                         evidence=f"香港政府统计处《香港统计年刊2026》表11.4：2025 年空运货物吞吐量 {r.cargo_tons/1e4:.1f} 万吨（{r['name']}）",
                         source_url="https://www.censtatd.gov.hk/en/data/stat_report/product/B1010003/att/B10100032026AN26B0100.pdf",
                         rule="R3_air_cargo50", prio=6))
    # R4 电力
    pp = pd.read_csv(clean / "power_plants.csv", dtype={"city_adcode": str})
    pp = pp[pp.count_in_totals & (pp.province != "台湾省")].sort_values("capacity_mw", ascending=False)
    pp["label_name"] = pp.name_zh.fillna("").where(pp.name_zh.fillna("") != "", pp.name)
    agg = pp.groupby(["city_adcode", "city"]).agg(mw=("capacity_mw", "sum"), n=("name", "size"),
                                                                         top=("label_name", "first")).reset_index()
    for _, r in agg[agg.mw >= 15000].iterrows():
        rows.append(dict(city_adcode=r.city_adcode, city=r.city, district_type="能源基地", label="电力基地",
                         evidence=f"WRI GPPD（2021，核电按中国核能行业协会 2025 年名单更新、乌东德按三峡集团公告补录，三峡、白鹤滩、溪洛渡、向家坝、龙滩、糯扎渡装机按运营方官方口径更新）：市内 ≥300MW 电站 {r.n} 座（已剔除疑似重复登记），合计装机约 {r.mw/1000:.1f} GW（最大为 {r.top}）；按坐标落入的地级边界归市",
                         source_url=SRC_GPPD, rule="R4_gppd_15gw", prio=5))
    # R5 高校
    un = pd.read_csv(clean / "universities.csv", dtype={"city_adcode": str})
    g = un[un.is_double_first_class].groupby("city_adcode").agg(n=("name", "size"), city=("city", "first")).reset_index()
    for _, r in g[g.n >= 5].iterrows():
        full = lk[lk.adcode6 == r.city_adcode].iloc[0]["name"]
        nb = int(((un.city_adcode == r.city_adcode) & (un.level == "本科")).sum())
        rows.append(dict(city_adcode=r.city_adcode, city=full, district_type="高校学府", label="双一流高校聚集地",
                         evidence=f"教育部名单：本科高校 {nb} 所，其中第二轮双一流建设高校 {r.n} 所",
                         source_url=SRC_MOE, rule="R5_dfc5", prio=4))
    # R6 金融
    rows.append(dict(city_adcode="310000", city="上海市", district_type="金融中心", label="国际金融中心",
                     evidence="国发〔2009〕19 号：推进上海加快建设国际金融中心和国际航运中心",
                     source_url=SRC_IFC, rule="R6_state_council", prio=0.5))

    o = pd.DataFrame(rows)
    o = o.drop_duplicates(["city_adcode", "district_type", "label", "evidence"])
    o = o.sort_values(["city_adcode", "prio"]).reset_index(drop=True)
    o["is_primary"] = ~o.duplicated("city_adcode")
    o = o.drop(columns=["prio"])
    yr = {"R1a": 2022, "R1b": 2024, "R2_": 2025, "R3_": 2025, "R4_": 2021, "R5_": 2022, "R6_": 2009}
    o["data_year"] = o.rule.map(lambda r: next(v for k, v in yr.items() if r.startswith(k)))
    o.loc[o.rule.str.startswith("R4"), "data_year_note"] = "GPPD 2021，核电 2025、乌东德与 6 座大型水电按官方口径更新"
    o.to_csv(clean / "city_specialties.csv", index=False, encoding="utf-8")
    print("行数", len(o), "城市数", o.city_adcode.nunique())
    print(o[o.is_primary].district_type.value_counts().to_dict())
    print(o.rule.value_counts().to_dict())


if __name__ == "__main__":
    main(*sys.argv[1:])
