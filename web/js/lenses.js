// 视角（lens）求值：把 lenses.json 里的一条定义变成“每格颜色 + 图例 + 取值函数”。
//
// field 语法：
//   terrain | land                 格子分类字段
//   elev_m | pop | gdp             格子数值字段
//   pop_density | gdp_density      派生：每平方公里人口（人）/ GDP（万元）
//   pref.<stat>                    所在地级市 stats，缺失时退回所在省份同名字段
//   prov.<stat>                    所在省份 stats
//   city.clusters | city.specialty 所在地级市的城市群 / 特色城区类别
//   features:<a>|<b>               有这些设施的格子（底图压暗，设施高亮）
import {
  TERRAIN_LABEL, LAND_LABEL, FEATURE_META, DISTRICT_LABEL, DISTRICT_COLOR, WONDER_TYPE_LABEL, CLUSTER_COLOR,
} from './config.js';
import { buildLut, mix, quantile, isNum, niceTicks, fmtValue, fmtCompact, fmtShare, derivedFields } from './util.js';
import { drawDistrict, drawBadge } from './glyphs.js';

export const URBAN_NOTE = '城镇＝遥感建成区像元 ≥35% 的格子（GLAD 2020 土地覆盖）。遥感建成区含农村居民点和道路，范围大于官方“城区”统计口径。';

export const TERRAIN_COLOR = {
  plains: '#a7b37c', grassland: '#8eab69', hills: '#a3976b', mountains: '#87796a', plateau: '#ad9d7b',
  desert: '#cdb688', forest: '#5d8758', wetland: '#6b9789', snow: '#e3e8ea', urban: '#b3a596', island: '#c9bd8f',
  water: '#182a3d', coast: '#1e354d',
};
export const LAND_COLOR = {
  cropland: '#c2bd76', forest: '#557f51', grassland: '#93ad6c', shrub: '#8f8a62', bare: '#c9b48c', snow: '#eef1f2',
  water: '#1d3044', wetland: '#5f9384', urban: '#a99c90',
};
const WATER = '#132233', COAST = '#192d42';
export const NODATA = '#4a4d54';
const CAT_PALETTE = ['#6fa3d6', '#d6a35b', '#79b38a', '#c97a7a', '#a88fd0', '#5fb7b5', '#cfc06a', '#d08bb0', '#8aa0b8',
  '#b5835a', '#7fae5e', '#5d8fc2', '#c4a07a', '#9cc4d8', '#b8b08a', '#cf9178', '#86c1a1', '#a3a3d6', '#d9c7a1'];

function hashNoise(q, r) {
  const h = Math.sin(q * 127.1 + r * 311.7) * 43758.5453;
  return h - Math.floor(h); // 0..1
}

function terrainColor(c) {
  const base = TERRAIN_COLOR[c.terrain] || '#8a8a7a';
  if (c.terrain === 'water' || c.terrain === 'coast') return base;
  const tint = LAND_COLOR[c.land];
  let col = tint ? mix(base, tint, c.land === 'urban' ? 0.55 : 0.28) : base;
  const k = Math.floor(hashNoise(c.q, c.r) * 3) - 1; // -1/0/1 三档明暗，做出纹理感
  if (k) col = mix(col, k > 0 ? '#ffffff' : '#000000', 0.045);
  return col;
}

function dimColor(c) {
  if (c.terrain === 'water') return WATER;
  if (c.terrain === 'coast') return COAST;
  return mix(TERRAIN_COLOR[c.terrain] || '#777', '#1a1e24', 0.68);
}

function waterColor(c) { return c.terrain === 'coast' ? COAST : WATER; }

function statOf(obj, k) { return obj && isNum(obj[k]) ? obj[k] : null; }

/** 返回 (i) => { value, fallback } */
function numericGetter(field, model) {
  const { cells, cellArea } = model;
  if (field === 'pop_density') return (i) => ({ value: isNum(cells[i].pop) ? (cells[i].pop * 10000) / cellArea : null, est: cells[i].est_pop });
  if (field === 'gdp_density') return (i) => ({ value: isNum(cells[i].gdp) ? (cells[i].gdp * 10000) / cellArea : null, est: cells[i].est_gdp });
  if (field === 'pop') return (i) => ({ value: isNum(cells[i].pop) ? cells[i].pop : null, est: cells[i].est_pop });
  if (field === 'gdp') return (i) => ({ value: isNum(cells[i].gdp) ? cells[i].gdp : null, est: cells[i].est_gdp });
  if (field.startsWith('pref.')) {
    const k = field.slice(5);
    return (i) => {
      const city = model.prefCity(i);
      const v = statOf(city?.stats, k);
      if (v !== null) return { value: v, level: '地级', est: derivedFields(city).has(k) };
      const prov = model.provOf(i);
      const pv = statOf(prov?.stats, k);
      return { value: pv, level: pv !== null ? '省级' : null, fallback: pv !== null, est: pv !== null && derivedFields(prov).has(k) };
    };
  }
  if (field.startsWith('prov.')) {
    const k = field.slice(5);
    return (i) => { const prov = model.provOf(i); const v = statOf(prov?.stats, k); return { value: v, level: '省级', est: v !== null && derivedFields(prov).has(k) }; };
  }
  return (i) => ({ value: isNum(cells[i][field]) ? cells[i][field] : null });
}

export function buildLens(lens, model) {
  const { cells, n } = model;
  const field = lens.field || 'terrain';
  const colors = new Array(n);
  const out = { lens, colors, legend: null, featureSet: null, valueAt: () => null, dimBase: false };

  // ---------------- 地形 / 土地覆盖
  if (field === 'terrain' || field === 'land') {
    const pal = lens.palette && typeof lens.palette === 'object' && !Array.isArray(lens.palette) ? lens.palette : null;
    const labels = field === 'terrain' ? TERRAIN_LABEL : LAND_LABEL;
    const basePal = field === 'terrain' ? TERRAIN_COLOR : LAND_COLOR;
    const present = new Set();
    for (let i = 0; i < n; i++) {
      const c = cells[i];
      const v = c[field];
      present.add(v);
      if (pal && pal[v]) colors[i] = pal[v];
      else if (field === 'terrain') colors[i] = terrainColor(c);
      else colors[i] = c.terrain === 'water' || c.terrain === 'coast' ? waterColor(c) : (LAND_COLOR[v] || NODATA);
    }
    const items = Object.keys(labels).filter((k) => present.has(k)).map((k) => ({
      label: labels[k], color: (pal && pal[k]) || basePal[k], tip: k === 'urban' ? URBAN_NOTE : undefined,
    }));
    if (present.has(null) || present.has(undefined)) items.push({ label: '缺', color: NODATA });
    out.legend = { type: 'category', items };
    if (present.has('urban')) out.legend.note = '城镇＝遥感建成区（GLAD 2020）≥35% 的格子，含农村居民点和道路，范围大于官方城区统计。';
    out.valueAt = (i) => {
      const v = cells[i][field];
      return { text: (labels[v] || v || '缺') + (v === 'urban' ? '（遥感建成区，含农村居民点）' : '') };
    };
    return out;
  }

  // ---------------- 设施
  if (field.startsWith('features:')) {
    const want = field.slice(9).split('|').filter(Boolean);
    out.featureSet = new Set(want);
    out.dimBase = true;
    for (let i = 0; i < n; i++) colors[i] = dimColor(cells[i]);
    const cnt = (f) => model.featureCells.reduce((a, i) => a + (cells[i].features.includes(f) ? 1 : 0), 0);
    if (want.length === 1 && want[0] === 'wonder') {
      const byType = new Map();
      for (const w of model.wonders) byType.set(w.type, (byType.get(w.type) || 0) + 1);
      out.legend = { type: 'category', items: [...byType].map(([t, k]) => ({ label: `${WONDER_TYPE_LABEL[t] || t} ${k}`, draw: (c, x, y) => drawBadge(c, t, x, y, 5.6, false, false) })),
        note: `共 ${model.wonders.length} 处，形状区分类型；同一格有多处时只画优先级最高的一个，其余在奇观面板里。` };
    } else {
      out.legend = { type: 'category', items: want.map((f) => ({ label: `${FEATURE_META[f]?.label || f} ${cnt(f)} 格`, color: FEATURE_META[f]?.color || '#ddd', glyph: f })) };
      if (want.includes('nuclear')) {
        const nk = model.energyMarks.filter((g) => g.kind === 'nuclear').reduce((a, g) => a + g.items.length, 0);
        const hy = model.energyMarks.filter((g) => g.kind === 'hydro_mega').reduce((a, g) => a + g.items.length, 0);
        out.legend.note = `电站＝装机 ≥300MW（WRI 数据库，约 2019~2020 年口径；之后新建的和绝大部分风电、光伏未画，不等于全部电站）。核电 ${nk} 座运行（2025 年）、特大水电 ${hy} 座（现有装机 ≥5GW，按运营方官方数字）单独标出并写名字，三峡加框。同格既有核电又有其他电站时只画核电图标。`;
      }
    }
    const wonderAt = new Map();
    for (const w of model.wonders) if (w.cellIdx >= 0) (wonderAt.get(w.cellIdx) || wonderAt.set(w.cellIdx, []).get(w.cellIdx)).push(w.name);
    out.valueAt = (i) => {
      const has = cells[i].features.filter((f) => out.featureSet.has(f));
      return { text: has.length ? has.map((f) => (f === 'wonder' && wonderAt.has(i) ? wonderAt.get(i).join('、') : FEATURE_META[f]?.label || f)).join('、') : '无' };
    };
    return out;
  }

  // ---------------- 城市分类（城市群 / 特色城区）
  if (field === 'city.clusters' || field === 'city.specialty') {
    const isCluster = field === 'city.clusters';
    const userPal = lens.palette && !Array.isArray(lens.palette) ? lens.palette : {};
    const catColor = new Map();
    const catOf = (city) => {
      if (!city) return null;
      if (isCluster) return city.clusters?.[0] || null;
      return city.specialty?.district_type || null;
    };
    const cats = [];
    for (const c of model.cities) {
      const k = catOf(c);
      if (k && !catColor.has(k)) {
        catColor.set(k, userPal[k] || (isCluster ? CLUSTER_COLOR[k] : DISTRICT_COLOR[k]) || CAT_PALETTE[catColor.size % CAT_PALETTE.length]);
        cats.push(k);
      }
    }
    for (let i = 0; i < n; i++) {
      const c = cells[i];
      if (model.isWater(i)) { colors[i] = waterColor(c); continue; }
      const k = catOf(model.prefCity(i));
      colors[i] = k ? mix(catColor.get(k), '#20242b', 0.18) : mix(TERRAIN_COLOR[c.terrain] || '#777', '#1a1e24', 0.72);
    }
    const label = (k) => (isCluster ? k : DISTRICT_LABEL[k] || k);
    const nOf = new Map();
    for (const c of model.cities) { const k = catOf(c); if (k) nOf.set(k, (nOf.get(k) || 0) + 1); }
    cats.sort((a, b) => nOf.get(b) - nOf.get(a));
    out.catColor = catColor;
    out.legend = {
      type: 'category', wide: isCluster,
      items: cats.map((k) => ({
        label: `${label(k)} ${nOf.get(k)}`, color: catColor.get(k),
        draw: isCluster ? undefined : (c, x, y) => drawDistrict(c, k, x, y, 6.5),
      })).concat([{ label: isCluster ? '未纳入城市群' : '无官方名单依据', color: '#3b3f45' }]),
      note: isCluster
        ? '按城市的第一个所属城市群上色，数字为城市个数；群名写在成员城市的平均位置。'
        : '按城市的主特色上色，数字为城市个数；放大后城市周边的小六边形是该市全部特色条目，悬停看名字和依据。',
    };
    out.valueAt = (i) => {
      const city = model.prefCity(i);
      if (!city) return { text: '缺' };
      if (isCluster) return { text: city.clusters?.length ? city.clusters.join('、') : '未纳入' };
      return { text: city.specialty?.label || label(catOf(city)) || '缺' };
    };
    return out;
  }

  // ---------------- 数值：分档上色（长尾指标用对数分档），图例逐档标界值
  const get = numericGetter(field, model);
  const massField = ['pop', 'gdp', 'pop_density', 'gdp_density'].includes(field);
  const hasMass = (c) => (isNum(c.pop) && c.pop > 0) || (isNum(c.gdp) && c.gdp > 0);
  const vals = new Array(n);
  const sample = [];
  let hasEst = false, hasFallback = false;
  for (let i = 0; i < n; i++) {
    // 水域格一般不上色；但人口、GDP 类视角里，分到了人口或 GDP 的水域格（约 80 个，含天津、苏州沿岸）照常上色，否则约 349 万人从密度图上消失
    if (model.isWater(i) && !(massField && hasMass(model.cells[i]))) { vals[i] = null; continue; }
    const r = get(i);
    vals[i] = r;
    if (isNum(r.value)) { sample.push(r.value); if (r.est) hasEst = true; if (r.fallback) hasFallback = true; }
  }
  sample.sort((a, b) => a - b);
  const log = lens.scale === 'log';
  let [lo, hi] = lens.legend?.domain || [quantile(sample, 0.02), quantile(sample, 0.98)];
  if (log) { lo = Math.max(lo, 1e-6); hi = Math.max(hi, lo * 10); }
  if (!(hi > lo)) hi = lo + 1;
  const palette = Array.isArray(lens.palette) && lens.palette.length >= 2 ? lens.palette : ['#1f2a35', '#3f7f86', '#d8e3a0'];
  let breaks = lens.legend?.breaks || classBreaks(lo, hi, log);
  // 没有任何格子落进去的档去掉（图例不出现“0 格”的档），至少保留 3 档
  {
    const cnt = new Array(breaks.length + 1).fill(0);
    for (const v of sample) { let k = 0; while (k < breaks.length && v >= breaks[k]) k++; cnt[k]++; }
    let b = breaks.slice(), c = cnt.slice();
    for (;;) {
      if (b.length < 3) break;
      const z = c.indexOf(0);
      if (z < 0) break;
      const bi = z === 0 ? 0 : z - 1; // 空档并入相邻档：删掉它与邻档之间的界值
      b.splice(bi, 1);
      const merged = c[bi] + c[bi + 1]; c.splice(bi, 2, merged);
    }
    breaks = b;
  }
  const K = breaks.length + 1;
  const lut = buildLut(palette, Math.max(2, K));
  const classOf = (v) => { let k = 0; while (k < breaks.length && v >= breaks[k]) k++; return k; };
  const classCount = new Array(K).fill(0);
  for (let i = 0; i < n; i++) {
    const c = cells[i];
    if (vals[i] === null) { colors[i] = waterColor(c); continue; }
    const v = vals[i].value;
    if (isNum(v)) { const k = classOf(v); colors[i] = lut[k]; classCount[k]++; } else colors[i] = NODATA;
  }
  const unit = lens.unit || '';
  const fmtB = (v) => fmtCompact(v, unit === '%' ? '%' : '');
  out.legend = {
    type: 'classes', log, unit,
    classes: lut.slice(0, K).map((color, k) => ({
      color, count: classCount[k],
      label: k === 0 ? `< ${fmtB(breaks[0])}` : k === K - 1 ? `≥ ${fmtB(breaks[K - 2])}` : `${fmtB(breaks[k - 1])} ~ ${fmtB(breaks[k])}`,
    })),
    breaks: breaks.map(fmtB),
    hasNoData: vals.some((r) => r && !isNum(r.value)),
    hasEst, hasFallback,
  };
  out.valueAt = (i) => {
    const r = vals[i];
    if (!r) return { text: '—' };
    const tags = [];
    if (r.level && isNum(r.value)) tags.push(r.level);
    if (r.est && isNum(r.value)) tags.push(field.includes('.') ? '推算' : '含估算');
    const txt = /_share$/.test(field) ? fmtShare(r.value) : fmtValue(r.value, unit);
    return { text: txt + (tags.length ? `（${tags.join('，')}）` : ''), value: r.value, est: !!r.est };
  };
  return out;
}

/**
 * 分档界值 breaks：第 0 档 < breaks[0]，第 k 档 [breaks[k-1], breaks[k])，末档 ≥ 最后一个界值。
 * 线性取整齐步长；对数优先 1-3-10，界值太少换 1-2-5，太多只留 10 的整次幂。界值 4~7 个。
 */
export function classBreaks(lo, hi, log) {
  const ok = (b) => b.length >= 4 && b.length <= 7;
  if (log) {
    const tries = [[1, 3], [1, 2, 3, 5], [1, 2, 5], [1]];
    let best = null;
    for (const ms of tries) {
      const v = [];
      for (let e = Math.floor(Math.log10(lo)) - 1; e <= Math.ceil(Math.log10(hi)); e++) for (const m of ms) v.push(+(m * 10 ** e).toPrecision(6));
      const b = v.filter((x) => x > lo * 1.0001 && x <= hi * 1.0001);
      if (ok(b)) return b;
      if (!best || Math.abs(b.length - 5) < Math.abs(best.length - 5)) best = b;
    }
    return best;
  }
  let best = null;
  for (const n of [5, 6, 7, 4, 3]) {
    const b = niceTicks(lo, hi, n).filter((v) => v > lo && v <= hi);
    if (ok(b)) return b;
    if (!best || Math.abs(b.length - 5) < Math.abs(best.length - 5)) best = b;
  }
  return best;
}
