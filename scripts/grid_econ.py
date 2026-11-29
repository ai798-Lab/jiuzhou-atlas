"""人口与 GDP 分摊到格子。

规则（同时写进 grid.json 的 method 字段与 lenses 说明）：
1. 每个地级单元的值按“格子与该单元多边形相交面积 × 格子土地权重”分到格子，只分给与该单元同省的陆地格。
2. 格子土地权重 = Σ 各类地表覆盖占比 × 类别系数（系数见 POP_W / GDP_W，建成区最高，荒漠冰雪接近 0）。
3. 地级值缺失的单元：省总量 − 已知地级之和 = 残差，按各缺失单元的权重和分给它们
   （estimated=true，method=province_residual）；残差 ≤0 时改按省总量 × 权重占比估（method=province_weight_share）。
4. 台湾省、香港、澳门、四个直辖市是整体单元，直接用省级数据。
5. 最后按省总量校准：省内全部格子统一乘以 省总量 ÷ 各单元合计（校准系数逐省写进报告）。
"""
import numpy as np
import pandas as pd

from grid_common import ECON

POP_W = {"cropland": 1.0, "urban": 25.0, "forest": 0.15, "grassland": 0.1, "shrub": 0.1, "bare": 0.01,
         "snow": 0.0, "water": 0.02, "wetland": 0.05}
GDP_W = {"cropland": 1.0, "urban": 60.0, "forest": 0.1, "grassland": 0.05, "shrub": 0.05, "bare": 0.01,
         "snow": 0.0, "water": 0.02, "wetland": 0.05}
NO_LC_W = 0.05  # 格子没有地表覆盖像元（极小岛礁）时的权重
WHOLE_PROVS = {"110000", "120000", "310000", "500000", "710000", "810000", "820000"}

PRIOR_YEAR = {("210200", "population_wan"): (754.4, "2025 年末常住人口未取得，用大连市 2024 年统计公报的年末常住人口 754.4 万人代替")}
FIELDS = {"pop": "population_wan", "gdp": "gdp_yi"}


def load_econ():
    prov = pd.read_csv(ECON / "provinces.csv", dtype={"adcode": str})
    pref = pd.read_csv(ECON / "prefectures.csv", dtype={"adcode": str, "province_adcode": str})
    return prov, pref


def cell_density(agg, land, weights):
    n = len(land)
    d = np.zeros(n)
    for k, w in weights.items():
        d += agg["frac"][k] * w
    d = np.where(agg["lc_total"] > 0, d, NO_LC_W)
    return np.where(land, d, 0.0)


def distribute(cells, pairs, units, agg, prov_df, pref_df, terr):
    n = cells["n"]
    land = cells["land"]
    owner = cells["owner"]
    unit_prov = np.array([u["prov"] for u in units])
    cell_prov = np.where(owner >= 0, unit_prov[np.maximum(owner, 0)], "")
    pc, pu, pa = pairs["cell"], pairs["unit"], pairs["area"]
    same = cell_prov[pc] == unit_prov[pu]
    pc, pu, pa = pc[same], pu[same], pa[same]

    prov_tot = {r.adcode: r for r in prov_df.itertuples()}
    pref_by = {r.adcode: r for r in pref_df.itertuples()}
    out = {}
    unit_est = {}   # (adcode, field) -> dict
    unit_val = {}   # (adcode, field) -> value used
    report = {}
    for key, col in FIELDS.items():
        dens = cell_density(agg, land, POP_W if key == "pop" else GDP_W)
        w = pa * dens[pc]
        # 单元没有正权重时退回纯面积
        uw = np.bincount(pu, weights=w, minlength=len(units))
        ua = np.bincount(pu, weights=pa, minlength=len(units))
        use_area = uw <= 0
        w = np.where(use_area[pu], pa, w)
        uw = np.where(use_area, ua, uw)
        vals = np.zeros(n)
        rep = {}
        for p_code, prow in prov_tot.items():
            ptot = getattr(prow, col)
            idx = [k for k, u in enumerate(units) if u["prov"] == p_code]
            if not idx:
                raise SystemExit(f"省 {p_code} 无地级单元")
            if pd.isna(ptot):
                raise SystemExit(f"省 {p_code} 缺 {col}，无法分摊")
            known, missing = {}, []
            for k in idx:
                a = units[k]["adcode"]
                if p_code in WHOLE_PROVS:
                    known[k] = float(ptot)
                    continue
                r = pref_by.get(a)
                v = getattr(r, col) if r is not None else np.nan
                if r is not None and r.data_status == "overlap_in_host":
                    v = np.nan
                if pd.isna(v):
                    missing.append(k)
                else:
                    known[k] = float(v)
            ksum = sum(known.values())
            resid = float(ptot) - ksum
            est = {}
            method = None
            # 有上一年官方值的缺数单元，直接用上一年值估算，不参与残差分配（2026-11-29：大连 2025 年人口缺，
            # 按残差法只分到约 628 万，比 2024 年末 754.4 万少 17%）
            for k in list(missing):
                pv = PRIOR_YEAR.get((units[k]["adcode"], col))
                if pv is not None:
                    est[k] = pv[0]
                    resid -= pv[0]
                    ksum += pv[0]
                    missing.remove(k)
                    unit_est[(units[k]["adcode"], col)] = {"value": pv[0], "method": "prior_year", "note": pv[1]}
            if missing:
                wm = sum(uw[k] for k in missing)
                if resid > 0 and wm > 0:
                    method = "province_residual"
                    for k in missing:
                        est[k] = resid * uw[k] / wm
                else:
                    method = "province_weight_share"
                    wall = sum(uw[k] for k in idx)
                    for k in missing:
                        est[k] = float(ptot) * uw[k] / wall
                for k, v in est.items():
                    if k not in missing:
                        continue
                    unit_est[(units[k]["adcode"], col)] = {
                        "value": round(v, 2), "method": method,
                        "note": (f"省总量 {float(ptot):g} − 已知地级合计 {ksum:.2f}{'（含用上一年值代替的单元）' if any((units[j]['adcode'], col) in PRIOR_YEAR for j in idx) else ''} = 残差 {resid:.2f}，"
                                 f"按缺数据单元的面积×土地权重分配" if method == "province_residual" else
                                 f"省内已知地级合计 {ksum:.2f} 已不小于省总量 {float(ptot):g}，残差不可用；"
                                 f"改按省总量×该单元权重占全省权重比例估算"),
                    }
            allv = {**known, **est}
            usum = sum(allv.values())
            for k, v in allv.items():
                unit_val[(units[k]["adcode"], col)] = v
                sel = pu == k
                if not sel.any():
                    raise SystemExit(f"单元 {units[k]['name']} 没有同省陆地格可分摊")
                np.add.at(vals, pc[sel], v * w[sel] / uw[k])
            calib = float(ptot) / usum if usum > 0 else None
            pm = cell_prov == p_code
            vals[pm] *= calib
            rep[p_code] = {
                "total": float(ptot), "known_sum": ksum, "n_units": len(idx), "n_missing": len(missing),
                "missing": [units[k]["name"] for k in missing], "method": method, "resid": resid,
                "units_sum": usum, "calib": calib, "cells_sum": float(vals[pm].sum()),
            }
        out[key] = vals
        # 估算占比：格子值中来自估算单元的份额
        est_share = np.zeros(n)
        for (a, c), _ in unit_est.items():
            if c != col:
                continue
            k = next(i for i, u in enumerate(units) if u["adcode"] == a)
            sel = pu == k
            v = unit_val[(a, col)]
            np.add.at(est_share, pc[sel], v * w[sel] / uw[k])
        tot_raw = np.zeros(n)
        for k in range(len(units)):
            v = unit_val.get((units[k]["adcode"], col))
            if v is None:
                continue
            sel = pu == k
            np.add.at(tot_raw, pc[sel], v * w[sel] / uw[k])
        with np.errstate(invalid="ignore", divide="ignore"):
            out[key + "_est_share"] = np.where(tot_raw > 0, est_share / tot_raw, 0.0)
        report[key] = rep
    return out, unit_est, unit_val, report, cell_prov
