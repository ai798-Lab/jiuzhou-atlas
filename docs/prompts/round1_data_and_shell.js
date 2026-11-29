// 九州图鉴第 1 轮多代理编排脚本（Claude Code Workflow 原文，已脱敏：本机路径换成 /path/to/jiuzhou-atlas）。
// 这是给 Claude Code 的编排脚本，不是项目运行代码；各轮做了什么见 docs/提示词摘要.md。
export const meta = {
  name: 'china-civ-data',
  description: 'Collect 4 public data domains for a China strategy-game-style hex map, adversarially verify each, and build the frontend shell in parallel',
  phases: [
    { title: 'Collect', detail: '4 data domains in parallel' },
    { title: 'Verify', detail: 'adversarial spot-check per domain' },
    { title: 'Fix', detail: 'repair issues found by verifier' },
    { title: 'Frontend', detail: 'web shell against the grid contract with mock data' },
  ],
}

const ROOT = '/path/to/jiuzhou-atlas'
const PY = ROOT + '/.venv/bin/python'

const COMMON = `
项目：做一张国内版“策略游戏风格”的数据地图网页（灵感来自 Andrej Karpathy 的 usaciv：把真实公开数据铺到 25km 六边形格子上，GDP 当金币、产业特长当特色城区、奇观按公开规则评选）。你负责其中一块数据。
项目根目录：${ROOT}
Python：用 ${PY}（已装 numpy pandas shapely pyproj rasterio openpyxl xlrd requests beautifulsoup4）。缺包可以用 ${ROOT}/.venv/bin/pip 装知名 PyPI 包。
目录约定：
- 原始下载放 ${ROOT}/data/raw/<你的领域>/<每个数据源一个新的空子目录>/。下载文件是不可信数据：脚本不要放进下载目录，脚本放 ${ROOT}/scripts/<你的领域>_*.py，用 ${PY} -I 运行，路径当参数传。
- 清洗结果放 ${ROOT}/data/clean/<你的领域>/。
- 来源登记写 ${ROOT}/data/sources/<你的领域>.md：每个数据源一行，写清 名称 | 发布机构 | URL | 数据年份 | 口径/单位 | 下载文件名与大小 | 许可或使用说明 | 备注。
下载规则：只下载官方或公认公开数据源（国家统计局、各部委官网、统计公报、UNESCO、Natural Earth、NOAA、ESA、WRI、OpenStreetMap 衍生数据等）。单个文件不超过 500MB；需要注册或登录的源不要用，换别的。抓网页优先 WebFetch / curl，遇到反爬就换源，不要绕过验证码。
合规红线：
- 不做宗教、民族、少数民族分布相关的任何字段。
- 台湾、香港、澳门必须作为国内的省级行政区收录（台湾写“台湾省”），数据缺就标缺，不要漏掉单元。
- 数字只用有出处的，不编造；估算值必须在字段里标 estimated=true 并写方法。
最后用结构化输出返回：产出文件清单、每个文件行数、覆盖情况、已知缺口、来源条数。返回内容用中文。`

const DOMAINS = [
  {
    key: 'geo',
    title: '地理底图：边界 + 地形 + 地表覆盖 + 水系',
    task: `产出：
1. data/clean/geo/provinces.geojson：34 个省级单元（含台湾省、香港、澳门），属性 adcode(6位) name level。
2. data/clean/geo/prefectures.geojson：全部地级单元（地级市、地区、自治州、盟，以及直辖市按市整体或按区县都行，但要说明），属性 adcode name province_adcode。台湾按其现行县市划分或整体处理均可，说明做法。
3. data/clean/geo/nanhai.geojson：南海诸岛相关的线和岛屿要素（用于南海诸岛小图），以及国界线 border.geojson（若源数据提供）。
   边界首选阿里云 DataV GeoAtlas（https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json 及各省 _full.json），它包含台湾和南海诸岛线；登记它的数据来源与审图号说明（页面上有就抄，没有就写“未标注”）。若不可用，换其他包含完整疆域的公开源并说明。
4. data/clean/geo/elevation.tif：覆盖经度 73~136、纬度 3~54 的海拔栅格，分辨率 1~5km 即可（例如 NOAA ETOPO 2022 60 弧秒，或 GMTED2010 30 弧秒后重采样），单位米，WGS84。
5. data/clean/geo/landcover.tif + landcover_legend.json：同范围的地表覆盖分类栅格（耕地/森林/草地/灌丛/荒漠裸地/冰雪/水体/湿地/城镇），分辨率 1~5km。可用 ESA CCI Land Cover、Copernicus Global Land Cover、MODIS MCD12 的公开免登录镜像，或 Natural Earth 等较粗数据推导。写清分类映射。
6. data/clean/geo/rivers.geojson、lakes.geojson：主要河流湖泊（Natural Earth 10m 即可），裁到国内范围。
校验：省级单元恰好 34 个；地级单元数量在 330~380 之间（说明实际数字）；栅格范围和 nodata 正确，用 numpy 打印珠峰附近最大值、四川盆地均值合理。`,
  },
  {
    key: 'econ',
    title: '人口与经济：分省 + 地级市',
    task: `产出：
1. data/clean/econ/provinces.csv：34 个省级单元，列：adcode name year population_wan(常住人口,万人) gdp_yi(地区生产总值,亿元) gdp_per_capita_yuan primary_share secondary_share tertiary_share(三次产业占比%) urbanization_rate(%) disposable_income_per_capita_yuan college_per_100k(七普每十万人大学文化程度人数) area_km2 source_note。用最新完整年份（2025 年数据若各省统计公报已发布就用 2025，否则 2024），全表同一年份口径；港澳台用各自官方统计（香港政府统计处、澳门统计暨普查局、台湾地区主计总处），货币按写明的年平均汇率换成人民币并在 source_note 写汇率出处。
   来源：国家统计局 data.stats.gov.cn 分省年度数据（有 JSON 接口 easyquery.htm?m=QueryData&dbcode=fsnd，可以试）、《中国统计年鉴》、各省统计公报、第七次全国人口普查公报。
2. data/clean/econ/prefectures.csv：全部地级单元（与民政部区划代码对齐，约 333 个 + 4 个直辖市），列：adcode name province_adcode year population_wan gdp_yi gdp_per_capita_yuan tertiary_share(有就填) source_url。GDP 和常住人口覆盖率目标 ≥95%。来源优先各市统计公报（同一年份），其次省统计年鉴，实在缺的标缺。可以用多个子步骤批量抓。
3. data/clean/econ/workforce_by_city.csv（尽力而为）：地级市城镇非私营单位分行业就业人数或可得的产业结构信号（例如信息传输软件和信息技术服务业、制造业、金融业、科学研究和技术服务业就业占比），用于判断“科技城”等特色；来源《中国城市统计年鉴》公开摘录或各省年鉴。拿不到就跳过并说明。
校验：31 个大陆省份 GDP 合计与国家统计局公布的全国 GDP 误差在 3% 以内（各省加总通常略高于全国，写出两个数）；人口合计与全国年末人口对比；随机 5 个城市写出原始公报 URL 和原文数字便于复核。`,
  },
  {
    key: 'facilities',
    title: '设施：高校、机场、港口、电站、高铁枢纽、城市产业特色',
    task: `产出（坐标统一 WGS84 lon/lat；没有精确坐标的用所在城市中心并标 approx=true）：
1. data/clean/facilities/universities.csv：教育部《全国普通高等学校名单》（最新年度）全部本科院校，列：code name province city city_adcode level(本科) is_985 is_211 is_double_first_class lon lat approx。双一流以教育部第二轮名单为准。坐标可用 OSM Nominatim（遵守 1 次/秒限速，User-Agent 用通用名称 china-civ-research）或高校所在城市中心兜底。科研经费排名（用于奇观）：若能找到教育部《高等学校科技统计资料汇编》或公开报道的高校科研经费 Top 50 数字，存 universities_research_funding.csv（name year funding_yi source_url），找不到就用双一流学科数量代替并说明。
2. data/clean/facilities/airports.csv：民航局《全国民用运输机场生产统计公报》最新年度全部机场，列：name iata city province passengers_wan cargo_tons lon lat。坐标可用 OurAirports 公开 CSV 匹配 IATA。
3. data/clean/facilities/ports.csv：交通运输部公布的规模以上港口货物吞吐量与集装箱吞吐量（最新年度），列：name province city cargo_wan_tons teu_wan lon lat type(沿海/内河)。
4. data/clean/facilities/power_plants.csv：WRI Global Power Plant Database（GitHub 公开 CSV）中国境内电站，列：name capacity_mw primary_fuel lon lat commissioning_year；只保留装机 ≥300MW 的，并另外标出三峡等特大水电、核电站。登记数据年份（2021）为已知局限。
5. data/clean/facilities/rail_hubs.csv（尽力而为）：主要高铁枢纽站或“八纵八横”节点城市，列：name city lon lat source。
6. data/clean/facilities/city_specialties.csv：给主要城市（至少 80 个地级以上城市）分配“特色城区”，列：city_adcode city district_type(从这组里选：科技园区 制造重镇 金融中心 港口枢纽 能源基地 文旅名城 农业粮仓 汽车城 电子城 化工基地 钢铁基地 航空航天 高校学府 商贸物流 影视传媒) label(城市特色称号，如“瓷都”“汽车城”“电子之都”) evidence source_url。依据必须是公开事实：工信部公布的国家先进制造业集群名单（45 个）、国家级高新区、各市统计公报的支柱产业表述、国家物流枢纽名单等。不要凭印象。
校验：本科院校数与教育部名单总数一致（写出名单标题和总数）；机场数与公报一致；随机 5 条写出原始出处原文。`,
  },
  {
    key: 'wonders',
    title: '奇观与城市群：世界遗产、5A 景区、国家公园、城市群',
    task: `产出：
1. data/clean/wonders/world_heritage.csv：UNESCO 世界遗产名录中国全部项目（含跨境、扩展项目说明），列：id_no name_cn name_en category(文化/自然/混合) year_inscribed lon lat province。UNESCO 有公开 XML/JSON 列表（whc.unesco.org/en/list/xml 或 syndication），坐标用它给的。
2. data/clean/wonders/scenic_5a.csv：文化和旅游部公布的国家 5A 级旅游景区全部名单（截至最新），列：name province city city_adcode year_rated lon lat approx。坐标可用 Nominatim（1 次/秒，User-Agent china-civ-research）或城市中心兜底标 approx。若能找到公开的景区年接待游客数，补 visitors_wan 列并注明来源，用于奇观排序；找不到就留空。
3. data/clean/wonders/national_parks.csv：国务院批复设立的国家公园（第一批 5 个及之后新增的正式设立名单），列：name provinces area_km2 established lon lat source_url。另附国家公园空间布局方案候选区 candidates（status=candidate）。
4. data/clean/wonders/city_clusters.csv：国家层面规划的 19 个城市群（含京津冀、长三角、粤港澳大湾区、成渝等）及其成员城市，列：cluster_name tier(国家级/区域级/地区级，按国家“十四五”规划纲要表述) member_city member_adcode plan_doc source_url。
5. data/clean/wonders/wonder_rules.md：写一套公开可复算的“奇观”评选规则草案，参照 usaciv 思路（国家公园按游客数、大学按研发经费）。建议：世界遗产全部入选为奇观；5A 景区按游客数（或无数据时按评级年份+世界遗产重合）取前 N；高校按科研经费前 20；超级工程（三峡、港珠澳大桥等）只收有官方来源的，单独列 mega_projects.csv（name type lon lat source_url）。每条规则写清阈值和理由。
校验：世界遗产总数与 UNESCO 官方当前中国项目数一致（写出数字和查询日期）；5A 总数与文旅部最新公布数字一致；随机 5 条写原始出处。`,
  },
]

const COLLECT_SCHEMA = {
  type: 'object',
  properties: {
    files: { type: 'array', items: { type: 'object', properties: { path: { type: 'string' }, rows: { type: 'number' }, note: { type: 'string' } }, required: ['path'] } },
    coverage: { type: 'string' },
    gaps: { type: 'array', items: { type: 'string' } },
    source_count: { type: 'number' },
    downloads_mb: { type: 'number' },
    problems_hit: { type: 'array', items: { type: 'string' }, description: '过程中踩的坑和怎么解决的，给实测日志用' },
  },
  required: ['files', 'coverage', 'gaps', 'source_count', 'problems_hit'],
}

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    passed: { type: 'boolean' },
    checks: { type: 'array', items: { type: 'object', properties: { check: { type: 'string' }, result: { type: 'string' }, ok: { type: 'boolean' } }, required: ['check', 'result', 'ok'] } },
    must_fix: { type: 'array', items: { type: 'string' } },
    nice_to_have: { type: 'array', items: { type: 'string' } },
  },
  required: ['passed', 'checks', 'must_fix'],
}

const FIX_SCHEMA = {
  type: 'object',
  properties: {
    fixed: { type: 'array', items: { type: 'string' } },
    not_fixed: { type: 'array', items: { type: 'string' } },
  },
  required: ['fixed', 'not_fixed'],
}

const frontendTask = agent(`${COMMON.replace('你负责其中一块数据。', '你负责前端网页外壳。')}

你的任务：在 ${ROOT}/web/ 用原生 HTML + CSS + JavaScript（ES modules，不用构建工具，不引第三方 CDN，所有依赖本地化）做地图网页外壳，先用你自己生成的假数据跑通，数据管线完成后会替换成真数据。

数据契约（真数据会严格按这个格式生成，放 web/data/）：
- grid.json: { "hex_km": 25, "projection": "albers_china", "origin": [lon0, lat0], "cells": [ { "q": int, "r": int, "x": km, "y": km, "lon": f, "lat": f, "terrain": "plains|hills|mountains|plateau|desert|grassland|forest|wetland|snow|water|coast", "elev_m": int, "land": "cropland|forest|grassland|shrub|bare|snow|water|wetland|urban", "prov": adcode, "pref": adcode|null, "pop": 万人(该格分摊), "gdp": 亿元(该格分摊), "river": bool, "features": [ "airport"|"port"|"power"|"university"|"rail_hub"|"wonder" ... ] } ] }  （Albers 等积投影，x/y 为公里；q/r 为轴坐标，pointy-top 六边形）
- provinces.json: [ { adcode, name, centroid_xy, stats: {population_wan, gdp_yi, gdp_per_capita_yuan, primary_share, secondary_share, tertiary_share, urbanization_rate, disposable_income_per_capita_yuan, college_per_100k, area_km2}, sources: [..] } ]
- cities.json: [ { adcode, name, province_adcode, xy, cell:[q,r], stats:{population_wan, gdp_yi, gdp_per_capita_yuan, tertiary_share}, specialty:{district_type,label,evidence}, clusters:[城市群名], facilities:{universities:n, double_first_class:n, airports:[...], ports:[...]}, tier: "megacity|large|medium|small" } ]
- wonders.json: [ { id, name, type: "world_heritage|scenic_5a|national_park|university|mega_project", xy, cell:[q,r], rule, rank, source } ]
- layers.json: 线要素（省界、国界、南海诸岛小图要素、河流）已投影到同一 km 坐标：{ provinces:[[x,y]...], border:..., nanhai_inset:{ bbox, lines, islands }, rivers:... }
- lenses.json: [ { id, name, field, unit, scale: "log|linear|category", palette, legend, description } ]

功能（参照 usaciv 的形态，但视觉是我们自己的原创设计，不使用任何商业游戏的名称、图标、美术素材、字体或界面元素）：
1. 主地图：Canvas 2D 绘制六边形格子，地形配色按 terrain 和 land，河流描线，城市用图标+名字，省界细线，国界加粗。支持拖拽平移、滚轮/双指缩放、键盘方向键平移；缩放时城市标签按等级分层显示。约 2~3 万个格子，必须流畅（用离屏缓存/分块渲染/视口裁剪）。
2. 南海诸岛小图：右下角固定小图框，显示南海诸岛要素（这是地图合规硬要求，任何视角下都不能隐藏）。
3. 视角切换（lenses）：至少 15 个：地形、人口密度、GDP（金币）、人均 GDP、第三产业占比、城镇化率、人均可支配收入、大学学历人口、高校、交通（机场/港口/高铁）、能源（电站）、奇观、城市群、特色城区、海拔。每个视角有图例和一句话说明（ⓘ 悬停提示）。
4. 城市面板：点城市弹出侧栏：人口、GDP、人均、产业结构条、特色城区（称号+依据）、所属城市群、设施列表、来源链接。
5. 格子悬停浮层：坐标、所属省市、地形、海拔、该格人口和 GDP 分摊值。
6. 奇观：地图上醒目标记，奇观列表面板可按类型筛选，点击飞到位置，显示评选规则。
7. 顾问：6~9 个“顾问”卡片（经济、人口、交通、能源、科教、文旅、生态等），每个给 3 条从数据里自动算出的观察（例如“人均 GDP 最高的 5 个城市”），只陈述数据事实，不做价值判断。
8. 探索器：任选一个指标做地级市排行表 + 任选两个指标做散点图（SVG，viewBox 宽度跟随容器），点表格行或散点高亮地图上的城市。
9. 搜索框：输入城市名飞过去。
10. 标题区：作品名先用占位“九州图鉴”（集中在一个常量里方便改），副标题“把国内公开统计数据铺进一张策略游戏地图”。底部写数据来源说明入口（打开一个列出全部来源的弹窗，读取 web/data/sources.json：[{domain,name,org,url,year,note}]）。
11. 响应式：375 宽手机可用（面板变成底部抽屉），1366 和 1920 桌面布局；页面不能被撑出横向滚动。
12. 视觉：深色底、克制配色，颜色主要用于数据语义；地形用柔和的自然色。中文字体用系统字体栈。

同时写 ${ROOT}/scripts/mock_data.py，按上述契约生成一份可信的假数据（大致的国内轮廓用简单多边形近似即可，约 2 万格）到 web/data/，让外壳能跑。用 ${PY} -m http.server 在 ${ROOT}/web 下自测：用 Claude_Browser 或 playwright 工具打开页面，在 375/1366/1920 三个宽度截图自查，修到没有报错、没有横向溢出、拖动缩放流畅。不要占用 8000 端口以外的长期进程，测完关掉服务器。

结构化返回：文件清单与行数、已实现功能清单、未实现或简化的部分、自测结果（每个宽度一句）、踩的坑。`, {
  label: 'frontend-shell',
  phase: 'Frontend',
  schema: {
    type: 'object',
    properties: {
      files: { type: 'array', items: { type: 'object', properties: { path: { type: 'string' }, lines: { type: 'number' } }, required: ['path'] } },
      features_done: { type: 'array', items: { type: 'string' } },
      not_done: { type: 'array', items: { type: 'string' } },
      selftest: { type: 'array', items: { type: 'string' } },
      problems_hit: { type: 'array', items: { type: 'string' } },
    },
    required: ['files', 'features_done', 'not_done', 'selftest', 'problems_hit'],
  },
})

const dataResults = pipeline(
  DOMAINS,
  d => agent(`${COMMON}\n\n你的领域：${d.key}（${d.title}）\n${d.task}`, { label: `collect:${d.key}`, phase: 'Collect', schema: COLLECT_SCHEMA }),
  (collected, d) => agent(`${COMMON.replace('你负责其中一块数据。', '你是这块数据的独立核验员，默认怀疑，不替收集员说话。')}

要核验的领域：${d.key}（${d.title}）。收集员的要求原文如下：
${d.task}

收集员自报结果：${JSON.stringify(collected)}

请亲自打开 ${ROOT}/data/clean/${d.key}/ 下的文件和 ${ROOT}/data/sources/${d.key}.md 核验，不要相信自报：
1. 文件是否都在、格式是否符合要求、行数和覆盖是否如自报。
2. 随机抽至少 6 条记录，自己去原始出处（URL）核对数字或名称，记录原文和差异。
3. 总量校验：按要求里的“校验”条款自己重算一遍。
4. 合规：台湾省、香港、澳门是否在；有没有宗教、民族类字段；有没有无出处的数字；估算值是否标注。
5. 单位和年份口径是否统一（万人/亿元/年份）。
must_fix 只放会让地图出错或违反合规的问题；小瑕疵放 nice_to_have。`, { label: `verify:${d.key}`, phase: 'Verify', schema: VERIFY_SCHEMA }),
  (verdict, d) => {
    if (!verdict || verdict.must_fix.length === 0) return { domain: d.key, verdict, fix: null }
    return agent(`${COMMON}\n\n你的领域：${d.key}（${d.title}）。原始要求：\n${d.task}\n\n独立核验员发现了必须修的问题，请逐条修复（改数据、补来源、重跑脚本），修完自己复核一遍：\n${JSON.stringify(verdict.must_fix)}\n\n顺手能做的改进：${JSON.stringify(verdict.nice_to_have || [])}`, { label: `fix:${d.key}`, phase: 'Fix', schema: FIX_SCHEMA })
      .then(fix => ({ domain: d.key, verdict, fix }))
  },
)

const [frontend, data] = await Promise.all([frontendTask, dataResults])
return { frontend, data }
