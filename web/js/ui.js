// 面板与浮层：城市详情、奇观列表、顾问、图例、格子浮层、搜索、来源弹窗、ⓘ 提示。
import {
  TIER_LABEL, TERRAIN_LABEL, LAND_LABEL, FEATURE_META, WONDER_TYPE_LABEL, DISTRICT_LABEL, METRIC_LABEL,
} from './config.js';
import { el, isNum, fmtNum, fmtPop, fmtGdp, fmtValue, fmtShare, safeUrl, derivedFields, readerNote, cleanSource, stripMarks } from './util.js';
import { drawGlyph } from './map.js';
import { NODATA } from './lenses.js';
import { iconCanvas, drawBadge, drawDistrict } from './glyphs.js';

// ------------------------------------------------------------------ ⓘ 提示（悬停一句话，点击固定）
let tipEl = null, tipPinned = null;
export function initTips() {
  tipEl = el('div', { class: 'tip', role: 'tooltip', hidden: true });
  document.body.append(tipEl);
  const show = (t) => {
    tipEl.textContent = t.dataset.tip;
    tipEl.hidden = false;
    const r = t.getBoundingClientRect();
    const tw = Math.min(280, window.innerWidth - 16);
    tipEl.style.maxWidth = `${tw}px`;
    const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    let x = r.left + r.width / 2 - w / 2;
    x = Math.max(8, Math.min(window.innerWidth - w - 8, x));
    let y = r.bottom + 8;
    if (y + h > window.innerHeight - 8) y = r.top - h - 8;
    tipEl.style.left = `${x}px`; tipEl.style.top = `${Math.max(8, y)}px`;
  };
  document.addEventListener('pointerover', (e) => {
    const t = e.target.closest?.('[data-tip]');
    if (t && e.pointerType === 'mouse' && !tipPinned) show(t);
  });
  document.addEventListener('pointerout', (e) => {
    const t = e.target.closest?.('[data-tip]');
    if (t && !tipPinned) tipEl.hidden = true;
  });
  document.addEventListener('click', (e) => {
    const t = e.target.closest?.('[data-tip]');
    if (t) {
      e.stopPropagation(); e.preventDefault();
      if (tipPinned === t) { tipPinned = null; tipEl.hidden = true; } else { tipPinned = t; show(t); }
      return;
    }
    if (tipPinned) { tipPinned = null; tipEl.hidden = true; }
  }, true);
  document.addEventListener('focusin', (e) => { const t = e.target.closest?.('[data-tip]'); if (t) show(t); });
  document.addEventListener('focusout', (e) => { const t = e.target.closest?.('[data-tip]'); if (t && !tipPinned) tipEl.hidden = true; });
}
export const infoIcon = (text, label = '说明') => el('span', { class: 'info', 'data-tip': text, tabindex: 0, role: 'button', 'aria-label': `${label}：${text}` }, 'ⓘ');

// ------------------------------------------------------------------ 图例（可折叠：窄屏默认折叠，只留标题行）
const legendState = { collapsed: null };
export function renderLegend(host, build) {
  const { lens, legend } = build;
  if (legendState.collapsed === null) legendState.collapsed = (host.parentElement?.clientWidth || 1000) < 900;
  host.replaceChildren();
  host.classList.toggle('collapsed', legendState.collapsed);
  const toggle = el('button', {
    type: 'button', class: 'legend-toggle', 'aria-expanded': legendState.collapsed ? 'false' : 'true',
    'aria-label': legendState.collapsed ? '展开图例' : '收起图例', title: legendState.collapsed ? '展开图例' : '收起图例',
    onclick: () => { legendState.collapsed = !legendState.collapsed; renderLegend(host, build); },
  }, legendState.collapsed ? '▸' : '▾');
  host.append(el('div', { class: 'legend-head' }, [
    toggle,
    el('strong', { text: lens.name }), lens.unit ? el('span', { class: 'muted', text: ` · ${lens.unit}` }) : null,
    infoIcon(lens.description || '', lens.name),
  ]));
  if (!legend) return;
  const bodyEl = el('div', { class: 'legend-body' });
  host.append(bodyEl);
  if (legend.type === 'classes') {
    const K = legend.classes.length;
    const u = lens.unit && lens.unit !== '%' ? ` ${lens.unit}` : ''; // 百分比档位文字已带 %，不再重复
    const bar = el('div', { class: 'steps' }, legend.classes.map((c) => el('i', { style: { background: c.color }, title: `${c.label}${u}：${c.count} 格` })));
    const ticks = el('div', { class: 'ticks' }, legend.breaks.map((t, k) => el('span', { style: { left: `${((k + 1) / K) * 100}%` }, text: t })));
    bodyEl.append(bar, ticks);
    // 逐档写明含义：取值范围 + 格子数
    bodyEl.append(el('ul', { class: 'class-list' }, legend.classes.map((c) => el('li', {}, [
      el('i', { style: { background: c.color } }), el('span', { text: c.label, title: `${c.label}${u}` }), el('span', { class: 'muted', text: `${fmtNum(c.count)} 格` }),
    ]))));
    const foot = [el('span', { text: legend.log ? '对数分档（每档跨度按倍数）' : '等距分档' })];
    if (legend.hasNoData) foot.push(el('span', { class: 'sw-inline' }, [el('i', { style: { background: NODATA } }), '缺数据']));
    bodyEl.append(el('div', { class: 'legend-foot' }, foot));
    const notes = [];
    if (legend.hasEst) notes.push(lens.field.includes('.') ? '部分单元的值是推算的，悬停时标“推算”' : '部分格子含估算值（缺数据城市用省残差估算），悬停时标“含估算”');
    if (legend.hasFallback) notes.push('地级缺数据处用省级值，悬停时标“省级”');
    if (notes.length) bodyEl.append(el('div', { class: 'legend-note', text: notes.join('；') }));
  } else {
    const list = el('ul', { class: `cats${legend.wide ? ' wide' : ''}` });
    for (const it of legend.items) {
      let sw;
      if (it.draw) sw = iconCanvas(16, it.draw);
      else if (it.glyph) sw = iconCanvas(16, (c, x, y) => drawGlyph(c, it.glyph, x, y, 5.5));
      else sw = el('i', { style: { background: it.color } });
      list.append(el('li', {}, [sw, el('span', { text: it.label }), it.tip ? infoIcon(it.tip, it.label) : null]));
    }
    bodyEl.append(list);
  }
  if (legend.note) bodyEl.append(el('div', { class: 'legend-note', text: legend.note }));
}

// ------------------------------------------------------------------ 格子浮层
export function cellTooltipContent(m, idx, build, hit) {
  const c = m.cells[idx];
  const prov = m.provOf(idx), city = m.prefCity(idx);
  const rows = [];
  if (hit?.city) {
    rows.push(el('div', { class: 'tt-title' }, [hit.city.name, el('span', { class: 'muted', text: ' · 点击查看详情' })]));
    // 城市徽记可能盖在邻市或近海的格子上（如澳门徽记压在珠海格）：下面的数字是鼠标下这一格的，要说清
    if (!city || city.adcode !== hit.city.adcode) rows.push(el('div', { class: 'muted small', text: `徽记下方这一格属于${city ? city.name : '近海水域'}，下面的数字是这一格的，不是${hit.city.name}的；${hit.city.name}的统计数字请点开详情。` }));
  }
  else if (hit?.wonder) rows.push(el('div', { class: 'tt-title tt-icon' }, [iconCanvas(16, (c, x, y) => drawBadge(c, hit.wonder.type, x, y, 5.6, false, false)), hit.wonder.name, el('span', { class: 'muted', text: ` · ${WONDER_TYPE_LABEL[hit.wonder.type] || hit.wonder.type}` })]));
  else if (hit?.district) {
    const dd = hit.district, sp = dd.sp;
    rows.push(el('div', { class: 'tt-title tt-icon' }, [iconCanvas(16, (c, x, y) => drawDistrict(c, dd.type, x, y, 6.5)), sp.label || dd.type, el('span', { class: 'muted', text: ` · ${DISTRICT_LABEL[dd.type] || dd.type} · ${dd.city.name}` })]));
    rows.push(el('div', { class: 'tt-evidence', text: `依据：${sp.evidence || '缺'}` }));
    rows.push(el('div', { class: 'muted small', text: '特色城区画在城市周边的格子上，只表示该市有这项特色，不是具体园区位置。点击看城市详情。' }));
    return rows;
  }
  if (hit?.wonder) {
    const wp = String(hit.wonder.extra?.provinces || '').split(/[;；、]/).filter(Boolean);
    if (wp.length && prov && !wp.includes(prov.name)) rows.push(el('div', { class: 'muted small', text: `图标是近似点位，落在了${prov.name}${city && city.name !== prov.name ? city.name : ''}的格子上；这处奇观在${wp.join('、')}。下面的数字是这一格的。` }));
  }
  const place = [prov?.name, city && city.name !== prov?.name ? city.name : null].filter(Boolean).join(' · ');
  rows.push(el('div', { class: 'tt-place', text: place || (m.isWater(idx) ? '近海水域' : '未划定') }));
  const lonlat = isNum(c.lon) && isNum(c.lat) ? `${c.lon.toFixed(2)}°E，${c.lat.toFixed(2)}°N` : '';
  rows.push(el('div', { class: 'muted small', text: `${lonlat} · 格 ${c.q},${c.r}` }));
  const ter = [TERRAIN_LABEL[c.terrain] || c.terrain, LAND_LABEL[c.land] || c.land, isNum(c.elev_m) ? `海拔 ${fmtNum(c.elev_m)} 米` : null, c.river ? '有河流' : null].filter(Boolean).join(' · ');
  rows.push(el('div', { text: ter }));
  // 水域格（湖泊、水库、近岸）只要分到了人口或 GDP 也照样显示
  if (!m.isWater(idx) || (isNum(c.pop) && c.pop > 0) || (isNum(c.gdp) && c.gdp > 0)) {
    const est = [c.est_pop ? '人口' : null, c.est_gdp ? 'GDP' : null].filter(Boolean).join('、');
    rows.push(el('div', {}, [`人口 ${fmtPop(c.pop)} · GDP ${fmtGdp(c.gdp)}`, el('span', { class: 'muted', text: est ? `（该格分摊，可能含相邻城市分摊；${est}含估算）` : '（该格分摊，可能含相邻城市分摊）' })]));
  }
  const feats = c.features.filter((f) => FEATURE_META[f] && f !== 'wonder').map((f) => FEATURE_META[f].label);
  if (feats.length) rows.push(el('div', { text: `设施：${feats.join('、')}` }));
  const eg = m.energyByCell?.get(idx);
  if (eg) rows.push(el('div', { class: 'small', text: eg.items.map((e) => `${e.name}${isNum(e.capacity_mw) ? ` ${fmtNum(e.capacity_mw)} MW` : ''}`).join('；') }));
  const v = build.valueAt(idx);
  if (v && build.lens.field !== 'terrain') rows.push(el('div', { class: 'tt-lens' }, [`${build.lens.name}：`, el('strong', { text: v.text })]));
  return rows;
}

// ------------------------------------------------------------------ 城市面板
const UNIT_TYPE_LABEL = {
  prefecture: '地级单元', province_direct_county: '省直辖县级单元', bingtuan_city: '兵团师市', municipality_whole: '直辖市',
  sar_whole: '特别行政区', taiwan_whole: '省级单元',
};
export function renderCityPanel(body, m, city, { onFlyProvince, openSources }) {
  const prov = m.provByCode.get(city.province_adcode);
  const s = city.stats || {};
  const f = city.facilities || {};
  const derived = derivedFields(city);
  const est = (k) => (derived.has(k) && isNum(s[k]) ? '（推算）' : '');
  body.replaceChildren();
  body.append(el('div', { class: 'city-head' }, [
    el('div', { class: 'muted', text: [prov && prov.name !== city.name ? prov.name : null, UNIT_TYPE_LABEL[city.unit_type] || null, city.year ? `${city.year} 年数据` : null].filter(Boolean).join(' · ') }),
    el('span', { class: 'badge', title: '本页按 GDP 自定的分档（≥1 万亿元超大、≥4000 亿元或常住人口 ≥800 万大、≥1500 亿元中等），不是国务院按城区人口划分的城市规模', text: city.unit_type === 'taiwan_whole' ? '省级单元' : TIER_LABEL[city.tier] || city.tier || '未分级' }),
  ]));
  const kpi = (label, value, k) => el('div', { class: 'kpi' }, [el('span', { class: 'muted', text: label + (k ? est(k) : '') }), el('strong', { text: value })]);
  body.append(el('div', { class: 'kpis' }, [
    kpi(city.unit_type === 'taiwan_whole' ? '年末户籍人口' : '常住人口', fmtPop(s.population_wan), 'population_wan'),
    kpi('GDP', fmtGdp(s.gdp_yi), 'gdp_yi'),
    kpi('人均 GDP', isNum(s.gdp_per_capita_yuan) ? `${fmtNum(s.gdp_per_capita_yuan)} 元` : '缺', 'gdp_per_capita_yuan'),
    kpi('第三产业占比', fmtShare(s.tertiary_share), 'tertiary_share'),
  ]));

  // 产业补充指标（部分城市公报才有）
  const extraKeys = ['rd_intensity_pct', 'hightech_mfg_share_of_industry_pct', 'hightech_enterprises', 'finance_share_of_gdp_pct', 'industry_share_of_gdp_pct', 'info_software_share_of_gdp_pct'];
  const extra = extraKeys.filter((k) => isNum(s[k]));
  if (extra.length) {
    body.append(el('section', { class: 'blk' }, [el('h3', { text: '产业补充指标' }), ...extra.map((k) => {
      const ml = METRIC_LABEL[k] || { label: k, unit: '' };
      return el('div', { class: 'fac wide' }, [el('span', { class: 'muted', text: ml.label }), el('span', { class: 'num', text: fmtValue(s[k], ml.unit) + est(k) })]);
    })]));
  }

  // 数据说明：缺数据、兵团未单列、估算值（估算值不进 stats，只在这里说明）
  const notes = [];
  if (city.status_note) notes.push(readerNote(city.status_note));
  // 兵团师市的估算值只是省残差按面积分到格子，和师市自己发布的数字差得很远（如石河子），不在面板里显示
  for (const [k, e] of Object.entries(city.data_status === 'overlap_in_host' ? {} : city.estimates || {})) {
    const lab = k === 'population_wan' ? `常住人口约 ${fmtPop(e.value)}` : k === 'gdp_yi' ? `GDP 约 ${fmtGdp(e.value)}` : `${METRIC_LABEL[k]?.label || k} 约 ${e.value}`;
    const en = readerNote(e.note);
    notes.push(`地图分摊用的估算值：${lab}（${e.method === 'province_residual' ? '省残差法' : e.method === 'prior_year' ? '上一年官方值' : '按权重占比估算'}${en ? `：${en}` : ''}）。这是估算，不是统计数字，上面的指标仍显示“缺”。`);
  }
  const sn = readerNote(city.stats_note);
  if (derived.size) notes.push(`标“推算”的指标不是公报直接发布的数字：${sn || '由公报其他数字推算'}`);
  else if (sn && sn !== '同省级口径' && !Object.keys(city.estimates || {}).length) notes.push(`口径与出处：${sn}`);
  if (city.unit_type === 'taiwan_whole' || city.unit_type === 'sar_whole') { const pn = readerNote(prov?.note); if (pn) notes.push(pn); }
  if (isNum(s.primary_share) && s.primary_share === 0) notes.push('第一产业占比：公布的三次产业结构里第一产业四舍五入为 0，本页写作“<0.05%”。');
  const shown = notes.filter(Boolean);
  if (shown.length) body.append(el('section', { class: 'blk' }, [el('h3', { text: '数据说明' }), ...shown.map((t) => el('p', { class: 'evidence', text: t }))]));

  // 产业结构条
  const sec = el('section', { class: 'blk' }, [el('h3', { text: '产业结构' })]);
  if ([s.primary_share, s.secondary_share, s.tertiary_share].every(isNum)) {
    sec.append(structBar('本市', [
      { k: '第一产业', v: s.primary_share, c: '#a39a62' }, { k: '第二产业', v: s.secondary_share, c: '#7b6f8f' }, { k: '第三产业', v: s.tertiary_share, c: '#4f9a92' },
    ]));
  } else if (isNum(s.tertiary_share)) {
    sec.append(structBar('本市', [{ k: '第一、二产业', v: 100 - s.tertiary_share, c: '#5d6670' }, { k: '第三产业', v: s.tertiary_share, c: '#4f9a92' }]));
  } else sec.append(el('p', { class: 'muted', text: '本市产业结构缺数据。' }));
  const ps = prov?.stats || {};
  if (prov && prov.name !== city.name && [ps.primary_share, ps.secondary_share, ps.tertiary_share].every(isNum)) {
    sec.append(structBar(`所在省份（${prov.name}）`, [
      { k: '第一产业', v: ps.primary_share, c: '#a39a62' }, { k: '第二产业', v: ps.secondary_share, c: '#7b6f8f' }, { k: '第三产业', v: ps.tertiary_share, c: '#4f9a92' },
    ]));
  }
  body.append(sec);

  // 特色城区（全部条目，主特色在前）
  const specs = city.specialties?.length ? city.specialties : city.specialty ? [city.specialty] : [];
  body.append(el('section', { class: 'blk' }, [
    el('h3', { text: '特色城区' }),
    ...(specs.length ? specs.map((sp, k) => el('div', { class: 'spec-item' }, [
      el('div', { class: 'spec-row' }, [iconCanvas(18, (c, x, y) => drawDistrict(c, sp.district_type, x, y, 7.5)), el('strong', { text: sp.label || DISTRICT_LABEL[sp.district_type] || '' }), el('span', { class: 'muted', text: ` · ${DISTRICT_LABEL[sp.district_type] || sp.district_type || ''}${k === 0 && specs.length > 1 ? ' · 主特色' : ''}` })]),
      el('p', { class: 'evidence' }, [`依据：${sp.evidence || '缺'}`, safeUrl(sp.source_url) ? el('a', { href: safeUrl(sp.source_url), target: '_blank', rel: 'noopener noreferrer', text: ' 原文' }) : null]),
    ])) : [el('p', { class: 'muted', text: '没有官方名单依据的特色，不分配。' })]),
  ]));

  // 城市群
  const cds = city.clusters_detail?.length ? city.clusters_detail : (city.clusters || []).map((name) => ({ name }));
  body.append(el('section', { class: 'blk' }, [
    el('h3', { text: '所属城市群' }),
    cds.length ? el('div', { class: 'chips' }, cds.map((d) => el('span', { class: 'chip', title: d.role || '', text: `${d.name}${d.tier ? ` · ${d.tier}` : ''}${d.partial ? ' · 部分' : ''}` }))) : el('p', { class: 'muted', text: '未纳入城市群。' }),
    ...cds.filter((d) => d.role && d.role !== '成员').map((d) => el('p', { class: 'evidence', text: `${d.name}：${d.role}` })),
  ]));

  // 设施
  const zh = (n) => m.plantName?.get(n) || n;
  const list = (title, arr, missing = '无') => el('div', { class: 'fac' }, [
    el('span', { class: 'muted', text: title }),
    arr === null || arr === undefined ? el('span', { class: 'muted', text: '缺' }) : arr.length ? el('span', { text: arr.map(zh).join('、') }) : el('span', { class: 'muted', text: missing }),
  ]);
  const dfcTxt = `双一流 ${isNum(f.double_first_class) ? f.double_first_class : '缺'} 所`;
  const uni = !isNum(f.universities) ? null
    : isNum(f.universities_undergrad) && (f.universities_undergrad || f.universities_vocational)
      ? `${f.universities} 所（本科 ${f.universities_undergrad}、高职专科 ${f.universities_vocational ?? '缺'}；${dfcTxt}）`
      : ['810000', '820000'].includes(city.adcode) ? `${f.universities} 所（教育部港澳高校名单，不分本专科）`
        : `${f.universities} 所`;
  body.append(el('section', { class: 'blk' }, [
    el('h3', { text: '设施' }),
    el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '高校' }), uni ? el('span', { text: uni }) : el('span', { class: 'muted', text: '缺（教育部名单不含）' })]),
    list('机场', f.airports), list('港口', f.ports),
    isNum(f.power_plants) ? el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '大型电站' }), el('span', { text: f.power_plants ? `${f.power_plants} 座（≥300MW），合计 ${fmtNum(f.power_capacity_mw)} MW` : '无（≥300MW）' })]) : null,
    f.nuclear?.length ? list('运行核电', f.nuclear) : null,
    f.mega_hydro?.length ? list('特大水电', f.mega_hydro) : null,
    f.rail_hub !== undefined && f.rail_hub !== null ? el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '高铁' }), el('span', { text: f.rail_hub ? '2016 年“八纵八横”主通道点名的节点' : '未列入 2016 年“八纵八横”主通道点名节点（不代表没有高铁经过）' })]) : null,
  ]));

  // 来源
  const srcs = (city.sources?.length ? city.sources : prov?.sources) || [];
  const srcList = el('ul', { class: 'src' });
  for (const sItem of srcs) {
    const { name: nm, url } = cleanSource(sItem, city.stats_note || '');
    const name = (url ? nm : readerNote(nm)) || '来源';
    srcList.append(el('li', {}, url ? el('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: name }) : el('span', { text: name })));
  }
  body.append(el('section', { class: 'blk' }, [
    el('h3', { text: city.sources?.length ? '来源' : '来源（同省级）' }), srcs.length ? srcList : el('p', { class: 'muted', text: '缺来源记录。' }),
    el('div', { class: 'row-btns' }, [
      el('button', { class: 'btn ghost', type: 'button', onclick: openSources, text: '全部数据来源' }),
      prov ? el('button', { class: 'btn ghost', type: 'button', onclick: () => onFlyProvince(prov), text: `看${prov.name}全境` }) : null,
    ]),
  ]));
}

function structBar(title, parts) {
  const total = parts.reduce((a, p) => a + Math.max(0, p.v), 0) || 1;
  return el('div', { class: 'struct' }, [
    el('div', { class: 'muted small', text: title }),
    el('div', { class: 'bar' }, parts.map((p) => el('i', { style: { width: `${(Math.max(0, p.v) / total) * 100}%`, background: p.c }, title: `${p.k} ${fmtShare(p.v)}` }))),
    el('div', { class: 'bar-legend' }, parts.map((p) => el('span', {}, [el('i', { style: { background: p.c } }), `${p.k} ${fmtShare(p.v)}`]))),
  ]);
}

// ------------------------------------------------------------------ 奇观面板
export function renderWonderPanel(body, m, state, { onPick }) {
  body.replaceChildren();
  const types = [...new Set(m.wonders.map((w) => w.type))];
  const count = (t) => m.wonders.filter((w) => !t || w.type === t).length;
  const chips = el('div', { class: 'chips filter', role: 'tablist' }, [['', '全部'], ...types.map((t) => [t, WONDER_TYPE_LABEL[t] || t])].map(([t, label]) =>
    el('button', { type: 'button', class: `chip${state.type === t ? ' on' : ''}`, 'aria-pressed': state.type === t ? 'true' : 'false',
      onclick: () => { state.type = t; renderWonderPanel(body, m, state, { onPick }); }, text: `${label} ${count(t)}` })));
  body.append(chips);
  if (state.selected) {
    const w = state.selected;
    body.append(el('section', { class: 'blk wonder-detail' }, [
      el('div', { class: 'spec spec-row' }, [iconCanvas(20, (c, x, y) => drawBadge(c, w.type, x, y, 7, true, false)), el('strong', { text: w.name }), el('span', { class: 'muted', text: ` · ${WONDER_TYPE_LABEL[w.type] || w.type}` })]),
      el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '所在' }), el('span', { text: m.provByCode.get(w.prov)?.name || '缺' })]),
      el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '名次' }), el('span', { text: isNum(w.rank) ? `本类第 ${w.rank} 位` : '缺' })]),
      el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '评选规则' }), el('span', { text: w.rule || '缺' })]),
      el('div', { class: 'fac' }, [el('span', { class: 'muted', text: '来源' }), safeUrl(w.source) ? el('a', { href: safeUrl(w.source), target: '_blank', rel: 'noopener noreferrer', text: w.source }) : el('span', { text: w.source || '缺' })]),
      w.approx ? el('p', { class: 'evidence', text: `位置为近似点：${w.approx_note || '无精确坐标'}` }) : null,
      w.also_in?.length ? el('p', { class: 'evidence', text: `同一实体也在：${w.also_in.join('、')}` }) : null,
      w.same_cell?.length ? el('p', { class: 'evidence', text: `同格还有：${w.same_cell.join('、')}${w.icon === false ? '（本格图标显示的是优先级更高的奇观）' : ''}` }) : null,
    ]));
  }
  const list = el('ol', { class: 'wonders' });
  const rows = m.wonders.filter((w) => !state.type || w.type === state.type)
    .sort((a, b) => (a.type === b.type ? (a.rank ?? 999) - (b.rank ?? 999) : a.type.localeCompare(b.type)));
  for (const w of rows) {
    list.append(el('li', {}, el('button', {
      type: 'button', class: `wonder-item${state.selected === w ? ' on' : ''}`, onclick: () => onPick(w),
    }, [
      el('span', { class: 'star' }, iconCanvas(16, (c, x, y) => drawBadge(c, w.type, x, y, 5.6, false, false))),
      el('span', { class: 'w-name', text: w.name, title: w.name }),
      el('span', { class: 'muted small', text: `${WONDER_TYPE_LABEL[w.type] || w.type} · ${m.provByCode.get(w.prov)?.name || ''}` }),
    ])));
  }
  body.append(list);
  if (!rows.length) body.append(el('p', { class: 'muted', text: '暂无奇观数据。' }));
}

// ------------------------------------------------------------------ 顾问面板
export function renderAdvisorPanel(body, advisors, { onCity, onProv, onWonder }) {
  body.replaceChildren();
  body.append(el('p', { class: 'hint', text: '每条观察都由当前数据自动计算，只陈述数字。点名字可在地图上定位。' }));
  const grid = el('div', { class: 'advisors' });
  for (const a of advisors) {
    const card = el('article', { class: 'advisor' }, [
      el('header', {}, [el('span', { class: 'adv-icon', 'aria-hidden': 'true', text: a.icon }), el('h3', { text: a.name })]),
    ]);
    const ol = el('ol');
    for (const o of a.obs) {
      const li = el('li', {}, [el('p', { text: o.text })]);
      if (o.items?.length) {
        li.append(el('ul', { class: 'obs-items' }, o.items.map((it) => {
          const act = it.city ? () => onCity(it.city) : it.prov ? () => onProv(it.prov) : it.wonder ? () => onWonder(it.wonder) : null;
          const name = act ? el('button', { type: 'button', class: 'link', onclick: act, text: it.label }) : el('span', { text: it.label });
          return el('li', {}, [name, el('span', { class: 'muted', text: it.value })]);
        })));
      }
      ol.append(li);
    }
    card.append(ol);
    grid.append(card);
  }
  body.append(grid);
}

// ------------------------------------------------------------------ 来源弹窗
export function renderSources(dialogBody, sources, mock, year, nProv = 34, n31 = 31) {
  dialogBody.replaceChildren();
  if (mock) dialogBody.append(el('p', { class: 'warn', text: '当前页面使用演示假数据，数字不代表真实统计。' }));
  dialogBody.append(el('section', { class: 'src-intro' }, [
    el('p', {}, [el('strong', { text: '地图说明：' }), '边界数据来自 DataV.GeoAtlas，仅用于数据可视化示意。国界、省界、南海断续线与南海诸岛均按 DataV 边界绘制，台湾省、香港、澳门作为省级单元；南海诸岛小图常驻右下角。']),
    el('p', {}, [el('strong', { text: '数据口径：' }), `人口、GDP 等统计数据以 ${year || 2025} 年为准；大学学历人口为 2020 年第七次全国人口普查，大型电站装机约为 2019~2020 年（WRI 数据库，只算 ≥300MW，风电光伏基本未计入，约为全国发电装机的三分之一），核电为 2025 年运行机组。部分数据为估算或推算，地图浮层标“含估算”“推算”，城市详情写明方法。`]),
    el('p', {}, [el('strong', { text: '合计口径：' }), `顶部资源栏的人口、GDP 是 ${nProv} 个省级单元合计（含台湾省、香港、澳门）；页面其他处出现的“${n31} 省合计”口径不含台湾省、香港、澳门。`]),
    el('p', {}, [el('strong', { text: '致谢：' }), '海拔与地势起伏：CGIAR-CSI SRTM 90m v4.1，courtesy of CIAT（国际热带农业中心），本页只发布 25km 格子聚合值；行政边界：阿里云 DataV.GeoAtlas（数据来自高德开放平台）；土地覆盖：马里兰大学 GLAD 全球土地覆盖 2020；河流湖泊：Natural Earth；人口与经济：国家统计局、各省（区、市）及地级单元统计公报，港澳特区政府统计机构，台湾地区数据经中华经济研究院转载；设施与奇观：教育部、民航局、交通运输部、WRI、中国核能行业协会、UNESCO、文化和旅游部、国家林草局等，逐条见下表。']),
  ]));
  if (!sources?.length) { dialogBody.append(el('p', { class: 'muted', text: '暂无来源记录（缺 data/sources.json）。' })); return; }
  const groups = new Map();
  const domainName = (d) => String(d).replace(/第二轮核验修复补充来源（[^）]*）/, '补充来源');
  for (const s of sources) {
    const d = domainName(s.domain || '其他');
    if (!groups.has(d)) groups.set(d, []);
    groups.get(d).push(s);
  }
  for (const [d, arr] of groups) {
    const table = el('table', { class: 'src-table' }, [
      el('thead', {}, el('tr', {}, ['名称', '发布机构', '年份', '口径', '许可', '说明'].map((t) => el('th', { text: t })))),
      el('tbody', {}, arr.map((s) => {
        const url = safeUrl(s.url);
        const nm = stripMarks(String(s.name || url || '').replace(/人口民族/g, '人口概况'));
        return el('tr', {}, [
          el('td', {}, url ? el('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: nm }) : el('span', { text: nm })),
          el('td', { text: /(^|\/)scripts\/|\.py\b/.test(s.org || '') ? '本页整理' : stripMarks(s.org) }),
          el('td', { text: s.year != null ? stripMarks(String(s.year).replace(/cartopy_offlinedata/g, 'cartopy 离线数据包')) : '' }),
          el('td', { text: stripMarks(String(s.basis || '').replace(/[；;，,]?\s*字段含[^；;。]*/g, '')) }), el('td', { text: s.license || '' }), el('td', { text: readerNote(s.note) }),
        ]);
      })),
    ]);
    dialogBody.append(el('h3', { text: `${d}（${arr.length}）` }), el('div', { class: 'table-scroll' }, table));
  }
}

// ------------------------------------------------------------------ 搜索
export function initSearch(input, listEl, m, { onCity, onProv, onWonder }) {
  const items = [
    ...m.cities.map((c) => ({ kind: '城市', name: c.name, sub: m.provByCode.get(c.province_adcode)?.name || '', go: () => onCity(c) })),
    ...m.provinces.map((p) => ({ kind: '省级', name: p.name, sub: '', go: () => onProv(p) })),
    ...m.wonders.map((w) => ({ kind: '奇观', name: w.name, sub: WONDER_TYPE_LABEL[w.type] || '', go: () => onWonder(w) })),
  ];
  let results = [], active = -1;
  const close = () => { listEl.hidden = true; input.setAttribute('aria-expanded', 'false'); active = -1; };
  const pick = (r) => { if (!r) return; input.value = r.name; close(); input.blur(); r.go(); };
  const draw = () => {
    listEl.replaceChildren(...results.map((r, k) => el('li', {
      role: 'option', class: k === active ? 'on' : null, 'aria-selected': k === active ? 'true' : 'false',
      onpointerdown: (e) => { e.preventDefault(); pick(r); },
    }, [el('span', { class: 'kind', text: r.kind }), el('span', { text: r.name }), r.sub ? el('span', { class: 'muted small', text: r.sub }) : null])));
    listEl.hidden = !results.length;
    input.setAttribute('aria-expanded', results.length ? 'true' : 'false');
  };
  input.addEventListener('input', () => {
    const q = input.value.trim().replace(/\s+/g, '');
    if (!q) { results = []; draw(); return; }
    const score = (it) => (it.name === q ? 0 : it.name.startsWith(q) ? 1 : it.name.includes(q) ? 2 : 9);
    results = items.filter((it) => score(it) < 9).sort((a, b) => score(a) - score(b) || a.name.length - b.name.length).slice(0, 8);
    active = results.length ? 0 : -1;
    draw();
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { active = Math.min(results.length - 1, active + 1); draw(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { active = Math.max(0, active - 1); draw(); e.preventDefault(); }
    else if (e.key === 'Enter') { pick(results[active] || results[0]); e.preventDefault(); }
    else if (e.key === 'Escape') { close(); input.blur(); }
  });
  input.addEventListener('blur', () => setTimeout(close, 120));
}
