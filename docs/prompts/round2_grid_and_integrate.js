// 九州图鉴第 2 轮多代理编排脚本（Claude Code Workflow 原文，已脱敏：本机路径换成 /path/to/jiuzhou-atlas）。
// 这是给 Claude Code 的编排脚本，不是项目运行代码；各轮做了什么见 docs/提示词摘要.md。
export const meta = {
  name: 'china-civ-grid-integrate',
  description: 'Grid real data onto 25km hexes, adversarially verify gates and map compliance, then wire real data into the frontend and run browser acceptance',
  phases: [
    { title: 'Grid', detail: 'build_grid.py → web/data/*.json' },
    { title: 'Verify grid', detail: 'gates + compliance + spot checks' },
    { title: 'Fix grid' },
    { title: 'Integrate', detail: 'frontend on real data' },
    { title: 'Accept', detail: 'independent browser acceptance' },
    { title: 'Polish' },
  ],
}

const ROOT = '/path/to/jiuzhou-atlas'
const PY = ROOT + '/.venv/bin/python -I'

const CTX = `
项目：${ROOT}。这是一个“把国内公开统计数据铺进一张策略游戏风格六边形地图”的网页，作品名“九州图鉴”。
已有：
- data/clean/{geo,econ,facilities,wonders}/ 是已核验的清洗数据；data/sources/*.md 是来源登记；data/clean/wonders/wonder_rules.md 是奇观评选规则。
- web/ 是已跑通的前端外壳（vanilla JS + Canvas），目前读的是 scripts/mock_data.py 生成的假数据。web/README.md 写明了外壳对数据的约定（field 语法、layers 格式、南海诸岛要素格式、尖顶轴坐标），以它为准。
- Python 用 ${PY}（已装 shapely、pyproj、rasterio、numpy、pandas）。
硬规则：
- 不编数字。缺的数据留空并标 missing/estimated，前端显示“缺”。估算一律在数据里带 estimated 标记和方法说明。
- 地图合规：国界、省界只用 data/clean/geo 里的 DataV 边界（含台湾省、藏南、阿克赛钦、南海断续线和诸岛）；台湾省、香港、澳门作为省级单元；南海诸岛小图必须常驻。不出现宗教、民族字段。河流湖泊只用修正后的中文名，名字为空的不标注。
- data/clean/geo/elevation.tif 是 CGIAR SRTM，非商业许可，不得复制进 web/，只能发布 25km 聚合后的格子值；来源弹窗里致谢 CIAT。
- 不用任何商业游戏的名称、素材、字体或界面。
- 文案用“国内”，不写“中国”二字作为地名称呼（机构专名如“中国核能行业协会”可保留）。
`

const GRID_TASK = `${CTX}
任务：写 scripts/build_grid.py（可拆成 scripts/grid_*.py 多个模块），用真实数据生成 web/data/ 下的 grid.json、provinces.json、cities.json、wonders.json、layers.json、lenses.json、sources.json，替换假数据（先把现有假数据备份到 web/data_mock/）。字段契约先读 web/README.md 和 web/js/data.js、web/js/lenses.js，保持兼容；需要新增字段就加，并同步写进 web/README.md。
具体要求：
1. 网格：Albers 等积投影（与 mock_data.py 相同参数），25km 尖顶六边形，轴坐标 q/r。覆盖全部陆地（含台湾、海南、南海诸岛所在格子尽量保留）和近海一圈。每格记录 lon/lat、prov、pref（adcode，按格子与地级多边形相交面积最大者）、海拔均值（从 elevation.tif 聚合）、地表覆盖众数（landcover.tif + legend）、terrain（按海拔、坡度起伏、覆盖类型分：平原/丘陵/山地/高原/荒漠/草原/森林/湿地/水体/冰雪/城镇等，规则写进 lenses 说明）、是否有河流。
2. 人口和 GDP 分摊：每个地级单元的人口、GDP 按“格子与该单元多边形相交面积 × 建成区/耕地权重”分到格子（权重规则写清楚，建议建成区权重高，荒漠冰雪很低）。地级数据缺的单元：用所在省总量减去已知地级之和得到残差，按同样权重分给缺数据的单元，标 estimated=true、method=province_residual。兵团城市、海南省直辖县同理。台湾省、香港、澳门用省级数据整体分摊。
3. 设施和奇观：高校、机场、港口、电站（≥300MW，核电和特大水电单独标）、高铁枢纽按坐标落格；坐标是占位点的（coord_is_placeholder / is_province_total）不当作点画，只计入省/市汇总。奇观按 wonder_rules.md 选出（世界遗产、5A 按规则排名、国家公园、双一流高校按学科数前列、超级工程），每个奇观带 type、rule、rank、来源链接、approx 标记。
4. cities.json：全部地级单元（含缺数据的，标缺），字段包括人口、GDP、人均 GDP、三产占比、特色城区（city_specialties.csv）、所属城市群、设施计数、tier 分级、来源 URL。
5. layers.json：省界、国界、南海诸岛小图要素、主要河流（简化到前端能流畅画的点数，记录简化容差）。
6. lenses.json：至少 15 个视角，全部有真实数据支撑；没数据撑不起来的视角删掉或换掉，不要留空壳。每个视角写一句话说明和口径（年份、来源）。
7. sources.json：从 data/sources/*.md 汇总，按领域分组，每条含名称、URL、年份、口径、许可说明。
8. 输出体积：grid.json 尽量压缩（短字段名或列式数组都可以，前端 data.js 相应适配），目标 < 6MB。
质量门槛（脚本里写断言，跑完打印报告并存到 data/grid_report.md）：
- 全国（31 省区市）GDP 格子合计与 provinces.csv 31 省之和误差 < 1%；人口同样 < 1%；每个省的格子合计与省数据误差 < 1%（台港澳单独报告）。
- 所有陆地格都有 terrain 和 prov；列出没有 pref 的格子数。
- 河流名不含：湄公河、布拉马普特拉、印度河、恒河、萨尔温江、伊洛瓦底江这类境外河名（国内段），不含繁体字。
- web/ 下不出现 .tif 文件。
跑完用 ${PY} scripts/build_grid.py 重跑一次确认可复现。
返回：生成的文件和体积、门槛报告的关键数字、估算了哪些单元、遇到的问题。`

const GRID_SCHEMA = {
  type: 'object',
  properties: {
    files: { type: 'array', items: { type: 'string' } },
    gate_report: { type: 'array', items: { type: 'string' } },
    estimated_units: { type: 'array', items: { type: 'string' } },
    problems_hit: { type: 'array', items: { type: 'string' } },
    contract_changes: { type: 'array', items: { type: 'string' } },
  },
  required: ['files', 'gate_report', 'problems_hit'],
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

phase('Grid')
const grid = await agent(GRID_TASK, { label: 'grid:build', phase: 'Grid', schema: GRID_SCHEMA })

phase('Verify grid')
const VERIFY_GRID = `${CTX}
你是独立核验员，任务是找出网格化结果的问题，默认怀疑。另一个代理刚写完 scripts/build_grid.py 并生成了 web/data/*.json，它自报的结果：
${JSON.stringify(grid, null, 1)}
不要相信自报，自己重新算：
1. 用自己写的小脚本（放 scripts/_verify_grid.py）读 web/data/grid.json，独立重算全国和每个省的人口、GDP 格子合计，对比 data/clean/econ/provinces.csv，误差 >1% 的列出来。
2. 随机抽 8 个地级市（至少含 1 个直辖市、1 个省直辖县、1 个兵团城市、1 个缺数据城市、香港），核对 cities.json 的数字和 prefectures.csv 一致，格子合计和城市数据一致，估算标记正确。
3. 合规：确认藏南、阿克赛钦、台湾岛、海南岛、南海诸岛范围内都有格子或小图要素，归属省正确（藏南归西藏，阿克赛钦归新疆，台湾归台湾省）；layers.json 里有国界和南海断续线；河流名字检查境外名和繁体；全仓 web/ 下无 .tif；全部 JSON 里没有宗教、民族字段；web 文案里没有把“中国”当地名用。
4. 抽 5 个格子，用原始 elevation.tif 和 landcover.tif 独立算该格海拔均值和众数，对比 grid.json；看 terrain 分类合理（珠峰附近应是冰雪或高山，四川盆地应是平原或丘陵，塔克拉玛干应是荒漠）。
5. 抽 5 个奇观、5 个设施，坐标落格正确，奇观排名符合 wonder_rules.md。
6. lenses.json 每个视角在数据里真的有值（非空比例），列出非空率 < 50% 的视角。
7. 体积和可复现：grid.json 体积；重跑 build_grid.py 结果一致（比 md5 或关键数字）。
必须修的才放 must_fix（会导致显示错数、合规问题、视角空壳、门槛不过）。`

const v1 = await agent(VERIFY_GRID, { label: 'grid:verify', phase: 'Verify grid', schema: VERIFY_SCHEMA })

let gfix = null
if (v1 && v1.must_fix && v1.must_fix.length) {
  phase('Fix grid')
  gfix = await agent(`${CTX}
网格化结果被独立核验员判了以下必须修的问题，逐条修掉（改脚本再重新生成，不手改导出物），修完重跑核验员的 scripts/_verify_grid.py 和 build_grid.py 自带的门槛：
${JSON.stringify(v1.must_fix, null, 1)}
可选改进（时间允许就做）：
${JSON.stringify(v1.nice_to_have || [], null, 1)}`, { label: 'grid:fix', phase: 'Fix grid', schema: FIX_SCHEMA })
}

phase('Integrate')
const INTEGRATE = `${CTX}
任务：让 web/ 前端外壳跑在真实数据上，达到可录屏发布的质量。
网格数据已由 scripts/build_grid.py 生成并通过核验（自报：${JSON.stringify(grid && grid.contract_changes || [])}；修复：${JSON.stringify(gfix || {})}）。
要做：
1. 适配 web/js/data.js 等，读取真实数据（含新字段、压缩格式）。去掉“演示假数据”横幅，换成页脚一行数据口径说明（年份、“部分数据为估算，详见来源”）。
2. 所有视角在真数据下逐个检查：色阶分档合理（长尾用对数或分位数分档），图例写清含义和单位，缺数据格显示灰色并在图例标“缺”，估算值在悬停浮层里标“估算”。
3. 城市面板、顾问、探索器、奇观面板、搜索都换成真实数据后逐项过一遍；顾问只陈述数据事实，不做预测，不出现“必然/一定/颠覆”这类词。核电、特大水电、三峡等要在能源视角和图例里单独标出。
4. 来源弹窗读真实 sources.json，致谢 CIAT（SRTM）、DataV、GLAD、Natural Earth、国家统计局等。加一句地图说明：边界数据来自 DataV.GeoAtlas，仅用于数据可视化示意。
5. 性能：真数据下拖动缩放流畅，首屏加载时间记录下来（本地）。
6. 用 Playwright 浏览器（python3 -m http.server 8000 在 web/ 目录启动，关缓存测试）在 375×812、1366×768、1920×1080 三档逐项自测：无横向溢出、南海诸岛小图任何状态都可见、控制台 0 报错。截图存到 ${ROOT}/out/screenshots/（目录不存在就建），文件名带宽度和功能。测完关掉服务器和浏览器。
返回：改了哪些文件、自测结果（含帧时间、加载时间）、截图清单、遗留问题。`

const INTEG_SCHEMA = {
  type: 'object',
  properties: {
    files_changed: { type: 'array', items: { type: 'string' } },
    selftest: { type: 'array', items: { type: 'string' } },
    screenshots: { type: 'array', items: { type: 'string' } },
    problems_hit: { type: 'array', items: { type: 'string' } },
    not_done: { type: 'array', items: { type: 'string' } },
  },
  required: ['files_changed', 'selftest', 'problems_hit', 'not_done'],
}
const integ = await agent(INTEGRATE, { label: 'web:integrate', phase: 'Integrate', schema: INTEG_SCHEMA })

phase('Accept')
const ACCEPT = `${CTX}
你是独立验收员，以“要把这个页面录屏发公众号”的标准挑毛病，默认怀疑。集成代理自报：
${JSON.stringify(integ, null, 1)}
自己在 web/ 目录起 python3 -m http.server 8001（关缓存），用 Playwright 逐项检查，截图存 ${ROOT}/out/screenshots/accept_*.png：
1. 三档宽度 375×812、1366×768、1920×1080，外加 800×900：无横向溢出（scrollWidth == clientWidth）、无文字截断重叠、南海诸岛小图可见（打开面板、抽屉、弹窗时都检查）。
2. 每个视角切一遍：图例和地图颜色对得上，没有整张地图一个色或全灰的空壳视角；抽 3 个视角在地图上悬停 3 个格子，浮层数字和 grid.json 一致。
3. 搜索“深圳”“景德镇”“香港”“石河子”“三沙”打开城市面板，数字和 cities.json 一致，缺数据显示“缺”不显示 0 或 NaN 或 undefined。
4. 奇观列表筛选和飞到位置正常；探索器表格排序、散点图联动、对数轴切换正常；顾问文字没有预测性、绝对化表述。
5. 页面全部文案：没有“中国”作为地名、没有方头引号「」、没有商业游戏名称；来源弹窗完整。
6. 控制台 0 报错，网络无 404。
7. 地图合规目视：台湾、藏南、阿克赛钦、南海诸岛都在，省界没有明显缺口或错位。
测完关服务器和浏览器。必须修的才放 must_fix。`
const acc = await agent(ACCEPT, { label: 'web:accept', phase: 'Accept', schema: VERIFY_SCHEMA })

let polish = null
if (acc && acc.must_fix && acc.must_fix.length) {
  phase('Polish')
  polish = await agent(`${CTX}
独立验收员对真数据前端提出以下必须修的问题，逐条修掉，修完在 375×812、1366×768、1920×1080 用 Playwright（http.server 8002，关缓存）复测对应项，截图存 ${ROOT}/out/screenshots/fix_*.png，测完关服务器和浏览器：
${JSON.stringify(acc.must_fix, null, 1)}
可选改进：
${JSON.stringify(acc.nice_to_have || [], null, 1)}`, { label: 'web:polish', phase: 'Polish', schema: FIX_SCHEMA })
}

return { grid, verify: v1, gfix, integ, accept: acc, polish }
