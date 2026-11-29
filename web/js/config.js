// 作品名与全局常量集中在这里，改名只改这一处。
export const APP_TITLE = '九州图鉴';
export const APP_SUBTITLE = '把国内公开统计数据铺进一张策略游戏地图';
export const DATA_BASE = './data/';

// 城市标签按缩放分层显示的阈值（单位：屏幕像素/公里）
export const TIER_MIN_ZOOM = { megacity: 0, large: 0.22, medium: 0.45, small: 0.9 };
export const TIER_LABEL = { megacity: '超大城市', large: '大城市', medium: '中等城市', small: '小城市' };

export const TERRAIN_LABEL = {
  plains: '平原', hills: '丘陵', mountains: '山地', plateau: '高原', desert: '荒漠', grassland: '草原',
  forest: '森林', wetland: '湿地', snow: '冰雪', urban: '城镇', island: '岛礁', water: '水域', coast: '近海',
};
export const LAND_LABEL = {
  cropland: '耕地', forest: '林地', grassland: '草地', shrub: '灌丛', bare: '裸地', snow: '冰雪',
  water: '水体', wetland: '湿地', urban: '城镇',
};
export const FEATURE_META = {
  airport: { label: '机场', color: '#9ec5ff' },
  port: { label: '港口', color: '#62d0d6' },
  rail_hub: { label: '八纵八横节点', color: '#f0a35e' },
  power: { label: '电站', color: '#ffd25e' },
  university: { label: '高校', color: '#c9a4ff' },
  nuclear: { label: '核电', color: '#9be8b4' },
  hydro_mega: { label: '特大水电', color: '#7cc4f2' },
  wonder: { label: '奇观', color: '#ffcf5a' },
};
export const WONDER_TYPE_LABEL = {
  world_heritage: '世界遗产', scenic_5a: '5A 景区', national_park: '国家公园', university: '名校', mega_project: '超级工程',
};
export const DISTRICT_LABEL = {
  tech: '科创区', industry: '制造区', port: '港口区', finance: '金融区', energy: '能源区', tourism: '文旅区',
  agri: '农业区', trade: '商贸区', hub: '枢纽区',
};
export const DISTRICT_COLOR = {
  tech: '#6fa3d6', industry: '#c58b5b', port: '#4fb3bf', finance: '#d6b04a', energy: '#c9675a',
  tourism: '#8dbb68', agri: '#b0b36a', trade: '#b48dc4', hub: '#9aa6b3',
};

// 城市指标的中文名（探索器、面板共用）；未列出的字段直接显示字段名
export const METRIC_LABEL = {
  population_wan: { label: '常住人口', unit: '万人' },
  gdp_yi: { label: 'GDP', unit: '亿元' },
  gdp_per_capita_yuan: { label: '人均 GDP', unit: '元' },
  tertiary_share: { label: '第三产业占比', unit: '%' },
  secondary_share: { label: '第二产业占比', unit: '%' },
  primary_share: { label: '第一产业占比', unit: '%' },
  urbanization_rate: { label: '城镇化率', unit: '%' },
  disposable_income_per_capita_yuan: { label: '人均可支配收入', unit: '元' },
  college_per_100k: { label: '大学学历人口', unit: '人/10万人' },
  area_km2: { label: '面积', unit: '平方公里' },
  universities: { label: '高校数（本科＋高职专科）', unit: '所' },
  universities_undergrad: { label: '本科高校数', unit: '所' },
  universities_vocational: { label: '高职（专科）院校数', unit: '所' },
  double_first_class: { label: '双一流高校数', unit: '所' },
  airports: { label: '机场数', unit: '个' },
  ports: { label: '港口统计条目数', unit: '条' },
  power_plants: { label: '大型电站数（≥300MW）', unit: '座' },
  power_capacity_mw: { label: '大型电站装机', unit: 'MW' },
  nuclear: { label: '运行核电站', unit: '座' },
  mega_hydro: { label: '特大水电站', unit: '座' },
  rd_intensity_pct: { label: '研发投入强度', unit: '%' },
  hightech_mfg_share_of_industry_pct: { label: '高技术制造业占规上工业比重', unit: '%' },
  hightech_enterprises: { label: '高新技术企业数', unit: '家' },
  finance_share_of_gdp_pct: { label: '金融业增加值占比', unit: '%' },
  industry_share_of_gdp_pct: { label: '工业增加值占比', unit: '%' },
  info_software_share_of_gdp_pct: { label: '信息软件业增加值占比', unit: '%' },
};

// 特色城区（cities.json 的 district_type 为中文类别）：颜色＝类别，glyph＝徽标里的几何符号
export const DISTRICT_META = {
  制造重镇: { color: '#c58b5b', glyph: 'gear' },
  电子城: { color: '#5b8ff9', glyph: 'chip' },
  港口枢纽: { color: '#3fb6c1', glyph: 'anchor' },
  汽车城: { color: '#e8684a', glyph: 'wheel' },
  商贸物流: { color: '#b48dc4', glyph: 'crate' },
  能源基地: { color: '#e6c65c', glyph: 'bolt' },
  航空航天: { color: '#a3a8f0', glyph: 'rocket' },
  高校学府: { color: '#8dc26a', glyph: 'book' },
  科技园区: { color: '#d980c8', glyph: 'orbit' },
  化工基地: { color: '#b0a089', glyph: 'flask' },
  金融中心: { color: '#d9b44a', glyph: 'stack' },
};
for (const [k, v] of Object.entries(DISTRICT_META)) { DISTRICT_COLOR[k] ??= v.color; DISTRICT_LABEL[k] ??= k; }

// 城市群分类色：18 个城市群相邻的尽量用色相差得远的颜色（地图上另写群名）
export const CLUSTER_COLOR = {
  长三角: '#e8684a', '珠三角（粤港澳大湾区）': '#f6bd16', 京津冀: '#5b8ff9', 长江中游: '#5ad8a6', 成渝: '#d4589c',
  中原: '#9270ca', 山东半岛: '#6dc8ec', 北部湾: '#ff9d4d', 关中平原: '#c9a227', 哈长: '#c9a0f5', 辽中南: '#ff99c3',
  '兰州－西宁': '#26a69a', 黔中: '#c49a6c', 山西中部: '#f28b82', 滇中: '#4dd0e1', 天山北坡: '#ffe082', 呼包鄂榆: '#7986cb', 宁夏沿黄: '#aed581',
};

// 名牌上的小数字：这些视角显示 GDP（金币），其余显示常住人口
export const GDP_LENSES = new Set(['gdp_density', 'gdp_pc', 'tertiary', 'secondary', 'primary', 'income']);
// 中高倍才出现的东西（单位：屏幕像素/公里）
export const PLATE_MIN_ZOOM = 0.5;      // 城市名牌（带底板与数字）
export const DISTRICT_MIN_ZOOM = 1.1;   // 特色城区徽标（特色城区视角下 0.45 起）
