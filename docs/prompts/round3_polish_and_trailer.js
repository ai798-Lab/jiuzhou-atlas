// 九州图鉴第 3 轮多代理编排脚本（Claude Code Workflow 原文，已脱敏：本机路径换成 /path/to/jiuzhou-atlas）。
// 这是给 Claude Code 的编排脚本，不是项目运行代码；各轮做了什么见 docs/提示词摘要.md。
export const meta = {
  name: 'china-civ-polish-trailer',
  description: 'Give the real-data map a strategy-game feel and fix acceptance nits, build a 30s trailer in parallel, then run final independent acceptance and fixes',
  phases: [
    { title: 'Build', detail: 'game-feel polish ∥ trailer' },
    { title: 'Accept' },
    { title: 'Fix' },
  ],
}

const ROOT = '/path/to/jiuzhou-atlas'
const SHOTS = ROOT + '/out/screenshots'
const CTX = `
项目：${ROOT}，作品“九州图鉴”：把国内公开统计数据铺进一张策略游戏风格的 25km 六边形地图。web/ 是 vanilla JS + Canvas 前端，已跑在真实数据上（web/data/*.json 由 scripts/build_grid.py 生成，数据层已核验，不要改数据文件和 scripts/ 下的数据脚本；需要改数据先在返回里说明）。web/README.md 是数据约定。
硬规则：不用任何商业游戏的名称、素材、字体、图标或界面布局（不出现 Civilization/文明 等字样，不仿它的 UI）；全部原创几何绘制或系统字体。文案用“国内”，不把“中国”当地名（专名除外）；不用方头引号；顾问和文案不做预测、不用“必然/一定/颠覆”。南海诸岛小图任何状态都必须可见且不被遮挡；国界、台湾、藏南、阿克赛钦、南海断续线不能被装饰遮挡或改形。颜色只用于数据含义和地形，不加装饰性彩条。
浏览器测试用 Playwright，在各自指定端口起 http.server（关缓存），测完关服务器和浏览器。截图存 ${SHOTS}/，文件名前缀按任务区分。`

const POLISH = `${CTX}
任务 A：给地图补“策略游戏”的质感，同时清掉上一轮验收留下的可选问题。你只改 web/index.html、web/css/、web/js/（不要碰 web/trailer/，那是另一个代理的目录）。
1. 游戏质感（重点，录屏要好看）：
   - 地形视角：每种地形的六边形有程序绘制的纹理或小符号（山地画山峰剪影、丘陵画缓丘、森林画树冠点阵、荒漠画沙纹、草原画草丛短线、水体有波纹、冰雪高光、城镇画屋顶块），缩放到中高倍时出现，低倍保持干净；格子边缘有轻微内阴影或描边，产生“棋盘格”立体感。海洋用深色加细浅网格。
   - 城市：按 tier 画原创的城市徽记（几何城墙/塔楼轮廓，大小分级），中高倍显示带底板的城市名牌，名牌上显示人口或 GDP 小数字（随当前视角切换显示 GDP 金币或人口）。GDP 视角里用原创的金币符号表示金额。
   - 特色城区：在所在城市周边的格子画对应的城区小图标（电子城、汽车城、瓷都、港口等，按 district_type 分类画几何图标），悬停能看到名字和依据。
   - 奇观：星形图标升级为带光晕的原创奇观徽章，按类型（世界遗产、5A、国家公园、名校、超级工程）区分形状。
   - 顶部增加一条“国情资源栏”：总人口、GDP、城市数、奇观数等真实汇总数字（从数据算，不手写），点击可切到对应视角。
   - 视角切换时颜色做 200ms 左右的过渡。
   - 全部保持流畅：中位帧渲染时间不超过上一轮（1920 档约 0.6ms 中位、p95 < 12ms），先离屏缓存，图标按缩放分级。
2. 清掉可选问题：城市群图例被截断且颜色相近（换成可区分的分类色并允许滚动/换行）；探索器里港澳列名、一二产占比空表处理；香港第一产业显示“0%”改为“<0.05%”或按数据说明；景德镇数据说明露出内部处理记录（只展示面向读者的说明）；来源栏目名带“人口民族”的改名；375 首屏留白；800 宽图例压住云南广西（图例可折叠，窄屏默认折叠）；页脚被截断；长三角城市名被避让后丢失（调避让优先级和字号，按 tier 优先）；省名太淡；陆地国界外侧也画了海色光晕（只在海岸一侧画）；0 格图例分档；地形视角的“城镇”口径说明（GLAD 建成区含农村居民点）。
3. 按《网页与研究台》约定：图表悬停浮层完整、图例逐项写含义；宽度跟随容器。
4. 自测：端口 8100，375×812、800×900、1366×768、1920×1080 四档，每个视角、城市面板、奇观、顾问、探索器、来源弹窗；无横向溢出、控制台 0 报错、南海小图可见；记录帧时间。截图前缀 polish_。
返回：改动文件、自测数字、截图清单、遗留。`

const TRAILER = `${CTX}
任务 B：做一支约 30 秒的预告片。你只在 web/trailer/ 目录下新建文件（可以 import ../js/ 下的模块和读 ../data/，但不要修改 web/ 下其他任何文件；如果复用渲染需要改公共模块，就在 trailer 目录里写自己的渲染代码）。
内容：用真实数据做的地图动画，节奏参考电影预告：
- 0–4s 黑场，标题“九州图鉴”逐字出现，副标题“把国内公开统计数据铺进一张策略游戏地图”。
- 4–10s 地形视角下镜头从全国缓慢推进到青藏高原再拉到长三角，地形纹理清晰。
- 10–16s 切人口密度、GDP、人均 GDP 三个视角，每个视角配一行大字真实数字（从数据算，比如“14.03 亿人”“139.4 万亿元”，以数据为准）。
- 16–22s 奇观逐个点亮（世界遗产、国家公园、超级工程各取 2-3 个），配名字。
- 22–27s 镜头扫过几个特色城区城市（深圳、景德镇等，按数据选），弹出城市名牌和特色称号。
- 27–30s 回到全国视图，字幕“20,997 个格子 · 来源 N 个公开数据集 · 用 Claude Code 做的”（数字从数据算），收在标题。
- 南海诸岛小图全程可见（或者在出现全国视图时必须可见）。字体用系统字体，文字最小 36px（1080p 下），字留在画面安全区内。无配乐。
做法：web/trailer/index.html + trailer.js，用 requestAnimationFrame 按时间轴驱动，可用 ?t=秒 跳到任意时刻、?export=1 时隐藏控件。画面 1920×1080。
导出：用 Playwright 有界面或 headless 录制视频（recordVideo 1920×1080），再用 ffmpeg（若本机有）转成 H.264 mp4，存 ${ROOT}/out/trailer/jiuzhou_trailer_30s.mp4，另存 6 张关键帧 PNG 到同目录。没有 ffmpeg 就保留 webm 并说明。端口 8200。
自检：逐秒抽帧看画面，没有空白帧、文字溢出、数字和数据不符。
返回：文件、视频时长和体积、关键帧清单、所用数字及其来源字段、遗留。`

const BUILD_SCHEMA = {
  type: 'object',
  properties: {
    files_changed: { type: 'array', items: { type: 'string' } },
    selftest: { type: 'array', items: { type: 'string' } },
    outputs: { type: 'array', items: { type: 'string' } },
    problems_hit: { type: 'array', items: { type: 'string' } },
    not_done: { type: 'array', items: { type: 'string' } },
  },
  required: ['files_changed', 'selftest', 'problems_hit', 'not_done'],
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
  properties: { fixed: { type: 'array', items: { type: 'string' } }, not_fixed: { type: 'array', items: { type: 'string' } } },
  required: ['fixed', 'not_fixed'],
}

phase('Build')
const [polish, trailer] = await parallel([
  () => agent(POLISH, { label: 'web:game-feel', phase: 'Build', schema: BUILD_SCHEMA }),
  () => agent(TRAILER, { label: 'trailer', phase: 'Build', schema: BUILD_SCHEMA }),
])

phase('Accept')
const ACCEPT = `${CTX}
你是独立终验员，标准是“明天要录屏发公众号、并放 30 秒预告片”，默认怀疑，亲眼看截图。
两个代理的自报：
主页面打磨：${JSON.stringify(polish, null, 1)}
预告片：${JSON.stringify(trailer, null, 1)}
端口 8300 起服务（关缓存），检查：
1. 主页面在 375×812、800×900、1366×768、1920×1080 下逐项看：每个视角、城市面板（深圳、景德镇、香港、邢台、三沙）、奇观、顾问、探索器、来源弹窗、资源栏。无横向溢出、文字不重叠不截断、控制台 0 报错、网络 0 个 404。
2. 浏览器缩放 80%、100%、125%（用 CDP Emulation.setDeviceMetricsOverride 改 deviceScaleFactor 或 page zoom 模拟），以及进入和退出全屏（document.documentElement.requestFullscreen），检查地图画布和容器对齐、无越界、南海小图可见。
3. 游戏质感是否真的达成：中高倍下地形纹理、城市徽记、名牌、特色城区图标、奇观徽章都看得到且不乱；低倍全国图不糊成一片；性能：拖动缩放帧时间（中位、p95）。
4. 合规目视：国界、台湾、藏南、阿克赛钦、南海断续线和小图没有被装饰或标签遮挡；没有商业游戏名称或仿制元素；文案无“中国”地名用法、无方头引号、无绝对化词。
5. 预告片：打开 mp4（或 webm），用 ffprobe 看时长和分辨率，每 2 秒抽一帧亲眼看：无空白帧、文字最小约 36px、不出安全区、数字和 web/data 一致、南海小图在全国画面中可见。
截图前缀 final_。必须修的才放 must_fix，写清文件和修法。测完关服务器和浏览器。`
const acc = await agent(ACCEPT, { label: 'final:accept', phase: 'Accept', schema: VERIFY_SCHEMA })

let fix = null
if (acc && acc.must_fix && acc.must_fix.length) {
  phase('Fix')
  fix = await agent(`${CTX}
终验员提出以下必须修的问题，逐条修掉。改主页面只动 web/index.html、web/css、web/js；改预告片动 web/trailer/ 并重新导出视频到 ${ROOT}/out/trailer/。修完在对应宽度（端口 8400，关缓存）复测，截图前缀 final_fix_，测完关服务器和浏览器：
${JSON.stringify(acc.must_fix, null, 1)}
可选改进（不影响稳定再做）：
${JSON.stringify(acc.nice_to_have || [], null, 1)}`, { label: 'final:fix', phase: 'Fix', schema: FIX_SCHEMA })
}

return { polish, trailer, accept: acc, fix }
