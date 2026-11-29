// 九州图鉴第 4 轮多代理编排脚本（Claude Code Workflow 原文，已脱敏：本机路径换成 /path/to/jiuzhou-atlas）。
// 这是给 Claude Code 的编排脚本，不是项目运行代码；各轮做了什么见 docs/提示词摘要.md。
export const meta = {
  name: 'china-civ-trailer-v2',
  description: 'Rebuild the trailer with the new game-feel glyphs and fix remaining main-page nits, then verify both',
  phases: [ { title: 'Build' }, { title: 'Verify' }, { title: 'Fix' } ],
}
const ROOT = '/path/to/jiuzhou-atlas'
const OUT = ROOT + '/out'
const CTX = `
项目：${ROOT}，作品“九州图鉴”（国内公开统计数据铺成的 25km 六边形策略游戏风格地图）。web/ 是 vanilla JS + Canvas 前端，web/js/glyphs.js 有原创城市徽记、奇观徽章、特色城区徽标、金币符号；web/js/map.js 有地形纹理和带金币的城市名牌。web/trailer/ 是 30 秒预告片（trailer.js 按时间轴驱动，check.py 逐帧检查，export.py 逐帧截图 + ffmpeg 导出）。
硬规则：不用商业游戏名称、素材或仿制 UI；不把“中国”当地名（专名除外）；不用方头引号；不做预测、不用绝对化词。南海诸岛小图在全国画面必须可见；台湾任何时刻不得被小图或文字遮挡（check.py 已有 taiwanUnderInset 检查，必须保持 0）；国界、藏南、阿克赛钦、南海断续线不被装饰遮挡。文字在 1080p 下最小 36px、留在 5% 安全区内。数字一律从 web/data 算，不手写。
测试用 Playwright + http.server（关缓存），测完关服务器和浏览器。`

const TRAILER = `${CTX}
任务 A：预告片 v2。只改 web/trailer/ 下的文件（可以 import ../js/glyphs.js、../js/config.js 等只读复用；如果主页面某个绘制函数需要导出才能复用，就把那段逻辑复制到 trailer 目录，不改 web/js）。
现在的问题：预告片只有着色格子和小点，没用上主页面的游戏质感，说服力弱。改成：
- 地形段：推近时显示地形纹理（山峰、树冠、沙纹、波纹）和格子立体描边，和主页面高倍效果一致。
- 数字段：GDP 段推近长三角或珠三角，城市名牌带金币和 GDP 数字逐个弹出（数字来自 cities.json），再拉远出大字合计。
- 奇观段：用 glyphs.js 的奇观徽章（按类型区分形状、带光晕），逐个点亮。
- 特色城区段：城市徽记 + 名牌 + 特色城区徽标，称号来自 cities.json。
- 字幕加半透明底板保证对比度。结尾数字的口径注明“31 个省级行政区公报合计”（或改用 34 个单元合计并注明，和主页面资源栏一致，二选一并在返回里说明）。
- 保持 30 秒、1920×1080、30fps、无音轨；台湾遮挡检查 0 命中。
跑 check.py（0.1 秒步长）通过后，export.py 重新导出到 ${OUT}/预告片/jiuzhou_trailer_30s.mp4（覆盖前先把旧版改名为 jiuzhou_trailer_30s_v1.mp4 保留），关键帧 PNG 同目录（v2 前缀）。端口 8500。
返回：文件、时长体积、关键帧、所用数字及来源字段、遗留。`

const MAIN = `${CTX}
任务 B：主页面收尾。只改 web/index.html、web/css/、web/js/（不改 web/trailer/、不改 web/data/ 和 scripts/）。
1. 渤海中央中倍下是没有格子的黑洞：在渲染层把渤海（以及其他被近海格包围但没有格子的内海空洞）铺成近海色或画波纹，让画面完整；不要改任何边界线。
2. 香港面板来源里出现原表脚注符号、网页代码这类内部整理记录：在 util.js 的 readerNote/cleanSource 里补过滤规则，扫一遍全部 34 个省级单元和 370 个城市面板，确保不露出 脚注符号、网页代码、记0、mirror 之类内部标记。
3. 375 宽首屏缩放按钮压在东北边界；800 宽面板打开时缩放按钮压黑龙江吉林：调整位置（不压国界）。375 副标题末尾省略号：允许换行或缩短显示。
4. 800 宽探索器“香港特别行…”“所在省级…”、奇观面板长名截断：允许换行或悬停显示全名。探索器地区列长自治州名、数值列长指标名截断：同样处理。
5. 顾问数字格式统一（百分比统一保留 1 位小数，整数加千分位）。
6. 华北名牌显示人口“缺”的城市（邢台、衡水、菏泽、临沂等）：名牌上不显示“缺”字，改为只显示城市名（面板里照样写“缺”和估算说明）。
7. 页面某处（来源弹窗“本页方法”或资源栏 ⓘ）加一句：资源栏是 34 个省级单元合计，其他处出现的 31 省合计口径不含台湾省、香港、澳门。
自测：端口 8600，375×812、800×900、1366×768、1920×1080 四档，涉及项截图前缀 v4main_ 存 ${OUT}/截图/；控制台 0 报错、0 横向溢出、南海小图和台湾可见。
返回：改动文件、自测结果、截图、遗留。`

const BUILD = { type: 'object', properties: { files_changed: { type: 'array', items: { type: 'string' } }, selftest: { type: 'array', items: { type: 'string' } }, outputs: { type: 'array', items: { type: 'string' } }, not_done: { type: 'array', items: { type: 'string' } } }, required: ['files_changed', 'selftest', 'not_done'] }
const VERIFY = { type: 'object', properties: { passed: { type: 'boolean' }, checks: { type: 'array', items: { type: 'object', properties: { check: { type: 'string' }, result: { type: 'string' }, ok: { type: 'boolean' } }, required: ['check', 'result', 'ok'] } }, must_fix: { type: 'array', items: { type: 'string' } }, nice_to_have: { type: 'array', items: { type: 'string' } } }, required: ['passed', 'checks', 'must_fix'] }
const FIX = { type: 'object', properties: { fixed: { type: 'array', items: { type: 'string' } }, not_fixed: { type: 'array', items: { type: 'string' } } }, required: ['fixed', 'not_fixed'] }

phase('Build')
const [tr, mp] = await parallel([
  () => agent(TRAILER, { label: 'trailer:v2', phase: 'Build', schema: BUILD }),
  () => agent(MAIN, { label: 'web:final-nits', phase: 'Build', schema: BUILD }),
])

phase('Verify')
const acc = await agent(`${CTX}
你是独立终验员，默认怀疑，亲眼看帧和截图。两个代理自报：
预告片 v2：${JSON.stringify(tr, null, 1)}
主页面：${JSON.stringify(mp, null, 1)}
检查：
1. 预告片：ffprobe 时长、分辨率、帧率；每 1 秒抽一帧逐张看（拼成总览图存 ${OUT}/截图/v4verify_trailer_总览.png），确认游戏质感（纹理、徽记、金币名牌、奇观徽章）确实出现，无空白帧、文字可读、不出安全区、台湾不被遮挡、全国画面有南海小图；数字用 Python 从 web/data 独立复算比对。
2. 主页面：端口 8700 起服务，四档宽度检查任务 B 的 7 项是否真的修好；渤海不再是黑洞；随机打开 20 个城市面板和全部 34 个省级面板，扫文本中的内部标记（脚注符号、网页代码、mirror、记0、search_snippet、WebFetch、抽取）；控制台 0 报错、0 溢出。
3. 全仓 web/ 文案：方头引号、Civilization、文明、必然、一定、颠覆 0 命中；“中国”只在专名。
截图前缀 v4verify_。必须修的才放 must_fix，写清文件和修法。测完关服务器和浏览器。`, { label: 'verify', phase: 'Verify', schema: VERIFY })

let fix = null
if (acc && acc.must_fix && acc.must_fix.length) {
  phase('Fix')
  fix = await agent(`${CTX}
终验员的必修项，逐条修掉；动预告片要重新跑 check.py 并重新导出 mp4；动主页面只改 web/index.html、css、js。复测（端口 8800）后截图前缀 v4fix_ 存 ${OUT}/截图/，测完关服务器和浏览器：
${JSON.stringify(acc.must_fix, null, 1)}`, { label: 'fix', phase: 'Fix', schema: FIX })
}
return { trailer: tr, main: mp, verify: acc, fix }
