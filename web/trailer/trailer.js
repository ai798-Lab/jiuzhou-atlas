// 九州图鉴 · 30 秒预告片 v2
// 时间轴驱动：render(t) 是 t 的纯函数，requestAnimationFrame 只负责推进 t。
// ?t=秒 跳到任意时刻；?export=1 隐藏控件、不自动播放（录制脚本逐帧调用 window.__trailer.seek）。
// 只读 ../data/ 与 ../js/ 的模块；徽记、徽章、金币直接复用 ../js/glyphs.js 的画法函数。
// 主页面 map.js 里的格子立体描边、地形纹理、水面波纹没有导出，这里照原逻辑复制一份（见 drawCellsDirect 一节），不改 web/js。
import { loadData } from '../js/data.js';
import { buildLens } from '../js/lenses.js';
import { mix, hexToRgb, rgbToHex, isNum } from '../js/util.js';
import { drawEmblem, drawBadge, drawDistrict, drawCoin } from '../js/glyphs.js';
import { DISTRICT_META } from '../js/config.js';

const W = 1920, H = 1080, DUR = 30;
const FONT = '-apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif';
const SAFE = { x0: 96, y0: 54, x1: 1824, y1: 1026 };           // 标题安全区（左右 5%、上下 5%）
const INSET = { x: 1524, y: 470, w: 300, h: 556, head: 60 };    // 南海诸岛小图（右下角，安全区内）
const MAP_RECT = { x0: 336, y0: 54, x1: 1500, y1: 1026 };        // 全国视图摆放区（让开小图）
const BG = '#07090c';
const INK = '#f2ead8', MUTED = '#b4b0a2', GOLD = '#efcb6a';
const MIN_FONT = 36;
const T_Z = 2.5;              // 地形近景缩放（屏幕像素/公里）：单格约 62 像素，达到主页面高倍纹理档
const HMT = new Set(['710000', '810000', '820000']);

const params = new URLSearchParams(location.search);
const EXPORT = params.get('export') === '1';
if (EXPORT) document.body.classList.add('export');

const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');

// ---------------------------------------------------------------- 工具
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, u) => a + (b - a) * u;
const smooth = (u) => { u = clamp(u, 0, 1); return u * u * (3 - 2 * u); };
const ease = (u) => { u = clamp(u, 0, 1); return u < 0.5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2; };
const backOut = (u) => { u = clamp(u, 0, 1); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2; };
const seg = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const fadeInOut = (t, a, b, f = 0.3) => Math.min(seg(t, a, a + f), 1 - seg(t, b - f, b));
const hash2 = (q, r) => { const h = Math.sin(q * 127.1 + r * 311.7) * 43758.5453; return h - Math.floor(h); };
const shortName = (n) => n.replace(/市$/, '');
const fmtWanYi = (yi) => `${(yi / 1e4).toFixed(2)}万亿`;

// ---------------------------------------------------------------- 数据准备
let M = null;          // 数据模型
let S = null;          // 预告片用到的派生数据（全部从数据算）
let frame = null;      // 当前帧的文字框记录（自检用）

async function init() {
  M = await loadData('../data/');
  const cells = M.cells;

  // 全国合计口径：31 个省级行政区（不含港澳台）公报值相加
  const main31 = M.provinces.filter((p) => !HMT.has(p.adcode));
  const popWan = main31.reduce((a, p) => a + (p.stats.population_wan || 0), 0);
  const gdpYi = main31.reduce((a, p) => a + (p.stats.gdp_yi || 0), 0);
  const pcYuan = (gdpYi * 1e8) / (popWan * 1e4);
  const srcNames = new Set(M.sources.filter((s) => s.domain !== '致谢与本页方法').map((s) => s.name));
  const typeCount = (t) => M.wonders.filter((w) => w.type === t).length;

  // 西藏 + 青海陆地格的平均海拔
  let es = 0, ek = 0;
  for (const c of cells) if ((c.prov === '540000' || c.prov === '630000') && isNum(c.elev_m) && c.terrain !== 'water') { es += c.elev_m; ek++; }
  // 全国（有省级归属的格子）各地形格数
  const terr = {};
  for (const c of cells) if (c.prov && !HMT.has(c.prov)) terr[c.terrain] = (terr[c.terrain] || 0) + 1;

  S = {
    n: M.n, provCount: main31.length,
    popWan, gdpYi, pcYuan, sources: srcNames.size,
    wonderCount: { world_heritage: typeCount('world_heritage'), national_park: typeCount('national_park'), mega_project: typeCount('mega_project') },
    plateauElev: es / ek, plateauCells: ek, terr,
    dataYear: M.year || 2025,
  };
  S.text = {
    pop: `${(popWan / 1e4).toFixed(2)} 亿人`,
    gdp: `${(gdpYi / 1e4).toFixed(1)} 万亿元`,
    pc: `${(pcYuan / 1e4).toFixed(2)} 万元`,
    cells: S.n.toLocaleString('en-US'),
  };

  // 视角配色（直接用 lenses.json 的定义和公共 buildLens）
  const lensDef = (id) => M.lenses.find((l) => l.id === id);
  const terrain = buildLens(lensDef('terrain'), M).colors;
  const pop = buildLens(lensDef('pop_density'), M), gdp = buildLens(lensDef('gdp_density'), M);
  S.colors = { terrain: shadeTerrain(terrain), pop: pop.colors, gdp: gdp.colors };
  S.legend = { pop: pop.legend, gdp: gdp.legend };
  S.colors.dim = S.colors.terrain.map((c, i) => (M.isWater(i) ? mix(c, '#05070a', 0.35) : mix(c, '#0b0d11', 0.62)));
  // 陆地国界外侧的缓冲格不画（与主页面一致，只保留海岸一侧的近海）
  S.hidden = seaSideMask();

  // 奇观：世界遗产、国家公园、超级工程各取 2 处（名称以 wonders.json 为准）
  const W_PICK = [
    ['莫高窟', 'world_heritage', 'right'], ['长城', 'world_heritage', 'left'],
    ['三江源国家公园', 'national_park', 'above'], ['大熊猫国家公园', 'national_park', 'left'],
    ['三峡工程（三峡水利枢纽）', 'mega_project', 'right'], ['港珠澳大桥', 'mega_project', 'below'],
  ];
  S.wonders = W_PICK.map(([name, type, side]) => {
    const w = M.wonders.find((x) => x.name === name && x.type === type);
    if (!w) throw new Error(`wonders.json 里找不到 ${name}`);
    return { w, side, short: name.replace(/（.*）$/, '') };
  });
  const picked = new Set(S.wonders.map((o) => o.w));
  S.wonderBg = M.wonders.filter((w) => !picked.has(w) && Array.isArray(w.xy) && ['world_heritage', 'national_park', 'mega_project'].includes(w.type));

  // 特色城区：按 cities.json 的 specialty 选（只取有官方名单依据的城市）
  const C_PICK = ['宜昌市', '合肥市', '宁德市', '深圳市'];
  S.cities = C_PICK.map((name) => {
    const c = M.cities.find((x) => x.name === name);
    if (!c?.specialty) throw new Error(`${name} 缺特色城区数据`);
    const sp = c.specialty;
    const core = sp.label.replace(/（.*）$/, '');
    const paren = (sp.label.match(/（(.*)）$/) || [])[1] || '';
    let note = paren;
    if (!note) {
      const m = sp.evidence.match(/合计装机约 ([\d.]+) GW/);
      if (m) note = `市内大型电站装机约 ${m[1]} GW`;
      else note = sp.evidence.split('：')[0];
    }
    return { c, dtype: sp.district_type, title: sp.district_type === core ? core : `${sp.district_type} · ${core}`, note, outline: prefOutline(c.adcode) };
  });

  buildPaths();
  // 台湾范围（约 119.9–122.1°E、21.9–25.3°N）的世界坐标框：取落在经纬度框内的格子，外扩一格，自检用
  S.twBox = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const c of M.cells) {
    if (String(c.prov) !== "710000" || c.lon < 119.9 || c.lon > 122.1 || c.lat < 21.9 || c.lat > 25.3) continue;
    S.twBox.x0 = Math.min(S.twBox.x0, c.x); S.twBox.x1 = Math.max(S.twBox.x1, c.x);
    S.twBox.y0 = Math.min(S.twBox.y0, c.y); S.twBox.y1 = Math.max(S.twBox.y1, c.y);
  }
  S.twBox.x0 -= 25; S.twBox.x1 += 25; S.twBox.y0 -= 25; S.twBox.y1 += 25;
  S.twC = [(S.twBox.x0 + S.twBox.x1) / 2, (S.twBox.y0 + S.twBox.y1) / 2];
  S.twPts = [];
  for (const poly of S.border.polys) for (const [x, y] of poly) if (x >= S.twBox.x0 && x <= S.twBox.x1 && y >= S.twBox.y0 && y <= S.twBox.y1) S.twPts.push([x, y]);
  pickTerrainSpot();
  buildCameras();
  buildInsetCache();
  S.natCache = new Map();
  for (const k of ['terrain', 'dim']) natCache(k, 'N');
  for (const k of ['terrain', 'pop', 'gdp']) natCache(k, 'NL');
}

// 主页面同款的近海判别（map.js 的 seaSideMask 原样复制）：鸭绿江口以南、北仑河口以东为海
const SEA_POLY = [[124.28, 41.3], [124.28, 39.9], [124.75, 39.55], [125.4, 39.0], [125.6, 37.6], [126.2, 34.0], [132, 30], [132, 0],
  [100, 0], [104.5, 10], [105.9, 18.8], [106.75, 20.2], [107.2, 20.85], [107.85, 21.35], [108.08, 21.52], [108.08, 41.3]];
function inPoly(x, y, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
function seaSideMask() {
  const out = new Uint8Array(M.n);
  for (let i = 0; i < M.n; i++) {
    const c = M.cells[i];
    if (c.prov || !M.isWater(i)) continue;
    if (!inPoly(c.lon, c.lat, SEA_POLY)) out[i] = 1;
  }
  return out;
}

// 地形近景选点：在青藏高原及周边五省区里找一个画面，山峰（含雪山）、森林、荒漠、湖面同框，且画面里全是国内格子
function pickTerrainSpot() {
  const hw = (W / 2) / T_Z, hh = (H / 2) / T_Z;
  const PROVS = new Set(['540000', '630000', '510000', '620000', '650000']);
  let best = null;
  for (let i = 0; i < M.n; i++) {
    const c = M.cells[i];
    if (!PROVS.has(c.prov) || (c.q & 1) || (c.r & 1)) continue;
    const idxs = M.query(M.X[i] - hw, M.Y[i] - hh, M.X[i] + hw, M.Y[i] + hh);
    let peak = 0, snow = 0, forest = 0, desert = 0, water = 0, foreign = 0;
    for (const j of idxs) {
      const d = M.cells[j];
      if (!d.prov) { foreign++; continue; }
      if (d.terrain === 'mountains' || d.terrain === 'snow') { peak++; if (d.terrain === 'snow' || (isNum(d.elev_m) && d.elev_m > 3500)) snow++; }
      else if (d.terrain === 'forest') forest++;
      else if (d.terrain === 'desert') desert++;
      else if (d.terrain === 'water') water++;
    }
    if (foreign || peak < 6 || snow < 4 || forest < 6 || desert < 6 || water < 4) continue;
    const score = Math.min(peak, 40) + Math.min(snow, 20) + Math.min(forest, 40) + Math.min(desert, 40) + Math.min(water, 20);
    if (!best || score > best.score) best = { i, score, peak, snow, forest, desert, water };
  }
  if (!best) throw new Error('找不到地形近景位置');
  const c = M.cells[best.i];
  S.spot = { ...best, x: M.X[best.i], y: M.Y[best.i], prov: M.provByCode.get(c.prov)?.name || '', lon: c.lon, lat: c.lat };
}

// 地形底色加一层按海拔梯度算的明暗（光从西北来），让高原、山脉、盆地的纹理读得出来
function shadeTerrain(base) {
  const { cells, n } = M;
  const out = new Array(n);
  const E = (q, r, fb) => { const i = M.cellAt(q, r); if (i < 0) return fb; const e = cells[i].elev_m; return isNum(e) ? e : fb; };
  const hx = M.hexKm, hy = (M.hexKm * Math.sqrt(3)) / 2;
  const L = [-0.55, 0.55, 0.63]; const Ln = Math.hypot(...L); L[0] /= Ln; L[1] /= Ln; L[2] /= Ln;
  for (let i = 0; i < n; i++) {
    const c = cells[i];
    if (M.isWater(i) || !isNum(c.elev_m)) { out[i] = base[i]; continue; }
    const e0 = c.elev_m, q = c.q, r = c.r;
    const gx = (E(q + 1, r, e0) - E(q - 1, r, e0)) / (2 * hx * 1000);
    const gy = ((E(q, r + 1, e0) + E(q - 1, r + 1, e0)) - (E(q, r - 1, e0) + E(q + 1, r - 1, e0))) / (4 * hy * 1000);
    const k = 9;
    const nx = -gx * k, ny = -gy * k, nz = 1, nn = Math.hypot(nx, ny, nz);
    let b = (nx * L[0] + ny * L[1] + nz * L[2]) / nn / L[2];
    b = clamp(b, 0.62, 1.3);
    b = Math.round(b * 20) / 20;      // 量化，减少颜色种类
    const rgb = hexToRgb(base[i]);
    out[i] = rgbToHex(rgb.map((v) => v * b));
  }
  return out;
}

// 地级单元的外轮廓（六边形外边）
function prefOutline(adcode) {
  const { cells, n } = M;
  const segs = [];
  const nb = [[1, 0], [0, 1], [-1, 1], [-1, 0], [0, -1], [1, -1]];
  const r = M.size;
  // 尖顶六边形：角在 30°+60°k；邻居方向与边的对应用中点判断
  for (let i = 0; i < n; i++) {
    if (cells[i].pref !== adcode) continue;
    const x = M.X[i], y = M.Y[i];
    for (const [dq, dr] of nb) {
      const j = M.cellAt(cells[i].q + dq, cells[i].r + dr);
      if (j >= 0 && cells[j].pref === adcode) continue;
      // 邻居中心方向
      const nx = M.hexKm * (dq + dr / 2), ny = (M.hexKm * Math.sqrt(3) / 2) * dr;
      const ang = Math.atan2(ny, nx);
      const a0 = ang - Math.PI / 6, a1 = ang + Math.PI / 6;
      segs.push([x + r * Math.cos(a0), y + r * Math.sin(a0), x + r * Math.cos(a1), y + r * Math.sin(a1)]);
    }
  }
  return segs;
}

// ---------------------------------------------------------------- 矢量图层
function linesToPath(src) {
  const p = new Path2D(); const polys = [];
  const walk = (x) => {
    if (!x) return;
    if (Array.isArray(x)) {
      if (x.length && typeof x[0]?.[0] === 'number') { if (x.length >= 2) polys.push(x); }
      else x.forEach(walk);
    } else if (typeof x === 'object') walk(x.coords || x.coordinates || x.points || x.lines);
  };
  walk(src);
  for (const pts of polys) { p.moveTo(pts[0][0], pts[0][1]); for (let k = 1; k < pts.length; k++) p.lineTo(pts[k][0], pts[k][1]); }
  return { path: p, polys };
}

function buildPaths() {
  const L = M.layers;
  S.prov = linesToPath(L.provinces);
  S.border = linesToPath(L.border);
  S.river = linesToPath((L.rivers || []).filter((r) => (r.scalerank ?? 9) <= 6 || r.name));
  S.nhLines = linesToPath(L.nanhai_inset?.lines);
}

// ---------------------------------------------------------------- 镜头
function frameRect(b, rect, pad = 1) {
  const bw = b.maxX - b.minX, bh = b.maxY - b.minY;
  const rw = rect.x1 - rect.x0, rh = rect.y1 - rect.y0;
  const z = Math.min(rw / bw, rh / bh) * pad;
  const rcx = (rect.x0 + rect.x1) / 2, rcy = (rect.y0 + rect.y1) / 2;
  const bcx = (b.minX + b.maxX) / 2, bcy = (b.minY + b.maxY) / 2;
  return { cx: bcx - (rcx - W / 2) / z, cy: bcy + (rcy - H / 2) / z, z };
}
// 让世界点 (x,y) 落在屏幕 (sx,sy)，缩放 z
const camAt = (x, y, sx, sy, z) => ({ cx: x - (sx - W / 2) / z, cy: y + (sy - H / 2) / z, z });

function twUnderInset(cam, m = 0) {
  for (const [x, y] of S.twPts) {
    const [sx, sy] = toScreen(cam, x, y);
    if (sx > INSET.x - m && sx < INSET.x + INSET.w + m && sy > INSET.y - m && sy < INSET.y + INSET.h + m) return true;
  }
  return false;
}

function provBounds(codes) {
  const b = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const c of codes) { const p = M.provBounds.get(c); if (!p) continue; b.minX = Math.min(b.minX, p.minX); b.minY = Math.min(b.minY, p.minY); b.maxX = Math.max(b.maxX, p.maxX); b.maxY = Math.max(b.maxY, p.maxY); }
  return b;
}


function buildCameras() {
  S.cam = {};
  S.cam.N = frameRect(M.fitBounds, MAP_RECT);
  // 数据视角段：全国图略缩小、靠右上，左下留出大数字的位置（不压国界）
  S.cam.NL = frameRect(M.fitBounds, { x0: 640, y0: 30, x1: 1500, y1: 860 });
  const tb = provBounds(['540000', '630000']);
  // 青藏高原：西藏、青海两省范围，放大到占满画面高度
  S.cam.P = frameRect(tb, { x0: 96, y0: 54, x1: 1500, y1: 1026 }, 1.12);
  // 地形近景：选点居中
  S.cam.T = camAt(S.spot.x, S.spot.y, W / 2, H / 2, T_Z);
  // 长三角：上海、苏州、南京、杭州、宁波、合肥的城市点范围
  const yrd = ['上海市', '苏州市', '南京市', '杭州市', '宁波市', '合肥市'].map((n) => M.cities.find((c) => c.name === n));
  const yb = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const c of yrd) { yb.minX = Math.min(yb.minX, c.xy[0]); yb.maxX = Math.max(yb.maxX, c.xy[0]); yb.minY = Math.min(yb.minY, c.xy[1]); yb.maxY = Math.max(yb.maxY, c.xy[1]); }
  S.cam.Y = frameRect({ minX: yb.minX - 140, maxX: yb.maxX + 120, minY: yb.minY - 120, maxY: yb.maxY + 120 }, { x0: 160, y0: 120, x1: 1460, y1: 960 });
  // 特色城区：城市放在画面中右，名牌放左上
  // 城市停留镜头：台湾若落进小图（例如宁德），把城市往左挪到台湾整体在 x<INSET.x-12 为止
  S.cam.C = S.cities.map(({ c }) => {
    let sx = 1060, cam = camAt(c.xy[0], c.xy[1], sx, 600, 1.75);
    while (sx > 700 && twUnderInset(cam, 12)) { sx -= 10; cam = camAt(c.xy[0], c.xy[1], sx, 600, 1.75); }
    return cam;
  });
  // 转场途经点（屏幕坐标，台湾中心走的路线）：x 取 1300 一列，在小图左边上下移动；y>1300 为小图下方画外，y<-150 为上方画外
  S.via = {
    NP: [[1300, 1300]],                 // 全国 -> 青藏：台湾先往下出画，再往右
    TN: 'cut',                          // 地形近景 -> 全国：切镜（见 cameraAt），不再甩到画外
    NY: [],                             // 全国 -> 长三角：台湾从小图左侧直线落到画外下方
    YN: [],                             // 长三角 -> 全国：台湾从画外下方直线回到小图左侧
    NC: [[[1300, 1300]], null, [[1300, 2100]], 'cut', 'cut'],
  };
  // 深圳 -> 全国：台湾在深圳镜头里位于右上画外，连续拉远会从小图上扫过，所以先切到“台湾已在小图左侧”的近景，再拉远到全国
  S.cam.Nin = camAt(S.twC[0], S.twC[1], 1240, 700, N_IN_Z);
  S.cities.forEach((o, k) => { o.place = platePlace(o, S.cam.C[k]); });
  buildGdpPlates();
  // 奇观名字：按候选方位选第一个不压国界、不与已放名字重叠的位置（名字带底板，避让范围按底板算）
  ctx.save(); ctx.font = `700 40px ${FONT}`;
  const placed = [];
  for (const o of S.wonders) {
    const [sx, sy] = toScreen(S.cam.N, o.w.xy[0], o.w.xy[1]);
    const w = ctx.measureText(o.short).width, h = 50;
    const order = [o.side, 'right', 'left', 'above', 'below', 'lr', 'll', 'ur', 'ul'];
    o.label = null;
    for (const [side, off] of [40, 70, 110].flatMap((d) => order.map((sd) => [sd, d]))) {
      const r = {
        right: [sx + off, sy - h / 2], left: [sx - off - w, sy - h / 2], above: [sx - w / 2, sy - off - h], below: [sx - w / 2, sy + off],
        lr: [sx + off, sy + off - 10], ll: [sx - off - w, sy + off - 10], ur: [sx + off, sy - off - h + 10], ul: [sx - off - w, sy - off - h + 10],
      }[side];
      const box = { x0: r[0], y0: r[1], x1: r[0] + w, y1: r[1] + h };
      const pb = { x0: box.x0 - 14, y0: box.y0 - 4, x1: box.x1 + 14, y1: box.y1 + 4 };
      if (pb.x0 < SAFE.x0 || pb.x1 > INSET.x - 10 || pb.y0 < SAFE.y0 || pb.y1 > SAFE.y1) continue;
      if (placed.some((p) => pb.x0 < p.x1 && pb.x1 > p.x0 && pb.y0 < p.y1 && pb.y1 > p.y0)) continue;
      if (hitsBorder(S.cam.N, pb, 6)) continue;
      // 不压其他被点亮奇观的徽章
      if (S.wonders.some((q) => q !== o && (() => { const [qx, qy] = toScreen(S.cam.N, q.w.xy[0], q.w.xy[1]); return qx > pb.x0 - 24 && qx < pb.x1 + 24 && qy > pb.y0 - 24 && qy < pb.y1 + 24; })())) continue;
      o.label = { x: box.x0, y: (box.y0 + box.y1) / 2 - sy, dx: box.x0 - sx };
      {  // 名字与徽章之间加一条引线（画在国界之下）
        const lx = clamp(sx, pb.x0, pb.x1), ly = clamp(sy, pb.y0, pb.y1);
        const ang = Math.atan2(ly - sy, lx - sx);
        o.label.lead = [Math.cos(ang) * 24, Math.sin(ang) * 24, lx - sx, ly - sy];
      }
      placed.push(pb); break;
    }
    if (!o.label) console.warn('奇观名字找不到位置', o.short);
  }
  ctx.restore();
}

// 长三角 GDP 名牌：长三角城市群里落在镜头内的城市，按 GDP 从高到低逐个找位置（不出安全区、不碰小图与左上字幕、不压国界、不互相重叠）
const GP = { fs: 40, nfs: 36, g: 15, h: 62, pad: 16 };
const EMB_R = { megacity: 17, large: 14, medium: 12, small: 10 };
function buildGdpPlates() {
  const cam = drift(S.cam.Y, 1.01);
  const cand = M.cities.filter((c) => c.clusters?.includes('长三角') && isNum(c.stats?.gdp_yi) && Array.isArray(c.xy))
    .map((c) => ({ c, sxy: toScreen(cam, c.xy[0], c.xy[1]) }))
    .filter(({ sxy: [x, y] }) => x > SAFE.x0 + 30 && x < INSET.x - 40 && y > SAFE.y0 + 200 && y < SAFE.y1 - 30)
    .sort((a, b) => b.c.stats.gdp_yi - a.c.stats.gdp_yi);
  S.yrdCap = { x0: SAFE.x0, y0: SAFE.y0, x1: 980, y1: SAFE.y0 + 170 };   // 左上字幕底板占位
  const placed = [], leads = [], out = [];
  const embBox = (c, sx, sy) => { const R = EMB_R[c.tier] || 10; return { c, x0: sx - R * 1.4, x1: sx + R * 1.4, y0: sy - R * 1.3, y1: sy + R * 1.1 }; };
  const allEmb = cand.slice(0, 12).map(({ c, sxy }) => embBox(c, sxy[0], sxy[1]));   // 排名靠前城市的徽记位置都要让开
  ctx.save();
  for (const { c, sxy } of cand) {
    if (out.length >= 8) break;
    const [sx, sy] = sxy;
    const R = EMB_R[c.tier] || 10;
    const myEmb = embBox(c, sx, sy);
    if (placed.some((p) => myEmb.x0 < p.x1 && myEmb.x1 > p.x0 && myEmb.y0 < p.y1 && myEmb.y1 > p.y0)) continue;
    const name = shortName(c.name), num = fmtWanYiOrYi(c.stats.gdp_yi);
    ctx.font = `700 ${GP.fs}px ${FONT}`; const nameW = ctx.measureText(name).width;
    ctx.font = `700 ${GP.nfs}px ${FONT}`; const numW = ctx.measureText(num).width;
    const w = GP.pad + nameW + 14 + GP.g * 2 + 10 + numW + GP.pad, h = GP.h;
    const gap = 8;
    const rx = sx + R * 1.5 + gap, lx = sx - R * 1.5 - gap - w;
    const pos = [];
    for (const e of [0, 40, 90]) {
      pos.push([rx + e, sy - h / 2], [lx - e, sy - h / 2], [sx - w / 2, sy - R * 1.4 - gap - h - e], [sx - w / 2, sy + R * 1.2 + gap + e],
        [rx - R + e, sy - R - h - gap - e], [rx - R + e, sy + R + gap + e], [lx + R - e, sy - R - h - gap - e], [lx + R - e, sy + R + gap + e],
        [sx - w + R, sy - R * 1.4 - gap - h - e], [sx - w + R, sy + R * 1.2 + gap + e]);
    }
    let box = null;
    for (const [x0, y0] of pos) {
      const b = { x0, y0, x1: x0 + w, y1: y0 + h };
      if (b.x0 < SAFE.x0 || b.x1 > SAFE.x1 || b.y0 < SAFE.y0 || b.y1 > SAFE.y1) continue;
      if (b.x1 > INSET.x - 12 && b.y1 > INSET.y - 12) continue;
      const hit = (p) => b.x0 < p.x1 + 6 && b.x1 > p.x0 - 6 && b.y0 < p.y1 + 6 && b.y1 > p.y0 - 6;
      if (hit(S.yrdCap) || placed.some(hit) || allEmb.some((e) => e.c !== c && hit(e))) continue;
      if (hitsBorder(cam, b, 10)) continue;
      // 引线（名牌离徽记较远时）：不许穿过别的名牌，已有引线也不许被新名牌压住
      const lx = clamp(sx, b.x0, b.x1), ly = clamp(sy, b.y0, b.y1);
      let lead = null;
      if (Math.hypot(lx - sx, ly - sy) > R * 2.2) {
        const ang = Math.atan2(ly - sy, lx - sx);
        lead = [sx + Math.cos(ang) * R * 1.4, sy + Math.sin(ang) * R * 1.4, lx, ly];
        if (out.length >= 3) continue;   // 只有 GDP 前三的城市允许名牌离开徽记（带引线），其余必须贴着徽记
        if (placed.some((p) => segRect(...lead, { x0: p.x0 - 4, y0: p.y0 - 4, x1: p.x1 + 4, y1: p.y1 + 4 }))) continue;
        if (allEmb.some((e) => e.c !== c && segRect(...lead, { x0: e.x0 - 6, y0: e.y0 - 6, x1: e.x1 + 6, y1: e.y1 + 6 }))) continue;
      }
      if (leads.some((l) => segRect(...l, { x0: b.x0 - 4, y0: b.y0 - 4, x1: b.x1 + 4, y1: b.y1 + 4 }))) continue;
      box = b; box.lead = lead; break;
    }
    if (!box) continue;
    placed.push(box); if (box.lead) leads.push(box.lead);
    out.push({ c, name, num, nameW, numW, R, dx: box.x0 - sx, dy: box.y0 - sy, w, h, lead: box.lead && box.lead.map((v, k) => v - (k % 2 ? sy : sx)) });
  }
  ctx.restore();
  S.gdpPlates = out;
}
const fmtWanYiOrYi = (yi) => (yi >= 1e4 ? fmtWanYi(yi) : `${Math.round(yi).toLocaleString('en-US')}亿`);

function camLerp(a, b, u, bump = 0) {
  const e = ease(u);
  const lz = lerp(Math.log(a.z), Math.log(b.z), e) - bump * Math.sin(Math.PI * e);
  return { cx: lerp(a.cx, b.cx, e), cy: lerp(a.cy, b.cy, e), z: Math.exp(lz) };
}
const drift = (c, k) => ({ ...c, z: c.z * k });
const N_IN_Z = 0.62;
// 以台湾中心为锚点的转场：缩放照常按对数插值，台湾在屏幕上沿给定折线（屏幕坐标途经点）移动。
// 用途：让台湾从南海小图的上方或下方绕过去，任何一帧都不被小图压住（check() 里的 taiwanUnderInset 会逐帧核对）。
function camVia(a, b, u, bump, via) {
  const e = ease(u);
  const z = Math.exp(lerp(Math.log(a.z), Math.log(b.z), e) - bump * Math.sin(Math.PI * e));
  const A = S.twC;
  const pts = [toScreen(a, A[0], A[1]), ...via, toScreen(b, A[0], A[1])];
  const lens = []; let tot = 0;
  for (let k = 1; k < pts.length; k++) { const l = Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); lens.push(l); tot += l; }
  let d = e * tot, k = 0;
  while (k < lens.length - 1 && d > lens[k]) { d -= lens[k]; k++; }
  const v = lens[k] ? d / lens[k] : 1;
  const sx = lerp(pts[k][0], pts[k + 1][0], v), sy = lerp(pts[k][1], pts[k + 1][1], v);
  return camAt(A[0], A[1], sx, sy, z);
}


// 时间轴（秒）
const TL = {
  title: 3.8,
  NP: [5.0, 7.0], P: [7.0, 7.6], PT: [7.6, 9.0], T: [9.0, 10.0], TN: [10.0, 10.9],
  popCap: [10.95, 12.4], gdpX: 12.2,
  NY: [12.4, 13.2], Y: [13.2, 15.2], YN: [15.2, 15.9], gdpCap: [15.85, 16.95],
  NN: [16.9, 17.3], wStart: 17.35, wStep: 0.75, wEnd: 22.0,
};

function cameraAt(t) {
  const { N, NL, P, T, Y, C } = S.cam;
  const V = S.via;
  if (t < TL.NP[0]) return drift(N, 1 + 0.02 * seg(t, 4, 5));
  // 凡是经过东南沿海的转场都走 camVia：台湾先从小图下方（y>1026 一带）或上方绕开，再去目标位置
  if (t < TL.NP[1]) return camVia(drift(N, 1.02), P, seg(t, ...TL.NP), 0, V.NP);
  if (t < TL.P[1]) return drift(P, 1 + 0.02 * seg(t, ...TL.P));
  if (t < TL.PT[1]) return camLerp(drift(P, 1.02), T, seg(t, ...TL.PT));
  if (t < TL.T[1]) return drift(T, 1 + 0.04 * seg(t, ...TL.T));
  // 地形近景 -> 全国：和城市巡游回全国一样切镜。前半段停在近景（继续缓推），后半段从“台湾已在小图左侧”的 Nin 拉远到 NL。
  // 连续甩镜会把台湾锚点拖到画面底边以下，整张地图被压到画外，留下大片黑底。
  if (t < TL.TN[1]) {
    const u = seg(t, ...TL.TN);
    return u < 0.5 ? drift(T, 1.04 + 0.02 * u) : camVia(S.cam.Nin, NL, (u - 0.5) * 2, 0, []);
  }
  if (t < TL.NY[0]) return NL;
  if (t < TL.NY[1]) return camVia(NL, Y, seg(t, ...TL.NY), 0, V.NY);
  if (t < TL.Y[1]) return drift(Y, 1 + 0.02 * seg(t, ...TL.Y));
  if (t < TL.YN[1]) return camVia(drift(Y, 1.02), NL, seg(t, ...TL.YN), 0, V.YN);
  if (t < TL.NN[0]) return NL;
  if (t < TL.NN[1]) return camLerp(NL, N, seg(t, ...TL.NN));
  if (t < 22.0) return N;
  // 22–27 城市巡游：到达 22.6/23.8/25.0/26.2，每城停 0.75 秒，城际 0.45 秒；27.0–27.6 拉回全国
  const plan = [[22.0, 22.6, N, C[0], 0.25, V.NC[0]]];
  for (let k = 1; k < C.length; k++) plan.push([22.6 + 1.2 * k - 0.45, 22.6 + 1.2 * k, C[k - 1], C[k], 0.35, V.NC[k]]);
  plan.push([27.0, 27.6, C[C.length - 1], NL, 0, V.NC[C.length]]);  // 结尾落在 NL：左下留给字幕底板，不压国界
  for (const [a, b, c0, c1, bump, via] of plan) {
    if (t < a) return c0;
    if (t < b) {
      const u = seg(t, a, b);
      if (via === 'cut') {  // 直接切镜：前半段停在上一个镜头，后半段从目标的稍远处推进（回全国时从 Nin 拉远）
        if (c1 === NL) return camVia(S.cam.Nin, NL, u, 0, []);
        return u < 0.5 ? drift(c0, 1 + 0.03 * u) : camLerp(drift(c1, 0.94), c1, (u - 0.5) * 2);
      }
      return via ? camVia(c0, c1, u, bump, via) : camLerp(c0, c1, u, bump);
    }
  }
  return NL;
}

// 当前城市（名牌显示用）
function cityPhase(t) {
  // 到达时刻：22.6, 23.8, 25.0, 26.2；名牌从到达前 0.1s 出现，离开前 0.1s 消失
  const arrive = [22.6, 23.8, 25.0, 26.2];
  for (let k = 0; k < arrive.length; k++) {
    const a = arrive[k] - 0.1, b = arrive[k] + 0.75;
    if (t >= a && t < b) return { k, alpha: fadeInOut(t, a, b, 0.18), u: seg(t, a, a + 0.3) };
  }
  return null;
}

// ---------------------------------------------------------------- 画格子
const CORNERS = Array.from({ length: 6 }, (_, k) => [Math.cos((30 + 60 * k) * Math.PI / 180), Math.sin((30 + 60 * k) * Math.PI / 180)]);
function hexPath(p, x, y, r) {
  p.moveTo(x + CORNERS[0][0] * r, y + CORNERS[0][1] * r);
  for (let k = 1; k < 6; k++) p.lineTo(x + CORNERS[k][0] * r, y + CORNERS[k][1] * r);
  p.closePath();
}

function setWorld(c, g = ctx) { g.setTransform(c.z, 0, 0, -c.z, W / 2 - c.cx * c.z, H / 2 + c.cy * c.z); }
const toScreen = (c, x, y) => [W / 2 + (x - c.cx) * c.z, H / 2 - (y - c.cy) * c.z];
function viewBounds(c, m = 0) { return { x0: c.cx - (W / 2) / c.z - m, x1: c.cx + (W / 2) / c.z + m, y0: c.cy - (H / 2) / c.z - m, y1: c.cy + (H / 2) / c.z + m }; }


// 画格子：照搬主页面 map.js 的 _drawCells / _drawBevel / _drawTerrainTex / _drawWaves 逻辑与阈值。
// 主页面按 2 的幂档位切块，阈值处是硬切；预告片镜头连续推拉，所以每一层在阈值之上 8~10 像素内淡入，避免闪现。
function drawCellsDirect(g, c, colors) {
  const vb = viewBounds(c, M.size * 2);
  const idxs = M.query(vb.x0, vb.y0, vb.x1, vb.y1);
  const P = c.z;
  const r = M.size + 0.7 / P;
  const CHUNK = 256;
  const groups = new Map();
  const land = [], water = [];
  setWorld(c, g);
  for (const i of idxs) {
    if (S.hidden[i]) continue;
    (M.isWater(i) ? water : land).push(i);
    const col = colors[i];
    let gr = groups.get(col);
    if (!gr) groups.set(col, (gr = { p: new Path2D(), n: 0 }));
    hexPath(gr.p, M.X[i], M.Y[i], r);
    if (++gr.n >= CHUNK) { g.fillStyle = col; g.fill(gr.p); gr.p = new Path2D(); gr.n = 0; }
  }
  for (const [col, gr] of groups) if (gr.n) { g.fillStyle = col; g.fill(gr.p); }
  const hexPx = M.hexKm * P;
  const s = M.size;
  const a0 = g.globalAlpha;
  const fade = (thr, span = 8) => clamp((hexPx - thr) / span, 0, 1);
  const strokeHexes = (list, rr, style, lw, a) => {
    if (!list.length || a <= 0) return;
    g.globalAlpha = a0 * a;
    g.strokeStyle = style; g.lineWidth = lw / P;
    let p = new Path2D(), k = 0;
    for (const i of list) { hexPath(p, M.X[i], M.Y[i], rr); if (++k % CHUNK === 0) { g.stroke(p); p = new Path2D(); } }
    g.stroke(p);
  };
  if (hexPx >= 10) strokeHexes(water, s * 0.97, 'rgba(150,190,230,0.10)', 1, fade(10));
  if (hexPx >= 26) strokeHexes(land, s, 'rgba(8,10,14,0.30)', 1, fade(26));
  if (hexPx >= 14) { g.globalAlpha = a0 * fade(14); drawBevel(g, land, P, hexPx); }
  if (hexPx >= 22 && colors === S.colors.terrain) { g.globalAlpha = a0 * fade(22, 10); drawTerrainTex(g, land, P, hexPx); }
  if (hexPx >= 30) { g.globalAlpha = a0 * fade(30); drawWaves(g, water, P); }
  g.globalAlpha = a0;
}

// 内描边：上半三条边提亮、下半三条边压暗（世界坐标 y 向上）
function drawBevel(g, idxs, P, hexPx) {
  const c = CORNERS, rr = M.size * 0.9;
  const hi = new Path2D(), lo = new Path2D();
  for (const i of idxs) {
    const x = M.X[i], y = M.Y[i];
    hi.moveTo(x + c[0][0] * rr, y + c[0][1] * rr);
    for (let k = 1; k <= 3; k++) hi.lineTo(x + c[k][0] * rr, y + c[k][1] * rr);
    lo.moveTo(x + c[3][0] * rr, y + c[3][1] * rr);
    for (let k = 4; k <= 6; k++) lo.lineTo(x + c[k % 6][0] * rr, y + c[k % 6][1] * rr);
  }
  const lw = clamp(hexPx * 0.055, 1, 3.2) / P;
  g.lineWidth = lw; g.lineJoin = 'round'; g.lineCap = 'round';
  g.strokeStyle = 'rgba(255,255,255,0.11)'; g.stroke(hi);
  g.strokeStyle = 'rgba(0,0,0,0.24)'; g.stroke(lo);
}

// 地形纹理：每种地形一套程序绘制的小符号，按格子坐标散列抖动
function drawTerrainTex(g, idxs, P, hexPx) {
  const s = M.size, cells = M.cells;
  const detail = hexPx >= 44;
  const peak = new Path2D(), cap = new Path2D(), lit = new Path2D(), dark = new Path2D(), tree = new Path2D(), treeHi = new Path2D();
  const sand = new Path2D(), grass = new Path2D(), glint = new Path2D(), roof = new Path2D(), roofHi = new Path2D(), furrow = new Path2D(), reed = new Path2D();
  const circ = (p, x, y, rad) => { p.moveTo(x + rad, y); p.arc(x, y, rad, 0, Math.PI * 2); };
  for (const i of idxs) {
    const c = cells[i];
    const h = hash2(c.q, c.r), h2 = hash2(c.r + 17, c.q - 5);
    const x = M.X[i] + (h - 0.5) * s * 0.18, y = M.Y[i] + (h2 - 0.5) * s * 0.14;
    switch (c.terrain) {
      case 'mountains': case 'snow': {
        const big = c.terrain === 'snow' || (isNum(c.elev_m) && c.elev_m > 3500);
        peak.moveTo(x - s * 0.62, y - s * 0.38); peak.lineTo(x - s * 0.12, y + s * 0.5); peak.lineTo(x + s * 0.34, y - s * 0.38); peak.closePath();
        peak.moveTo(x + s * 0.02, y - s * 0.38); peak.lineTo(x + s * 0.38, y + s * 0.16); peak.lineTo(x + s * 0.72, y - s * 0.38); peak.closePath();
        if (big) {
          cap.moveTo(x - s * 0.12, y + s * 0.5); cap.lineTo(x - s * 0.3, y + s * 0.24); cap.lineTo(x - s * 0.1, y + s * 0.3); cap.lineTo(x + s * 0.02, y + s * 0.24); cap.closePath();
        } else if (detail) {
          lit.moveTo(x - s * 0.12, y + s * 0.5); lit.lineTo(x - s * 0.62, y - s * 0.38); lit.lineTo(x - s * 0.2, y - s * 0.38); lit.closePath();
        }
        if (c.terrain === 'snow') { glint.moveTo(x + s * 0.35, y + s * 0.42); glint.lineTo(x + s * 0.55, y + s * 0.62); glint.moveTo(x + s * 0.55, y + s * 0.42); glint.lineTo(x + s * 0.35, y + s * 0.62); }
        break;
      }
      case 'hills':
        dark.moveTo(x - s * 0.62, y - s * 0.2); dark.quadraticCurveTo(x - s * 0.32, y + s * 0.34, x - s * 0.02, y - s * 0.2);
        dark.moveTo(x - s * 0.08, y - s * 0.05); dark.quadraticCurveTo(x + s * 0.28, y + s * 0.45, x + s * 0.62, y - s * 0.05);
        break;
      case 'forest':
        for (const [dx, dy] of [[-0.4, -0.12], [-0.06, 0.26], [0.3, -0.06], [-0.18, -0.42], [0.2, -0.44], [0.42, 0.3]]) {
          circ(tree, x + dx * s, y + dy * s, s * 0.17);
          if (detail) circ(treeHi, x + dx * s - s * 0.05, y + dy * s + s * 0.05, s * 0.06);
        }
        break;
      case 'desert':
        for (const dy of [-0.34, 0, 0.34]) {
          const yy = y + dy * s, o = (h - 0.5) * 0.2 * s;
          sand.moveTo(x - s * 0.5 + o, yy); sand.quadraticCurveTo(x - s * 0.22 + o, yy + s * 0.14, x + o, yy);
          sand.quadraticCurveTo(x + s * 0.22 + o, yy - s * 0.12, x + s * 0.46 + o, yy);
        }
        break;
      case 'grassland':
        for (const [dx, dy] of [[-0.36, -0.18], [0.1, 0.22], [0.38, -0.3]]) {
          const bx = x + dx * s, by = y + dy * s;
          grass.moveTo(bx, by); grass.lineTo(bx - s * 0.1, by + s * 0.22);
          grass.moveTo(bx, by); grass.lineTo(bx, by + s * 0.28);
          grass.moveTo(bx, by); grass.lineTo(bx + s * 0.1, by + s * 0.22);
        }
        break;
      case 'plateau':
        dark.moveTo(x - s * 0.58, y - s * 0.24); dark.lineTo(x - s * 0.3, y + s * 0.18); dark.lineTo(x + s * 0.3, y + s * 0.18); dark.lineTo(x + s * 0.58, y - s * 0.24);
        if (detail) { dark.moveTo(x - s * 0.18, y + s * 0.02); dark.lineTo(x - s * 0.08, y - s * 0.2); dark.moveTo(x + s * 0.14, y + s * 0.02); dark.lineTo(x + s * 0.24, y - s * 0.2); }
        break;
      case 'wetland':
        for (const dy of [-0.22, 0.12]) { glint.moveTo(x - s * 0.42, y + dy * s); glint.lineTo(x + s * 0.42, y + dy * s); }
        for (const dx of [-0.2, 0.05, 0.3]) { reed.moveTo(x + dx * s, y - s * 0.05); reed.lineTo(x + dx * s + s * 0.04, y + s * 0.4); }
        break;
      case 'urban':
        for (const [dx, dy, w, hh] of [[-0.5, -0.38, 0.32, 0.3], [-0.1, -0.3, 0.34, 0.46], [0.3, -0.42, 0.26, 0.28]]) {
          const x0 = x + dx * s, y0 = y + dy * s, ww = w * s, hgt = hh * s;
          roof.rect(x0, y0, ww, hgt);
          roof.moveTo(x0 - s * 0.03, y0 + hgt); roof.lineTo(x0 + ww / 2, y0 + hgt + s * 0.16); roof.lineTo(x0 + ww + s * 0.03, y0 + hgt); roof.closePath();
          roofHi.moveTo(x0 - s * 0.03, y0 + hgt); roofHi.lineTo(x0 + ww / 2, y0 + hgt + s * 0.16);
        }
        break;
      case 'plains':
        if (hexPx >= 60) for (const dy of [-0.3, 0, 0.3]) { furrow.moveTo(x - s * 0.4, y + dy * s - s * 0.08); furrow.lineTo(x + s * 0.4, y + dy * s + s * 0.08); }
        break;
      case 'island':
        circ(glint, x, y, s * 0.3);
        break;
      default:
    }
  }
  g.lineJoin = 'round'; g.lineCap = 'round';
  g.fillStyle = 'rgba(52,42,34,0.5)'; g.fill(peak);
  g.fillStyle = 'rgba(250,250,246,0.78)'; g.fill(cap);
  g.fillStyle = 'rgba(255,246,226,0.16)'; g.fill(lit);
  g.lineWidth = 1.3 / P;
  g.strokeStyle = 'rgba(46,36,26,0.5)'; g.stroke(dark);
  g.fillStyle = 'rgba(22,46,26,0.55)'; g.fill(tree);
  g.fillStyle = 'rgba(160,205,130,0.35)'; g.fill(treeHi);
  g.strokeStyle = 'rgba(255,244,214,0.5)'; g.stroke(sand);
  g.strokeStyle = 'rgba(38,66,28,0.55)'; g.stroke(grass);
  g.strokeStyle = 'rgba(30,60,50,0.55)'; g.stroke(reed);
  g.strokeStyle = 'rgba(255,255,255,0.62)'; g.stroke(glint);
  g.fillStyle = 'rgba(58,50,44,0.55)'; g.fill(roof);
  g.strokeStyle = 'rgba(255,240,220,0.4)'; g.stroke(roofHi);
  g.lineWidth = 1 / P; g.strokeStyle = 'rgba(70,80,40,0.22)'; g.stroke(furrow);
}

// 水面波纹（湖泊与近海）
function drawWaves(g, idxs, P) {
  const s = M.size, p = new Path2D();
  for (const i of idxs) {
    const c = M.cells[i];
    const h = hash2(c.q, c.r);
    const x = M.X[i] + (h - 0.5) * s * 0.3, y = M.Y[i];
    for (const [dx, dy] of [[-0.3, 0.18], [0.2, -0.22]]) {
      const bx = x + dx * s, by = y + dy * s;
      p.moveTo(bx - s * 0.2, by); p.quadraticCurveTo(bx - s * 0.1, by + s * 0.09, bx, by); p.quadraticCurveTo(bx + s * 0.1, by - s * 0.09, bx + s * 0.2, by);
    }
  }
  g.lineWidth = 1.1 / P; g.lineCap = 'round';
  g.strokeStyle = 'rgba(170,205,235,0.22)'; g.stroke(p);
}

// 全国视图下各视角的整幅缓存（镜头不动时直接贴图，交叉淡化不再重画两万个格子）
function natCache(key, camName) {
  const id = `${key}@${camName}`;
  if (S.natCache.has(id)) return S.natCache.get(id);
  const off = document.createElement('canvas');
  off.width = W; off.height = H;
  const g = off.getContext('2d');
  drawCellsDirect(g, S.cam[camName], S.colors[key]);
  S.natCache.set(id, off);
  return off;
}
const sameCam = (a, b) => Math.abs(a.cx - b.cx) < 0.01 && Math.abs(a.cy - b.cy) < 0.01 && Math.abs(a.z / b.z - 1) < 1e-6;

function drawLayer(c, key, alpha) {
  if (alpha <= 0) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  const camName = ['N', 'NL'].find((k) => sameCam(c, S.cam[k]));
  if (camName) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(natCache(key, camName), 0, 0); }
  else drawCellsDirect(ctx, c, S.colors[key]);
  ctx.restore();
}

function drawVectors(c, alpha) {
  ctx.save();
  ctx.globalAlpha = alpha;
  setWorld(c);
  ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  ctx.strokeStyle = 'rgba(100,156,206,0.8)';
  ctx.lineWidth = clamp(c.z * 3.2, 1, 3) / c.z;
  ctx.stroke(S.river.path);
  ctx.strokeStyle = 'rgba(236,228,210,0.4)';
  ctx.lineWidth = clamp(c.z * 1.8, 1, 1.8) / c.z;
  ctx.stroke(S.prov.path);
  ctx.restore();
}

// 国界与南海断续线：最后画在所有地图要素之上（标签另做避让检查），不被遮挡
function drawBorder(c, alpha) {
  ctx.save();
  ctx.globalAlpha = alpha;
  setWorld(c);
  ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  ctx.strokeStyle = 'rgba(0,0,0,0.6)';
  ctx.lineWidth = clamp(c.z * 9, 3.5, 6.5) / c.z;
  ctx.stroke(S.border.path);
  ctx.strokeStyle = '#e9d6a6';
  ctx.lineWidth = clamp(c.z * 4.5, 1.8, 3.2) / c.z;
  ctx.stroke(S.border.path);
  ctx.restore();
}

// ---------------------------------------------------------------- 南海诸岛小图
function buildInsetCache() {
  const nh = M.layers.nanhai_inset;
  const bb = nh.bbox;
  const b = { x0: Math.min(bb[0], bb[2]), y0: Math.min(bb[1], bb[3]), x1: Math.max(bb[0], bb[2]), y1: Math.max(bb[1], bb[3]) };
  const off = document.createElement('canvas');
  off.width = INSET.w * 2; off.height = INSET.h * 2;
  const g = off.getContext('2d');
  g.scale(2, 2);
  g.fillStyle = '#131d28';
  g.fillRect(0, 0, INSET.w, INSET.h);
  const mapH = INSET.h - INSET.head;
  const s = Math.min((INSET.w - 16) / (b.x1 - b.x0), (mapH - 16) / (b.y1 - b.y0));
  const ox = (INSET.w - (b.x1 - b.x0) * s) / 2, oy = INSET.head + (mapH - (b.y1 - b.y0) * s) / 2;
  g.save();
  g.beginPath(); g.rect(4, INSET.head, INSET.w - 8, mapH - 4); g.clip();
  g.setTransform(2 * s, 0, 0, -2 * s, 2 * (ox - b.x0 * s), 2 * (oy + b.y1 * s));
  const land = new Path2D();
  for (let i = 0; i < M.n; i++) {
    const x = M.X[i], y = M.Y[i];
    if (x >= b.x0 - 30 && x <= b.x1 + 30 && y >= b.y0 - 30 && y <= b.y1 + 30 && !M.isWater(i)) hexPath(land, x, y, M.size * 1.08);
  }
  g.fillStyle = '#5b6a55'; g.fill(land);
  g.lineJoin = 'round'; g.lineCap = 'round';
  g.strokeStyle = '#e9d6a6'; g.lineWidth = 1.4 / s; g.stroke(S.border.path);
  g.lineWidth = 2.6 / s; g.stroke(S.nhLines.path);
  g.fillStyle = '#f3e7c4';
  for (const isl of nh.islands || []) {
    const pts = Array.isArray(isl) ? (typeof isl[0] === 'number' ? [isl] : isl) : (isl.xy ? [isl.xy] : isl.coords || []);
    if (pts.length === 1) { g.beginPath(); g.arc(pts[0][0], pts[0][1], 2 / s, 0, Math.PI * 2); g.fill(); }
    else if (pts.length > 1) { g.beginPath(); g.moveTo(pts[0][0], pts[0][1]); pts.slice(1).forEach((q) => g.lineTo(q[0], q[1])); g.closePath(); g.fill(); }
  }
  g.restore();
  g.setTransform(2, 0, 0, 2, 0, 0);
  g.strokeStyle = '#4a5260'; g.lineWidth = 1.5;
  g.strokeRect(0.75, 0.75, INSET.w - 1.5, INSET.h - 1.5);
  S.inset = off;
  S.insetLabel = nh.label || '南海诸岛';
}

function drawInset(alpha) {
  if (alpha <= 0) return;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = alpha;
  ctx.drawImage(S.inset, INSET.x, INSET.y, INSET.w, INSET.h);
  ctx.restore();
  text(S.insetLabel, INSET.x + INSET.w / 2, INSET.y + INSET.head / 2 + 2, { size: 36, weight: 600, alpha, align: 'center', inset: true, overMap: false });
}

// ---------------------------------------------------------------- 文字（统一入口：记录文字框，供自检）
function text(str, x, y, o = {}) {
  const size = o.size || 36, weight = o.weight || 500;
  const alpha = o.alpha ?? 1;
  if (alpha <= 0.001) return null;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.font = `${weight} ${size}px ${FONT}`;
  ctx.letterSpacing = `${o.spacing || 0}px`;
  ctx.textAlign = o.align || 'left';
  ctx.textBaseline = 'middle';
  const w = ctx.measureText(str).width;
  const x0 = o.align === 'center' ? x - w / 2 : o.align === 'right' ? x - w : x;
  ctx.globalAlpha = alpha;
  if (o.halo !== false) {
    ctx.lineJoin = 'round';
    ctx.strokeStyle = 'rgba(4,6,9,0.85)';
    ctx.lineWidth = Math.max(4, size * 0.12);
    ctx.strokeText(str, x, y);
  }
  ctx.fillStyle = o.color || INK;
  ctx.fillText(str, x, y);
  ctx.restore();
  const box = { str, size, x0, x1: x0 + w, y0: y - size * 0.62, y1: y + size * 0.62, inset: !!o.inset, overMap: o.overMap !== false };
  frame.boxes.push(box);
  return box;
}

// ---------------------------------------------------------------- 各段画面
function drawTitle(t) {
  const title = '九州图鉴';
  const a0 = 1 - seg(t, 3.4, 3.8);
  const size = 168, gap = 40;
  ctx.save();
  ctx.font = `700 ${size}px ${FONT}`;
  const cw = ctx.measureText('九').width;
  ctx.restore();
  const total = cw * 4 + gap * 3;
  const x0 = W / 2 - total / 2;
  for (let k = 0; k < 4; k++) {
    const a = seg(t, 0.1 + k * 0.42, 0.6 + k * 0.42);
    const dy = (1 - smooth(a)) * 18;
    text(title[k], x0 + k * (cw + gap) + cw / 2, 470 + dy, { size, weight: 700, align: 'center', alpha: smooth(a) * a0, halo: false, overMap: false });
  }
  const sa = seg(t, 2.1, 2.7) * a0;
  text('把国内公开统计数据铺进一张策略游戏地图', W / 2, 640, { size: 44, weight: 400, align: 'center', color: MUTED, alpha: sa, halo: false, overMap: false, spacing: 4 });
}

// 字幕底板：半透明深色圆角板，保证字幕在任何底图上的对比度；底板本身也记进自检框（不许压国界、不许出安全区）
function panel(x0, y0, x1, y1, alpha, r = 14) {
  if (alpha <= 0.001) return;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = alpha;
  ctx.beginPath(); ctx.roundRect(x0, y0, x1 - x0, y1 - y0, r);
  ctx.fillStyle = 'rgba(8,11,15,0.72)'; ctx.fill();
  ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgba(233,214,166,0.28)'; ctx.stroke();
  ctx.restore();
  frame.boxes.push({ str: '[panel]', size: MIN_FONT, x0, x1, y0, y1, overMap: true });
}

function measure(str, size, weight, spacing = 0) {
  ctx.save(); ctx.font = `${weight} ${size}px ${FONT}`; ctx.letterSpacing = `${spacing}px`;
  const w = ctx.measureText(str).width; ctx.restore(); return w;
}

// 字幕：lines 为 [{str,size,weight,color,gap,alpha}]；默认贴左下角往上排，top=true 时贴左上角往下排。
// extra：底板在文字下方额外留的高度（放图例用），返回 { x, y }＝图例左上角
const PADX = 26, PADY = 18;
function caption(lines, alpha, { top = false, extra = 0, minW = 0 } = {}) {
  if (alpha <= 0.001) return null;
  const vis = lines.filter((L) => L.str);
  const maxW = Math.max(minW, ...vis.map((L) => measure(L.str, L.size, L.weight || 500, L.spacing || 0)));
  let hgt = 0;
  vis.forEach((L, k) => { hgt += L.size * 1.24 + (k ? (L.gap ?? 14) : 0); });
  const ph = hgt + PADY * 2 + extra;
  const x0 = SAFE.x0, x1 = SAFE.x0 + maxW + PADX * 2;
  const y0 = top ? SAFE.y0 : SAFE.y1 - ph, y1 = y0 + ph;
  panel(x0, y0, x1, y1, alpha * 0.96);
  let y = y0 + PADY;
  vis.forEach((L, k) => {
    if (k) y += L.gap ?? 14;
    y += L.size * 0.62;
    text(L.str, x0 + PADX, y, { size: L.size, weight: L.weight || 500, color: L.color || INK, alpha: alpha * (L.alpha ?? 1), spacing: L.spacing || 0, halo: false });
    y += L.size * 0.62;
  });
  return { x: x0 + PADX, y: y + 12, x1 };
}

function drawLegendRow(legend, x, y, alpha, unit) {
  if (!legend || alpha <= 0) return;
  const cls = legend.classes;
  const total = 480, sw = total / cls.length, sh = 18;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = alpha;
  cls.forEach((c, k) => { ctx.fillStyle = c.color; ctx.fillRect(x + k * sw, y, sw - 3, sh); });
  ctx.restore();
  const first = legend.breaks[0], last = legend.breaks[legend.breaks.length - 1];
  text(`< ${first}`, x, y + sh + 30, { size: 36, color: MUTED, alpha });
  text(`≥ ${last} ${unit}`, x + total - 3, y + sh + 30, { size: 36, color: MUTED, alpha, align: 'right' });
  frame.boxes.push({ str: '[legend]', size: 36, x0: x, x1: x + total, y0: y, y1: y + sh, overMap: true });
}


const TEX_NAME = [['peak', '山峰'], ['forest', '树冠'], ['desert', '沙纹'], ['water', '湖面波纹']];

// 主渲染：t 秒的画面
function render(t) {
  frame = { t, boxes: [], insetAlpha: 0, cam: null };
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.fillStyle = t < 4 ? '#000' : BG;
  ctx.fillRect(0, 0, W, H);
  if (t < TL.title) { drawTitle(t); return frame; }

  const cam = cameraAt(t);
  frame.cam = cam;
  const mapA = smooth(seg(t, 3.8, 4.4));

  // ---- 底图：按时间选视角并交叉淡化
  const layers = [];
  const xf = (a, d = 0.35) => smooth(seg(t, a, a + d));
  if (t < 10.6) layers.push(['terrain', 1]);
  else if (t < TL.NN[0]) {
    const p = xf(10.6), g = xf(TL.gdpX, 0.3);
    if (p < 1) layers.push(['terrain', 1]);
    if (g < 1) layers.push(['pop', p]);
    if (g > 0) layers.push(['gdp', g]);
  } else if (t < 22.0) {
    const d = xf(TL.NN[0], 0.4);
    if (d < 1) layers.push(['gdp', 1]);
    layers.push(['dim', d]);
  } else if (t < 27.0) {
    const d = xf(22.0, 0.5);
    if (d < 1) layers.push(['dim', 1]);
    layers.push(['terrain', d]);
  } else layers.push(['terrain', 1]);
  ctx.save();
  ctx.globalAlpha = mapA;
  for (const [k, a] of layers) drawLayer(cam, k, a * mapA);
  ctx.restore();

  // 特色城区：当前城市的地级边界（画在国界之下）
  const cp = t >= 22 && t < 27 ? cityPhase(t) : null;
  if (cp) {
    const segs = S.cities[cp.k].outline;
    const p = new Path2D();
    for (const s of segs) { p.moveTo(s[0], s[1]); p.lineTo(s[2], s[3]); }
    ctx.save(); setWorld(cam);
    ctx.globalAlpha = cp.alpha;
    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(0,0,0,0.55)'; ctx.lineWidth = 7 / cam.z; ctx.stroke(p);
    ctx.strokeStyle = '#fff6df'; ctx.lineWidth = 3.2 / cam.z; ctx.stroke(p);
    ctx.restore();
  }

  drawVectors(cam, mapA * (t >= TL.NN[0] && t < 22 ? 0.55 : 1));

  // 奇观徽章（画在国界之下）：其余同类奇观先以小徽章铺开，6 处逐个点亮
  const wFade = 1 - seg(t, 22.0, 22.4);
  if (t >= TL.NN[0] && t < 22.4) {
    const bgA = smooth(seg(t, 17.0, 17.5)) * wFade;
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (bgA > 0) {
      ctx.globalAlpha = bgA * 0.75;
      for (const w of S.wonderBg) { const [sx, sy] = toScreen(cam, w.xy[0], w.xy[1]); drawBadge(ctx, w.type, sx, sy, 6.5, false, false); }
    }
    S.wonders.forEach((o, k) => {
      const t0 = TL.wStart + k * TL.wStep;
      const [sx, sy] = toScreen(cam, o.w.xy[0], o.w.xy[1]);
      if (t < t0) {  // 未点亮：暗色小徽章
        if (bgA <= 0) return;
        ctx.globalAlpha = bgA * 0.5;
        drawBadge(ctx, o.w.type, sx, sy, 10, false, false);
        return;
      }
      const u = seg(t, t0, t0 + 0.4);
      ctx.globalAlpha = wFade;
      const pulse = seg(t, t0, t0 + 0.8);
      if (pulse < 1) {
        ctx.strokeStyle = `rgba(255,224,140,${(1 - pulse) * 0.9})`; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(sx, sy, 18 + pulse * 56, 0, Math.PI * 2); ctx.stroke();
      }
      const ld = o.label?.lead;
      const la = smooth(seg(t, t0 + 0.1, t0 + 0.35)) * wFade;
      if (ld && la > 0) {
        ctx.globalAlpha = la;
        ctx.strokeStyle = 'rgba(255,230,168,0.9)'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(sx + ld[0], sy + ld[1]); ctx.lineTo(sx + ld[2], sy + ld[3]); ctx.stroke();
      }
      ctx.globalAlpha = wFade;
      drawBadge(ctx, o.w.type, sx, sy, 10 + 7 * backOut(u), t < t0 + 0.7, true);
    });
    ctx.restore();
  }

  // 长三角 GDP：城市徽记（画在国界之下）
  const gdpOut = 1 - seg(t, TL.Y[1] - 0.15, TL.Y[1] + 0.1);
  const gdpPh = (k) => {
    const t0 = TL.Y[0] + 0.1 + k * 0.17;
    return { t0, a: smooth(seg(t, t0, t0 + 0.2)) * gdpOut, u: seg(t, t0, t0 + 0.35), cnt: ease(seg(t, t0 + 0.05, t0 + 0.5)) };
  };
  if (t >= TL.NY[1] - 0.1 && t < TL.YN[0] + 0.1) {
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
    S.gdpPlates.forEach((p, k) => {
      const { a } = gdpPh(k);
      if (a <= 0) return;
      const [sx, sy] = toScreen(cam, p.c.xy[0], p.c.xy[1]);
      ctx.globalAlpha = a;
      if (p.lead) {  // 引线画在国界之下
        ctx.strokeStyle = 'rgba(0,0,0,0.55)'; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.moveTo(sx + p.lead[0], sy + p.lead[1]); ctx.lineTo(sx + p.lead[2], sy + p.lead[3]); ctx.stroke();
        ctx.strokeStyle = '#ffd88a'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(sx + p.lead[0], sy + p.lead[1]); ctx.lineTo(sx + p.lead[2], sy + p.lead[3]); ctx.stroke();
      }
      drawEmblem(ctx, sx, sy, p.R, p.c.tier, true);
    });
    ctx.restore();
  }
  // 特色城区：城市徽记
  if (cp) {
    const { c } = S.cities[cp.k];
    const [sx, sy] = toScreen(cam, c.xy[0], c.xy[1]);
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = cp.alpha;
    drawEmblem(ctx, sx, sy, 17, c.tier, true);
    ctx.restore();
  }

  drawBorder(cam, mapA);

  // ---- 文字层（字幕都带半透明底板）
  if (t < 10.0) {
    const a1 = fadeInOut(t, 4.3, 5.2, 0.3);
    caption([{ str: '地形视角', size: 40, weight: 600 }, { str: `${S.text.cells} 个 25 公里六边形格子`, size: 36, color: MUTED }], a1 * mapA);
    // 青藏高原
    const a2 = fadeInOut(t, 6.5, 7.8, 0.3);
    if (a2 > 0) {
      const l2 = `西藏、青海 ${S.plateauCells.toLocaleString('en-US')} 格平均海拔 ${Math.round(S.plateauElev).toLocaleString('en-US')} 米`;
      const w = Math.max(measure('青藏高原', 72, 700, 12), measure(l2, 36, 500));
      panel(560 - PADX, 470 - 36 * 1.24 - PADY, 560 + w + PADX, 552 + 36 * 0.62 + PADY, a2);
      text('青藏高原', 560, 470, { size: 72, weight: 700, alpha: a2, spacing: 12, halo: false });
      text(l2, 560, 552, { size: 36, color: INK, alpha: a2, halo: false });
    }
    // 地形近景
    const a3 = fadeInOut(t, 8.75, 10.15, 0.3);
    const tex = TEX_NAME.filter(([k]) => S.spot[k] >= 4).map(([, n]) => n).join('、');
    caption([
      { str: `放大到单格 · ${S.spot.prov}`, size: 48, weight: 700 },
      { str: `高倍下每格画出地形纹理：${tex}`, size: 36 },
      { str: `全国 山地 ${S.terr.mountains.toLocaleString('en-US')} 格 · 森林 ${S.terr.forest.toLocaleString('en-US')} 格 · 荒漠 ${S.terr.desert.toLocaleString('en-US')} 格`, size: 36, color: MUTED, gap: 8 },
    ], a3);
  } else if (t < TL.NN[0]) {
    // 人口：全国大数字
    const al = fadeInOut(t, TL.popCap[0], TL.popCap[1], 0.25);
    if (al > 0) {
      const L = caption([
        { str: '人口密度视角', size: 40, weight: 600, color: MUTED },
        { str: S.text.pop, size: 92, weight: 800, gap: 4 },
        { str: `${S.dataYear} 年末常住人口`, size: 36 },
        { str: `${S.provCount} 个省级行政区公报合计`, size: 36, color: MUTED, gap: 6 },
      ], al, { extra: 84, minW: 480 });
      drawLegendRow(S.legend.pop, L.x, L.y, al, '人/平方公里');
    }
    // GDP：推近长三角，名牌带金币和 GDP 逐个弹出
    const ya = fadeInOut(t, TL.Y[0] - 0.05, TL.Y[1] + 0.05, 0.25);
    if (ya > 0) {
      caption([
        { str: 'GDP 视角 · 长三角', size: 56, weight: 700, spacing: 4 },
        { str: `城市名牌：${S.gdpPlates[0]?.c.year || S.dataYear} 年地区生产总值`, size: 36, color: MUTED },
      ], ya, { top: true });
    }
    S.gdpPlates.forEach((p, k) => {
      const ph = gdpPh(k);
      if (ph.a <= 0 || t < TL.NY[1] - 0.1 || t >= TL.YN[0] + 0.1) return;
      const [sx, sy] = toScreen(cam, p.c.xy[0], p.c.xy[1]);
      gdpPlate(p, sx, sy, ph);
    });
    // GDP 合计：拉远后出大字
    const ga = fadeInOut(t, TL.gdpCap[0], TL.gdpCap[1], 0.25);
    if (ga > 0) {
      const L = caption([
        { str: 'GDP 密度视角', size: 40, weight: 600, color: MUTED },
        { str: S.text.gdp, size: 92, weight: 800, gap: 4 },
        { str: `${S.dataYear} 年地区生产总值 · 人均 ${S.text.pc}`, size: 36 },
        { str: `${S.provCount} 个省级行政区公报合计`, size: 36, color: MUTED, gap: 6 },
      ], ga, { extra: 84, minW: 480 });
      drawLegendRow(S.legend.gdp, L.x, L.y, ga, '万元/平方公里');
    }
  } else if (t < 22.4) {
    const fade = 1 - seg(t, 21.85, 22.0);  // 镜头 22.0 起推向宜昌，奇观文字和底板在镜头动之前收掉
    const hdrA = smooth(seg(t, 17.0, 17.4)) * fade;
    const ki = Math.floor((t - TL.wStart) / TL.wStep);
    const cur = ki >= 0 ? S.wonders[clamp(ki, 0, S.wonders.length - 1)].w.type : null;
    const row = (type, label) => ({ str: `${label} ${S.wonderCount[type]} 处`, size: 36, weight: cur === type ? 700 : 400, alpha: cur === type ? 1 : 0.55, color: cur === type ? '#ffe6a8' : INK, gap: 8 });
    caption([
      { str: '奇观', size: 64, weight: 700, spacing: 8 },
      row('world_heritage', '世界遗产'), row('national_park', '国家公园'), row('mega_project', '超级工程'),
    ], hdrA);
    S.wonders.forEach((o, k) => {
      const t0 = TL.wStart + k * TL.wStep;
      const a = smooth(seg(t, t0 + 0.1, t0 + 0.35)) * fade;
      if (a <= 0 || !o.label) return;
      const [sx, sy] = toScreen(cam, o.w.xy[0], o.w.xy[1]);
      const x = sx + o.label.dx, y = sy + o.label.y;
      const w = measure(o.short, 40, 700);
      panel(x - 14, y - 29, x + w + 14, y + 29, a, 10);
      text(o.short, x, y, { size: 40, weight: 700, alpha: a, color: '#ffe6a8', halo: false });
    });
  } else if (t < 27.0) {
    const hdr = fadeInOut(t, 22.3, 27.0, 0.3);
    caption([
      { str: '特色城区', size: 56, weight: 700, spacing: 6 },
      { str: '依据部委公开名单与统计', size: 36, color: MUTED },
    ], hdr, { top: true });
    if (cp) {
      const o = S.cities[cp.k];
      const [sx, sy] = toScreen(cam, o.c.xy[0], o.c.xy[1]);
      plate(o, sx, sy, cp.alpha, cp.u);
    }
  } else {
    const a1 = smooth(seg(t, 27.4, 27.9));
    const a2 = smooth(seg(t, 28.5, 29.1));
    caption([
      { str: '九州图鉴', size: 96, weight: 800, spacing: 14, alpha: a2 / Math.max(a1, 1e-3), gap: 18 },
      { str: `${S.text.cells} 个格子 · ${S.sources} 条公开来源`, size: 40, weight: 600 },
      { str: `常住人口 ${S.text.pop} · GDP ${S.text.gdp}`, size: 36 },
      { str: `${S.provCount} 个省级行政区公报合计`, size: 36, color: MUTED, gap: 6 },
      { str: '用 Claude Code 做的', size: 36, weight: 600, color: MUTED },
    ], a1);
  }

  frame.insetAlpha = mapA;
  drawInset(mapA);
  return frame;
}

// 长三角 GDP 名牌：城市名 + 金币 + GDP（数字从 0 滚到 cities.json 的 gdp_yi）
function gdpPlate(p, sx, sy, ph) {
  const lift = (1 - backOut(ph.u)) * 14;
  const x0 = sx + p.dx, y0 = sy + p.dy + lift, x1 = x0 + p.w, y1 = y0 + p.h;
  const ym = (y0 + y1) / 2;
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = ph.a;
  ctx.beginPath(); ctx.roundRect(x0, y0, p.w, p.h, 10);
  ctx.fillStyle = 'rgba(13,16,21,0.9)'; ctx.fill();
  ctx.lineWidth = 2; ctx.strokeStyle = ph.u < 1 ? '#ffd88a' : 'rgba(236,226,200,0.55)'; ctx.stroke();
  const gx = x0 + GP.pad + p.nameW + 14 + GP.g;
  drawCoin(ctx, gx, ym, GP.g);
  ctx.restore();
  frame.boxes.push({ str: '[plate]', size: MIN_FONT, x0, x1, y0, y1, overMap: true });
  const v = p.c.stats.gdp_yi * ph.cnt;
  const num = p.c.stats.gdp_yi >= 1e4 ? fmtWanYi(v) : `${Math.round(v).toLocaleString('en-US')}亿`;
  text(p.name, x0 + GP.pad, ym + 1, { size: GP.fs, weight: 700, alpha: ph.a, halo: false });
  text(num, gx + GP.g + 10, ym + 1, { size: GP.nfs, weight: 700, alpha: ph.a, halo: false, color: GOLD });
}

// 城市名牌：城市名 + 特色城区徽标 + 称号 + 依据（称号与依据都来自 cities.json 的 specialty）
const BADGE_S = 20;
function plateSize(o) {
  const w1 = measure(shortName(o.c.name), 60, 700);
  const w2 = BADGE_S * 2 + 14 + measure(o.title, 40, 600);
  const w3 = measure(o.note, 36, 400);
  return { pw: Math.max(w1, w2, w3) + 56, ph: 210 };
}
// 名牌摆位（相对城市点），选第一个不压国界、不出安全区、不碰小图和左上标题的
function platePlace(o, cam) {
  const { pw, ph } = plateSize(o);
  const [sx, sy] = toScreen(cam, o.c.xy[0], o.c.xy[1]);
  const cands = [];
  for (const d of [34, 90, 150]) cands.push([-1, -1, d], [1, -1, d], [-1, 1, d], [1, 1, d]);
  for (const [hx, vy, d] of cands) {
    const ax = sx + hx * d, ay = sy + vy * d;     // 名牌靠近城市的那个角
    const r = { x0: hx < 0 ? ax - pw : ax, x1: hx < 0 ? ax : ax + pw, y0: vy < 0 ? ay - ph : ay, y1: vy < 0 ? ay : ay + ph };
    if (r.x0 < SAFE.x0 || r.x1 > SAFE.x1 || r.y0 < SAFE.y0 + 184 || r.y1 > SAFE.y1) continue;
    if (r.x1 > INSET.x - 10 && r.y1 > INSET.y - 10) continue;
    if (hitsBorder(cam, r, 6)) continue;
    return { dx: r.x0 - sx, dy: r.y0 - sy, pw, ph, cx: hx < 0 ? r.x1 - sx : r.x0 - sx, cy: vy < 0 ? r.y1 - sy : r.y0 - sy };
  }
  console.warn('名牌找不到不压国界的位置', o.c.name);
  return { dx: -30 - pw, dy: -30 - ph, pw, ph, cx: -30, cy: -30 };
}
function hitsBorder(cam, r, pad = 2) {
  const b = { x0: r.x0 - pad, x1: r.x1 + pad, y0: r.y0 - pad, y1: r.y1 + pad };
  for (const poly of S.border.polys) {
    for (let k = 1; k < poly.length; k++) {
      const [ax, ay] = toScreen(cam, poly[k - 1][0], poly[k - 1][1]);
      const [bx, by] = toScreen(cam, poly[k][0], poly[k][1]);
      if (Math.max(ax, bx) < b.x0 || Math.min(ax, bx) > b.x1 || Math.max(ay, by) < b.y0 || Math.min(ay, by) > b.y1) continue;
      if (segRect(ax, ay, bx, by, b)) return true;
    }
  }
  return false;
}


function plate(o, sx, sy, alpha, u) {
  const P = o.place;
  const x0 = sx + P.dx, y0 = sy + P.dy, x1 = x0 + P.pw, y1 = y0 + P.ph;
  const ax = sx + P.cx, ay = sy + P.cy;           // 引线落点（名牌靠近城市的角）
  const name = shortName(o.c.name);
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = alpha;
  // 引线
  ctx.strokeStyle = 'rgba(244,239,228,0.9)'; ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.moveTo(sx + Math.sign(P.cx) * 20, sy + Math.sign(P.cy) * 20); ctx.lineTo(ax, ay); ctx.stroke();
  // 底板（切角矩形）
  const c = 18;
  ctx.beginPath();
  ctx.moveTo(x0 + c, y0); ctx.lineTo(x1 - c, y0); ctx.lineTo(x1, y0 + c); ctx.lineTo(x1, y1 - c); ctx.lineTo(x1 - c, y1);
  ctx.lineTo(x0 + c, y1); ctx.lineTo(x0, y1 - c); ctx.lineTo(x0, y0 + c); ctx.closePath();
  ctx.fillStyle = 'rgba(10,13,17,0.92)'; ctx.fill();
  const meta = DISTRICT_META[o.dtype];
  ctx.strokeStyle = meta?.color || 'rgba(233,214,166,0.85)'; ctx.lineWidth = 2.5; ctx.stroke();
  // 特色城区徽标（与主页面同一套：六边形底色＝类别，几何符号＝行业）
  const bs = BADGE_S * (0.7 + 0.3 * backOut(u));
  drawDistrict(ctx, o.dtype, x0 + 28 + BADGE_S, y0 + 124, bs);
  ctx.restore();
  // 名牌底板也算遮挡区域
  frame.boxes.push({ str: '[plate]', size: 60, x0, x1, y0, y1, overMap: true });
  text(name, x0 + 28, y0 + 56, { size: 60, weight: 700, alpha, halo: false });
  text(o.title, x0 + 28 + BADGE_S * 2 + 14, y0 + 124, { size: 40, weight: 600, alpha, halo: false, color: '#ffe6a8' });
  text(o.note, x0 + 28, y0 + 176, { size: 36, weight: 400, alpha, halo: false, color: MUTED });
}

// ---------------------------------------------------------------- 自检：文字与国界、断续线、小图的重叠
function segRect(ax, ay, bx, by, r) {
  // Liang–Barsky 线段裁剪
  let t0 = 0, t1 = 1; const dx = bx - ax, dy = by - ay;
  const p = [-dx, dx, -dy, dy], q = [ax - r.x0, r.x1 - ax, ay - r.y0, r.y1 - ay];
  for (let i = 0; i < 4; i++) {
    if (p[i] === 0) { if (q[i] < 0) return false; }
    else { const u = q[i] / p[i]; if (p[i] < 0) { if (u > t1) return false; if (u > t0) t0 = u; } else { if (u < t0) return false; if (u < t1) t1 = u; } }
  }
  return true;
}
function check() {
  const f = frame, out = { t: f.t, overlaps: [], outside: [], small: [], insetHit: [], taiwanUnderInset: 0 };
  const ir = { x0: INSET.x, y0: INSET.y, x1: INSET.x + INSET.w, y1: INSET.y + INSET.h };
  // 台湾的国界点只要有一个落进南海小图矩形就报错（台湾任何时刻都不能被遮挡）
  if (f.cam && f.insetAlpha > 0) {
    for (const [x, y] of S.twPts) {
      const [sx, sy] = toScreen(f.cam, x, y);
      if (sx > ir.x0 && sx < ir.x1 && sy > ir.y0 && sy < ir.y1) out.taiwanUnderInset++;
    }
  }
  for (const b of f.boxes) {
    if (b.size < MIN_FONT && b.str !== '[legend]') out.small.push(b.str);
    if (b.x0 < SAFE.x0 - 0.5 || b.x1 > SAFE.x1 + 0.5 || b.y0 < SAFE.y0 - 0.5 || b.y1 > SAFE.y1 + 0.5) out.outside.push(b.str);
    if (!b.inset && f.insetAlpha > 0 && b.x1 > ir.x0 && b.x0 < ir.x1 && b.y1 > ir.y0 && b.y0 < ir.y1) out.insetHit.push(b.str);
    if (!f.cam || !b.overMap) continue;
    const pad = { x0: b.x0 - 2, x1: b.x1 + 2, y0: b.y0 - 2, y1: b.y1 + 2 };
    let hit = false;
    for (const poly of S.border.polys) {
      for (let k = 1; k < poly.length && !hit; k++) {
        const [ax, ay] = toScreen(f.cam, poly[k - 1][0], poly[k - 1][1]);
        const [bx, by] = toScreen(f.cam, poly[k][0], poly[k][1]);
        if (segRect(ax, ay, bx, by, pad)) hit = true;
      }
      if (hit) break;
    }
    if (hit) out.overlaps.push(b.str);
  }
  return out;
}

// ---------------------------------------------------------------- 播放控制
const host = document.getElementById('stage-host');
const stage = document.getElementById('stage');
function fit() {
  const s = Math.min(host.clientWidth / W, host.clientHeight / H);
  stage.style.transform = `translate(-50%, -50%) scale(${s})`;
}
new ResizeObserver(fit).observe(host);
window.addEventListener('resize', fit);
fit();

let T = clamp(parseFloat(params.get('t')) || 0, 0, DUR);
let playing = !EXPORT;
let last = null;
const $play = document.getElementById('play'), $scrub = document.getElementById('scrub'), $time = document.getElementById('time');
function show() { render(T); $scrub.value = T; $time.textContent = `${T.toFixed(2)} / ${DUR.toFixed(2)}`; $play.textContent = playing ? '暂停' : '播放'; }
function tick(now) {
  if (playing) {
    if (last !== null) T += (now - last) / 1000;
    if (T >= DUR) { T = DUR; playing = false; }
    show();
  }
  last = now;
  requestAnimationFrame(tick);
}
$play.onclick = () => { if (T >= DUR) T = 0; playing = !playing; last = null; show(); };
document.getElementById('restart').onclick = () => { T = 0; playing = true; last = null; show(); };
$scrub.oninput = () => { T = parseFloat($scrub.value); playing = false; show(); };
window.addEventListener('keydown', (e) => { if (e.key === ' ') { e.preventDefault(); $play.onclick(); } });

init().then(() => {
  document.getElementById('loading').remove();
  show();
  requestAnimationFrame(tick);
  window.__trailer = {
    ready: true, duration: DUR,
    seek(t) { T = clamp(t, 0, DUR); playing = false; render(T); return check(); },
    play() { playing = true; last = null; },
    // 自检用：某时刻镜头下台湾国界点的屏幕范围
    taiwanAt(t) { const c = cameraAt(t); let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity; for (const [x, y] of S.twPts) { const [sx, sy] = toScreen(c, x, y); x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy); } return { cam: c, x0, y0, x1, y1 }; },
    // 自检用：某时刻镜头下全图范围（M.fitBounds）的屏幕矩形，check.py 用它区分“全国全景留白”与“甩镜把地图甩出画面”
    mapAt(t) { const c = cameraAt(t), b = M.fitBounds; const [x0, y0] = toScreen(c, b.minX, b.minY), [x1, y1] = toScreen(c, b.maxX, b.maxY); return { x0: Math.min(x0, x1), y0: Math.min(y0, y1), x1: Math.max(x0, x1), y1: Math.max(y0, y1) }; },
    numbers: () => ({ ...S.text, popWan: S.popWan, gdpYi: S.gdpYi, pcYuan: S.pcYuan, sources: S.sources, n: S.n, plateauElev: S.plateauElev, plateauCells: S.plateauCells, wonderCount: S.wonderCount,
      terr: S.terr, spot: S.spot, hexPx: Object.fromEntries(Object.entries(S.cam).filter(([, c]) => c && c.z).map(([k, c]) => [k, +(M.hexKm * c.z).toFixed(1)])),
      gdpPlates: S.gdpPlates.map((p) => [p.c.name, p.c.stats.gdp_yi, p.num]),
      wonders: S.wonders.map((o) => o.w.name), cities: S.cities.map((o) => [o.c.name, o.dtype, o.title, o.note]) }),
  };
}).catch((err) => {
  document.getElementById('loading').textContent = `数据载入失败：${err.message}`;
  console.error(err);
  window.__trailer = { ready: false, error: String(err) };
});
