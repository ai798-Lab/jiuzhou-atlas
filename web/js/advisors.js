// 顾问：每位顾问给 3 条从数据里直接算出的观察，只陈述数字，不做评价。
// 每条观察 = { text, items?: [{ label, value, city?, prov?, wonder? }] }
import { WONDER_TYPE_LABEL, DISTRICT_LABEL, TERRAIN_LABEL } from './config.js';
import { isNum, fmtNum, fmtPct, fmtStat } from './util.js';

// 顾问里的数字统一格式：百分比 1 位小数，其余整数加千分位
const fmtValue = fmtStat;

const topN = (arr, val, n = 5, asc = false) => arr
  .filter((x) => isNum(val(x)))
  .sort((a, b) => (asc ? val(a) - val(b) : val(b) - val(a)))
  .slice(0, n);

const missingNote = (arr, val, what) => {
  const k = arr.filter((x) => !isNum(val(x))).length;
  return k ? `（${k} 个${what}缺数据，未计入）` : '';
};

export function computeAdvisors(m) {
  // 台湾省在 cities.json 里是全省合计的一条，不参与城市排行（省级排行里有它）
  const C = m.cities.filter((c) => c.unit_type !== 'taiwan_whole'), P = m.provinces;
  const cs = (k) => (c) => c.stats?.[k];
  const ps = (k) => (p) => p.stats?.[k];
  const cityItem = (c, v, unit) => ({ label: c.name, value: fmtValue(v, unit), city: c });
  const provItem = (p, v, unit) => ({ label: p.name, value: fmtValue(v, unit), prov: p });
  const provName = (code) => m.provByCode.get(code)?.name || code;

  // 按省统计格子
  const perProv = new Map();
  for (let i = 0; i < m.n; i++) {
    const c = m.cells[i];
    if (!c.prov) continue;
    let s = perProv.get(c.prov);
    if (!s) perProv.set(c.prov, (s = { cells: 0, land: 0, forest: 0, elevSum: 0, elevN: 0, power: 0, transport: 0, wonder: 0 }));
    s.cells++;
    if (!m.isWater(i)) s.land++;
    if (c.land === 'forest') s.forest++;
    if (isNum(c.elev_m)) { s.elevSum += c.elev_m; s.elevN++; }
    if (c.features.includes('power')) s.power++;
    if (c.features.some((f) => f === 'airport' || f === 'port' || f === 'rail_hub')) s.transport++;
  }
  for (const w of m.wonders) if (w.prov && perProv.has(w.prov)) perProv.get(w.prov).wonder++;
  const provRows = [...perProv.entries()].map(([code, s]) => ({ code, name: provName(code), prov: m.provByCode.get(code), ...s }));
  const provStatItem = (r, v, unit) => ({ label: r.name, value: fmtValue(v, unit), prov: r.prov });

  const advisors = [];

  // 1 经济
  {
    const gdpTop = topN(C, cs('gdp_yi'));
    const pcTop = topN(C, cs('gdp_per_capita_yuan'));
    const withGdp = P.filter((p) => isNum(p.stats.gdp_yi));
    const total = withGdp.reduce((a, p) => a + p.stats.gdp_yi, 0);
    const top5 = topN(withGdp, ps('gdp_yi'));
    const share = total ? (top5.reduce((a, p) => a + p.stats.gdp_yi, 0) / total) * 100 : null;
    advisors.push({ id: 'economy', name: '经济顾问', icon: '◆', obs: [
      { text: `2025 年 GDP 最高的 5 个城市${missingNote(C, cs('gdp_yi'), '地级单元')}`, items: gdpTop.map((c) => cityItem(c, c.stats.gdp_yi, '亿元')) },
      { text: `人均 GDP 最高的 5 个城市${missingNote(C, cs('gdp_per_capita_yuan'), '地级单元')}`, items: pcTop.map((c) => cityItem(c, c.stats.gdp_per_capita_yuan, '元')) },
      { text: `GDP 前 5 的省级单元合计占有数据省级单元总量的 ${fmtPct(share)}${missingNote(P, ps('gdp_yi'), '省级单元')}`, items: top5.map((p) => provItem(p, p.stats.gdp_yi, '亿元')) },
    ] });
  }

  // 2 人口
  {
    const popTop = topN(C, cs('population_wan'));
    const dens = P.filter((p) => isNum(p.stats.population_wan) && isNum(p.stats.area_km2) && p.stats.area_km2 > 0)
      .map((p) => ({ p, v: (p.stats.population_wan * 10000) / p.stats.area_km2 }));
    const densTop = topN(dens, (x) => x.v);
    const urbHi = topN(P, ps('urbanization_rate'), 3);
    const urbLo = topN(P, ps('urbanization_rate'), 3, true);
    advisors.push({ id: 'population', name: '人口顾问', icon: '●', obs: [
      { text: `2025 年末常住人口最多的 5 个城市${missingNote(C, cs('population_wan'), '地级单元')}`, items: popTop.map((c) => cityItem(c, c.stats.population_wan, '万人')) },
      { text: '人口密度最高的 5 个省级单元（常住人口 ÷ 面积；面积按 DataV 边界测算，非官方面积）', items: densTop.map((x) => provItem(x.p, x.v, '人/平方公里')) },
      { text: '城镇化率最高与最低的各 3 个省级单元', items: [...urbHi, ...urbLo].map((p) => provItem(p, p.stats.urbanization_rate, '%')) },
    ] });
  }

  // 3 产业
  {
    const tert = topN(C, cs('tertiary_share'));
    const sec = topN(P, ps('secondary_share'));
    const cnt = new Map();
    for (const c of C) { const t = c.specialty?.district_type; if (t) cnt.set(t, (cnt.get(t) || 0) + 1); }
    const types = [...cnt.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
    advisors.push({ id: 'industry', name: '产业顾问', icon: '▲', obs: [
      { text: `第三产业占比最高的 5 个城市${missingNote(C, cs('tertiary_share'), '地级单元')}`, items: tert.map((c) => cityItem(c, c.stats.tertiary_share, '%')) },
      { text: '第二产业占比最高的 5 个省级单元', items: sec.map((p) => provItem(p, p.stats.secondary_share, '%')) },
      { text: `有官方名单依据的主特色共 ${C.filter((c) => c.specialty).length} 个城市（共 ${C.length} 个地级单元），数量最多的类型`, items: types.map(([t, k]) => ({ label: DISTRICT_LABEL[t] || t, value: fmtStat(k, '个') })) },
    ] });
  }

  // 4 交通
  {
    const air = topN(C, (c) => c.facilities?.airports?.length || null);
    const portCities = C.filter((c) => (c.facilities?.ports?.length || 0) > 0);
    const portByProv = new Map();
    for (const c of portCities) portByProv.set(c.province_adcode, (portByProv.get(c.province_adcode) || 0) + 1);
    const pp = [...portByProv.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
    const tr = topN(provRows, (r) => r.transport || null);
    advisors.push({ id: 'transport', name: '交通顾问', icon: '◇', obs: [
      { text: '机场数量最多的城市', items: air.map((c) => cityItem(c, c.facilities.airports.length, '个')) },
      { text: `列入交通运输部港口统计的城市共 ${portCities.length} 个，按省级单元计数前 5（台湾省不在该统计内）`, items: pp.map(([code, k]) => ({ label: provName(code), value: fmtStat(k, '个'), prov: m.provByCode.get(code) })) },
      { text: '交通设施格（机场 / 港口 / 高铁枢纽）最多的 5 个省级单元', items: tr.map((r) => provStatItem(r, r.transport, '格')) },
    ] });
  }

  // 5 能源：省级装机、核电、特大水电（都来自设施表，不用格子数）
  {
    const pf = (k) => (p) => p.facilities?.[k];
    const cap = topN(P, pf('power_capacity_mw'));
    const nukeProv = topN(P, (p) => p.facilities?.nuclear_plants || null);
    const marks = m.energyMarks || [];
    const nItems = marks.filter((g) => g.kind === 'nuclear').reduce((a, g) => a + g.items.length, 0);
    const nCap = marks.filter((g) => g.kind === 'nuclear').reduce((a, g) => a + g.capacity_mw, 0);
    const hydro = marks.filter((g) => g.kind === 'hydro_mega').flatMap((g) => g.items).sort((a, b) => (b.capacity_mw || 0) - (a.capacity_mw || 0));
    const cityOfPlant = (name) => C.find((c) => (c.facilities?.mega_hydro || []).some((x) => (m.plantName?.get(x) || x) === name)) || null;
    advisors.push({ id: 'energy', name: '能源顾问', icon: '⚡', obs: [
      { text: '大型电站（≥300MW）装机合计最多的 5 个省级单元（WRI 数据库，约 2019~2020 年口径，之后投产的未计入）', items: cap.map((p) => provItem(p, p.facilities.power_capacity_mw, 'MW')) },
      { text: `2025 年运行核电站 ${nItems} 座，合计约 ${fmtNum(nCap)} MW；按省级单元计数`, items: nukeProv.map((p) => provItem(p, p.facilities.nuclear_plants, '座')) },
      { text: `装机 ≥5GW 的特大水电站 ${hydro.length} 座，按装机排序。口径：已全部投产的现有装机，按运营方官方数字（长江电力、三峡集团、云南省政府）；规划扩建未投产的不算，所以龙滩（现有 4,900 MW，规划 6,300 MW）不在内`, items: hydro.map((e) => { const c = cityOfPlant(e.name); return { label: e.name, value: fmtValue(e.capacity_mw, 'MW'), city: c || undefined }; }) },
    ] });
  }

  // 6 科教
  {
    const uni = topN(C, (c) => c.facilities?.universities);
    const dfc = topN(C, (c) => c.facilities?.double_first_class || null);
    const col = topN(P, ps('college_per_100k'));
    advisors.push({ id: 'science', name: '科教顾问', icon: '■', obs: [
      { text: '高校数量最多的 5 个城市（教育部名单，台湾省不在名单内）', items: uni.map((c) => cityItem(c, c.facilities.universities, '所')) },
      { text: '双一流高校数量最多的 5 个城市', items: dfc.map((c) => cityItem(c, c.facilities.double_first_class, '所')) },
      { text: `每 10 万人中大学学历人数最高的 5 个省级单元${missingNote(P, ps('college_per_100k'), '省级单元')}`, items: col.map((p) => provItem(p, p.stats.college_per_100k, '人')) },
    ] });
  }

  // 7 文旅
  {
    const wp = topN(provRows, (r) => r.wonder || null);
    const byType = new Map();
    for (const w of m.wonders) byType.set(w.type, (byType.get(w.type) || 0) + 1);
    const heritage = m.wonders.filter((w) => w.type === 'world_heritage').sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999)).slice(0, 5);
    advisors.push({ id: 'culture', name: '文旅顾问', icon: '★', obs: [
      { text: '奇观数量最多的 5 个省级单元', items: wp.map((r) => provStatItem(r, r.wonder, '处')) },
      { text: `全部 ${m.wonders.length} 处奇观按类型计数`, items: [...byType.entries()].map(([t, k]) => ({ label: WONDER_TYPE_LABEL[t] || t, value: fmtStat(k, '处') })) },
      { text: '世界遗产类奇观按评选规则排名前 5', items: heritage.map((w) => ({ label: w.name, value: `第 ${w.rank ?? '—'} 位`, wonder: w })) },
    ] });
  }

  // 8 生态
  {
    const forest = topN(provRows.filter((r) => r.land >= 5), (r) => r.forest / r.land);
    const elev = topN(provRows.filter((r) => r.elevN), (r) => r.elevSum / r.elevN);
    const landCells = m.cells.filter((c, i) => c.prov && !m.isWater(i));
    const byT = new Map();
    for (const c of landCells) byT.set(c.terrain, (byT.get(c.terrain) || 0) + 1);
    const tt = [...byT.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
    advisors.push({ id: 'ecology', name: '生态顾问', icon: '❖', obs: [
      { text: '林地格占比最高的 5 个省级单元（每格按出现最多的地表类型计，不等于森林覆盖率）', items: forest.map((r) => provStatItem(r, (r.forest / r.land) * 100, '%')) },
      { text: '平均海拔最高的 5 个省级单元', items: elev.map((r) => provStatItem(r, r.elevSum / r.elevN, '米')) },
      { text: `全部 ${fmtNum(landCells.length)} 个陆地格中占比最高的地形`, items: tt.map(([t, k]) => ({ label: TERRAIN_LABEL[t] || t, value: `${fmtPct((k / landCells.length) * 100)}` })) },
    ] });
  }

  // 9 城市群
  {
    const agg = new Map();
    for (const c of C) for (const cl of c.clusters || []) {
      let a = agg.get(cl);
      if (!a) agg.set(cl, (a = { name: cl, n: 0, gdp: 0, pop: 0 }));
      a.n++;
      if (isNum(c.stats.gdp_yi)) a.gdp += c.stats.gdp_yi;
      if (isNum(c.stats.population_wan)) a.pop += c.stats.population_wan;
    }
    const rows = [...agg.values()];
    const byN = topN(rows, (r) => r.n, 3);
    const byG = topN(rows, (r) => r.gdp, 3);
    const inCl = C.filter((c) => c.clusters?.length && isNum(c.stats.gdp_yi));
    const allG = C.filter((c) => isNum(c.stats.gdp_yi)).reduce((a, c) => a + c.stats.gdp_yi, 0);
    const shareG = allG ? (inCl.reduce((a, c) => a + c.stats.gdp_yi, 0) / allG) * 100 : null;
    advisors.push({ id: 'clusters', name: '城市群顾问', icon: '⬢', obs: [
      { text: '收录城市最多的 3 个城市群', items: byN.map((r) => ({ label: r.name, value: fmtStat(r.n, '个城市') })) },
      { text: '城市 GDP 合计最高的 3 个城市群', items: byG.map((r) => ({ label: r.name, value: fmtValue(r.gdp, '亿元') })) },
      { text: `纳入城市群的城市 GDP 合计占全部有数据城市的 ${fmtPct(shareG)}（${inCl.length} 个城市）` },
    ] });
  }

  return advisors;
}
