// 国情资源栏：顶部一条真实汇总数字（全部从已载入的数据算，不手写），点一项切到对应视角。
import { el, isNum, fmtNum } from './util.js';
import { iconCanvas, drawCoin, drawPerson, drawEmblem, drawBadge, drawDistrict } from './glyphs.js';
import { drawGlyph } from './map.js';
import { infoIcon } from './ui.js';

const sum = (arr, f) => arr.reduce((a, x) => a + (isNum(f(x)) ? f(x) : 0), 0);

export function computeResources(m) {
  const P = m.provinces;
  const isHMT = (p) => ['710000', '810000', '820000'].includes(p.adcode);
  const pop = sum(P, (p) => p.stats.population_wan);
  const pop31 = sum(P.filter((p) => !isHMT(p)), (p) => p.stats.population_wan);
  const gdp = sum(P, (p) => p.stats.gdp_yi);
  const gdp31 = sum(P.filter((p) => !isHMT(p)), (p) => p.stats.gdp_yi);
  const nProv = P.length;
  const n31 = P.filter((p) => !isHMT(p)).length;
  const cities = m.cities.filter((c) => c.unit_type !== 'taiwan_whole');
  const clusters = new Set(cities.flatMap((c) => c.clusters || []));
  const specs = cities.reduce((a, c) => a + (c.specialties?.length || (c.specialty ? 1 : 0)), 0);
  const specCities = cities.filter((c) => c.specialties?.length || c.specialty).length;
  const uni = sum(P, (p) => p.facilities?.universities);
  const capMw = sum(P, (p) => p.facilities?.power_capacity_mw);
  const wonderTypes = new Set(m.wonders.map((w) => w.type)).size;
  return [
    { key: 'pop', lens: 'pop_density', label: '人口', value: `${(pop / 10000).toFixed(2)} 亿`,
      icon: (c, x, y) => drawPerson(c, x, y, 6.5, '#b9c6d6'),
      tip: `${nProv} 个省级单元 ${m.year || 2025} 年末人口合计 ${fmtNum(pop)} 万人（台湾省为户籍人口，其余为常住人口）；${n31} 个省、自治区、直辖市合计 ${fmtNum(pop31)} 万人。资源栏是 ${nProv} 个省级单元合计，其他处出现的“${n31} 省合计”口径不含台湾省、香港、澳门。点击切到人口密度视角。` },
    { key: 'gdp', lens: 'gdp_density', label: 'GDP', value: `${(gdp / 10000).toFixed(1)} 万亿元`, gold: true,
      icon: (c, x, y) => drawCoin(c, x, y, 6.5),
      tip: `${nProv} 个省级单元 ${m.year || 2025} 年 GDP 合计 ${fmtNum(gdp)} 亿元（港澳台按各自统计机构公布的年均汇率折算人民币）；${n31} 个省、自治区、直辖市合计 ${fmtNum(gdp31)} 亿元（不含台湾省、香港、澳门）。省级数字相加与国家统计局公布的全国数可能不一致。点击切到 GDP 密度视角。` },
    { key: 'cities', lens: 'clusters', label: '城市', value: `${cities.length}`,
      icon: (c, x, y) => drawEmblem(c, x, y + 0.5, 5.2, 'large', false),
      tip: `地级行政单元 ${cities.length} 个（含直辖市、港澳、省直辖县级单元、兵团师市；台湾省数据为全省合计，不计入），其中 ${cities.filter((c) => c.clusters?.length).length} 个纳入 ${clusters.size} 个国家级城市群。点击切到城市群视角。` },
    { key: 'wonders', lens: 'wonders', label: '奇观', value: `${m.wonders.length}`,
      icon: (c, x, y) => drawBadge(c, 'world_heritage', x, y, 6, false, false),
      tip: `${wonderTypes} 类共 ${m.wonders.length} 处：世界遗产、5A 景区、国家公园、名校、超级工程，评选规则见奇观面板。点击切到奇观视角。` },
    { key: 'spec', lens: 'specialty', label: '特色城区', value: `${specs}`,
      icon: (c, x, y) => drawDistrict(c, '电子城', x, y, 7),
      tip: `${specCities} 个城市有官方名单依据的特色，共 ${specs} 条（一个城市可有多条）。点击切到特色城区视角。` },
    { key: 'uni', lens: 'universities', label: '高校', value: `${fmtNum(uni)} 所`,
      icon: (c, x, y) => drawGlyph(c, 'university', x, y, 5.5),
      tip: `教育部全国高等学校名单合计 ${fmtNum(uni)} 所（台湾省、港澳不在该名单内）。点击切到高校视角。` },
    { key: 'power', lens: 'energy', label: '大型电站装机', value: `${fmtNum(capMw / 1000)} GW`,
      icon: (c, x, y) => drawGlyph(c, 'power', x, y, 6),
      tip: `装机 ≥300MW 的电站合计 ${fmtNum(capMw)} MW（WRI 全球电厂数据库，约 2019~2020 年口径，之后投产的未计入）。点击切到能源视角。` },
  ];
}

export function renderResourceBar(host, m, { onLens, hasLens }) {
  const items = computeResources(m);
  host.replaceChildren();
  const btns = [];
  for (const it of items) {
    const can = hasLens(it.lens);
    const b = el('button', {
      type: 'button', class: `res${it.gold ? ' gold' : ''}`, 'data-lens': it.lens, disabled: !can,
      'aria-label': `${it.label} ${it.value}，切到对应视角`,
      onclick: () => onLens(it.lens),
    }, [iconCanvas(16, it.icon, 'res-icon'), el('span', { class: 'res-label', text: it.label }), el('strong', { class: 'res-val', text: it.value })]);
    btns.push(b);
    host.append(el('div', { class: 'res-item' }, [b, infoIcon(it.tip, it.label)]));
  }
  return {
    setActive(lensId) { for (const b of btns) b.classList.toggle('on', b.dataset.lens === lensId); },
  };
}
