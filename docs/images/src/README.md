# README 图片排版源

| 文件 | 尺寸 | 用途 |
|---|---|---|
| `hero.html` → `../hero.jpg` | 1600×800 | README 首图 |
| `social-preview.html` → `../social-preview.jpg` | 1280×640，小于 1MB | GitHub 仓库 Settings 里的分享预览图 |
| `../gallery/*.jpg` | 1600×900 | 网页真实截图（Chrome 无头模式，关闭声音） |

两个 HTML 直接引用 `web/assets/` 里的主视觉和字体，以及 `../gallery/` 的截图。修改后用 Chrome 打开对应 HTML，窗口设成表格里的尺寸，截图导出为 JPEG（质量 84 左右），再核对文字和裁切。

主视觉 `kv_2560.jpg` 自带“九州图鉴”标题字，排版时不要再叠一层标题图。
