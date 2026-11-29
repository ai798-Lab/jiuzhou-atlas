# 九州图鉴

把国内公开统计数据铺进一张策略游戏地图：全国 20,997 个 25 公里六边形格子，21 个视角（地形、人口、GDP、产业、能源、奇观、城市群等），城市面板、9 位顾问、探索器（排行表和散点图），外加一支 30 秒预告片。

**在线体验**：https://ai798-lab.github.io/jiuzhou-atlas/
**预告片**：https://ai798-lab.github.io/jiuzhou-atlas/trailer/

灵感来自卡帕西（Andrej Karpathy）的 USA Civ。这一版由 ai798 Lab 用 Claude Code（Opus 5.5，开多代理编排）做成：从开工到收工 3 小时 51 分钟，4 轮编排共 27 个代理，代码约 1.19 万行。欢迎拿去二创。

## 本地运行

网页是纯静态的，不需要安装任何东西：

```bash
cd web && python3 -m http.server 8000
```

然后打开 http://localhost:8000 。直接双击 `index.html` 打不开，浏览器不允许本地网页读取数据文件。

## 目录

| 目录 | 内容 |
|---|---|
| `web/` | 网页本体（原生 JS + Canvas 2D），`web/data/` 是构建好的格子数据，约 2.3MB |
| `web/trailer/` | 30 秒预告片，`?t=秒数` 跳到指定时间 |
| `scripts/` | 数据下载、清洗、网格化和核验脚本（Python） |
| `data/clean/` | 整理好的经济、设施、奇观表格 |
| `data/sources/` | 每个数据集的来源、年份、口径登记 |
| `data/grid_report.md` | 网格化的 21 道门禁检查结果 |
| `docs/数据契约.md` | 网页读取的数据格式说明，二创换数据时看这个 |

## 重新生成数据

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

边界、高程、地表覆盖等原始数据（约 4.2GB）不放在仓库里，脚本会从原始来源下载。脚本文件名按模块分前缀：`geo_` 地理、`econ_` 人口经济、`facilities_` 设施、`wonders_` 奇观、`grid_` 网格化；入口是 `scripts/build_grid.py`，核验是 `scripts/_verify_grid.py`。脚本都用 `python -I` 运行。

## 数据与许可

- 代码：MIT 许可。
- 数据按各来源的许可使用，详细登记见 `data/sources/`：
  - 人口、GDP：国家统计局及各省市统计公报。
  - 边界：DataV.GeoAtlas（数据来自高德开放平台）。
  - 高程：CGIAR-CSI SRTM，**仅限非商业使用**；网页里只放汇总到格子的数值。
  - 地表覆盖：GLAD；河流湖泊：Natural Earth。
  - 设施、奇观：民航局、交通运输部、教育部、文旅部、UNESCO、企业官网等公开名单。
- 已知缺口：51 个地级市缺常住人口、13 个缺 GDP，城市面板标“缺”，格子里按省内残差估算；121 个 5A 景区落在区县中心。

## 关于地图

本项目的边界只作数据可视化示意，**不是标准地图**，没有审图号。南海诸岛小图常驻，台湾省、香港、澳门作为省级单元。你二创后如果要公开发布全国地图，请改用自然资源部标准地图或天地图等带审图号的底图，并按规定送审。

---

ai798 Lab 出品。
