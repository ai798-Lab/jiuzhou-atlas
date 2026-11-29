# 参与共建

欢迎挑错、加视角、做二创。English summary at the bottom.

## 先跑起来

```bash
cd web && python3 -m http.server 8000
```

打开 http://localhost:8000 。网页没有构建步骤，改完刷新就能看。

## 几种常见的贡献

| 想做的事 | 从哪里改 | 要附上什么 |
|---|---|---|
| 修一个错的数字 | `data/clean/` 对应表格，再重新生成 `web/data/`；只改网页数据时直接改 `web/data/` 并说明原因 | 官方来源链接和年份 |
| 加一个视角 | `docs/数据契约.md` 讲了数据格式，视角配置在 `web/data/lenses.json` 和 `web/js/lenses.js` | 数据来源登记（写进 `data/sources/`） |
| 改界面或玩法 | `web/js/`、`web/css/` | 改动前后的截图 |
| 重新生成数据 | `scripts/build_grid.py`，核验用 `scripts/_verify_grid.py` | 核验结果 |

## 提 PR 之前

1. 本地打开过网页，控制台没有报错，桌面和手机宽度都看过。
2. 改了数据就附来源；口径、年份和原来不一样的，写清楚差在哪。
3. 不提交原始大文件（边界、高程、地表覆盖等原始数据约 4.2GB，脚本会自己下载）、密钥和个人信息。
4. 守地图规矩：南海诸岛小图常驻，台湾省、香港、澳门作为省级单元。全国图公开发布要用带审图号的底图，见 README 的“关于地图”。

## 反馈渠道

- 数据有误、网页问题、想法与二创：在 [Issues](https://github.com/ai798-Lab/jiuzhou-atlas/issues/new/choose) 选对应模板。
- 网页底部也有“反馈问题 · 参与共建”入口。

---

## English summary

Run `cd web && python3 -m http.server 8000` and open http://localhost:8000; there is no build step. Data fixes need an official source link and year. New lenses follow `docs/数据契约.md` and should register their source in `data/sources/`. Before opening a pull request, check the page in desktop and mobile widths with no console errors, don't commit raw datasets, secrets or personal data, and keep the map rules above (South China Sea inset always shown; Taiwan Province, Hong Kong and Macao as provincial-level units). Use the issue forms for data errors, web bugs and ideas.
