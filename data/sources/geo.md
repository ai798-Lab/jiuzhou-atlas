# geo 领域来源登记（地理底图：边界 + 地形 + 地表覆盖 + 水系）

登记日期：2026-11-28（同日按核验意见修订）。下载环境说明：本机网络大多数时间无法直连 NOAA / Natural Earth 官网 / USGS / GitHub / Zenodo / ESA 等境外站点（TLS 握手被断开），因此高程与地表覆盖改用可访问的公开镜像（Google Cloud Storage 上由数据发布方自己维护的公开桶、清华 conda-forge 镜像）。

| 名称 | 发布机构 | URL | 数据年份 | 口径/单位 | 下载文件名与大小 | 许可或使用说明 | 备注 |
|---|---|---|---|---|---|---|---|
| DataV.GeoAtlas 行政区划边界 areas_v3（全国 + 34 个省级 _full） | 阿里云 DataV（数据来自高德开放平台） | https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json 、 100000.json 、 {省adcode}_full.json 、 {省adcode}.json | 抓取于 2026-11-28；DataV 未标注数据版本年份 | GeoJSON 面；adcode 为 6 位行政区划代码；坐标按 DataV 文档为 GCJ-02（未做转换，相对 WGS84 偏移约数百米） | data/raw/geo/datav_areas_v3/ 共 69 个 json，合计 5.8MB（100000_full.json 582,522 B；100000.json 162,746 B） | DataV 帮助中心说明：数据来自高德开放平台，仅供学习和交流使用，版权问题向高德开放平台确认。审图号：DataV 页面未标注；数据来源方高德地图资质页的“地图审图号”为 GS(2024)1158号。注意：该号属于高德地图产品本身，DataV 边界数据没有自己的审图号，网页上不能把 GS(2024)1158号当作本图的审图号。公开发布含国界的国内地图前，需确认是否改用自然资源部标准地图服务（bzdt.ch.mnr.gov.cn）底图并标注其审图号，或按《地图管理条例》送审/补充相应声明 | 含台湾省（710000，DataV 无下级划分）、香港（18 区）、澳门（8 堂区）；全国 _full 文件含 adcode=100000_JD 的南海十段线要素。数据截止时点：抓取于 2026-11-28，但 DataV 未更新到最新区划，新疆兵团新星市（2021 年设）、白杨市（2023 年设）均缺失，prefectures 以 DataV 现状为准。坐标为 GCJ-02 未转 WGS84，与高程、地表覆盖栅格（WGS84）有约数百米偏移；对 25km 六边形聚合可忽略，做精细叠加前须先转换 |
| CGIAR-CSI SRTM 90m DEM v4.1 | CGIAR-CSI / CIAT（源自 USGS/NASA SRTM） | 镜像：https://storage.googleapis.com/earthengine-public/srtm90v4/srtm_XX_YY.zip （Google Earth Engine 公开桶）；官方站 http://srtm.csi.cgiar.org | 原始观测 2000 年，v4.1 发布 2008 | 3 弧秒（约 90m）int16，单位米（EGM96 大地水准面高），WGS84；海洋与无覆盖为 -32768 | data/raw/geo/srtm90v4_cgiar/ 142 个 5°×5° zip（经度 73~136、纬度 3~54 范围内全部存在的瓦片），合计 3,296.8MB，单个最大 53.1MB | 包内 readme：可免费用于非商业用途；未经 CIAT 书面许可禁止商业使用、转售或再分发原始数据；使用时须致谢 CIAT。发布规则：ai798 Lab 的公众号和会员内容可能被认定为商业用途，因此 elevation.tif 只作内部计算用，不公开、不随网页或会员包分发；网页只发布 25km 六边形聚合后的统计值，并在页面致谢 CIAT（“Elevation: CGIAR-CSI SRTM 90m v4.1, courtesy of CIAT”）。NOAA 可稳定访问时应换成 ETOPO 2022（公共领域），见下一行 | 仅陆地；海洋无测深（ETOPO 2022 因 NOAA 站点不可达未能下载） |
| NOAA ETOPO 2022 v1 全球地形（60 弧秒 surface，计划替换 SRTM，未完成） | NOAA NCEI | https://www.ngdc.noaa.gov/thredds/dodsC/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc （THREDDS OPeNDAP 子集） | 2022 | 60 弧秒 float32，米（EGM2008 高程，含海底地形），WGS84，格心配准 | data/raw/geo/etopo2022_60s_opendap_subset/ 已下 185/306 个行块（每块 10 行×3780 列，181,794 B），合计约 33MB，只覆盖 3N~33.83N；33.83N~54N 未下完 | 美国政府作品，公共领域；引用 NOAA NCEI 2022, doi:10.25921/fd45-gt74 | 2026-11-28 21:08~21:30 NOAA 一度可连，整文件（478MB）直下只有约 5KB/s 后断开，改按行块分段取子集；21:30 后 TLS 握手再次被断开，等待 25 分钟未恢复。网络恢复后跑 scripts/geo_fetch_etopo.py（已下的块自动跳过）补齐，再跑 scripts/geo_build_elevation_etopo.py 生成 elevation.tif 即可替换 |
| GLAD Global Land Cover and Land Use Change 2000-2020 v2（取 2020 年图） | 马里兰大学 GLAD 实验室（Potapov et al., 2022, Frontiers in Remote Sensing） | https://storage.googleapis.com/earthenginepartners-hansen/GLCLU2000-2020/v2/2020/{tile}.tif ；说明页 https://glad.umd.edu/dataset/GLCLU2000-2020 ；图例 legend.xlsx 同目录 | 2020 | 30m uint8 分类码（0-48 陆地短植被/树高，100-148 湿地，200-207 水体，241 冰雪，244 耕地，250 建成区，254 海洋，255 无数据） | 原始瓦片每个约 665MB（超过 500MB 上限，未整体下载）。用 HTTP Range 只读取每第 40 行、每第 40 列的像元，存为 data/raw/geo/glad_glclu2020_v2_sampled/{tile}_s40.tif，共 41 个采样文件，合计约 6MB；范围内另有 1 个瓦片 20N_130E（10-20N、130-140E，全海洋）GLAD 未发布，按海洋填充 | CC BY 4.0；展示时署名 Source: Hansen/UMD/Google/USGS/NASA，引用 Potapov et al. 2022 | 不区分草地与灌丛（均为 short vegetation），见 landcover_legend.json |
| Natural Earth 1:10m Physical：rivers_lake_centerlines、lakes | Natural Earth（NACIS） | 经清华 conda-forge 镜像获取 cartopy_offlinedata 包：https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/conda-forge/noarch/cartopy_offlinedata-0.26.0-pyh5ded981_0.conda ；官方 https://www.naturalearthdata.com | Natural Earth 版本以 cartopy_offlinedata 0.26.0（2026-09 打包）内文件为准 | 河流中心线（线）、湖泊（面），WGS84；字段含 name / name_zh / scalerank | data/raw/geo/conda_cartopy_offlinedata/cartopy_offlinedata-0.26.0-pyh5ded981_0.conda 231,205,145 B；解包到 conda_cartopy_offlinedata_extracted/（648MB，其中 ne_10m_rivers_lake_centerlines.shp 4.2MB、ne_10m_lakes.shp 2.7MB） | Natural Earth 为公共领域（public domain），无需许可；conda 包本身的 GPL-3.0 只针对打包脚本 | 用 DataV 全国外轮廓（外扩 0.02°）裁剪；中文名按国内表述修正，见下文“水系中文名修正” |

## 清洗产出与处理方法

- provinces.geojson：100000_full.json 中 34 个省级单元（去掉十段线要素），属性 adcode / name / level=province / province_type（province、municipality、sar）。
- prefectures.geojson：各省 {adcode}_full.json 的直接下级。直辖市（京津沪渝）、香港、澳门、台湾省按整体各算 1 个单元（unit_type = municipality_whole / sar_whole / taiwan_whole，adcode 用省级代码）。省直辖县级单位（adcode 第 3~4 位为 90，如济源、仙桃、海南各县市、新疆兵团市）保留为独立单元，unit_type = county_level_direct。
- nanhai.geojson：十段线（DataV 100000_JD，DataV 以细长面存储，10 段）+ 南海诸岛岛屿面（从广东、海南省级面中按岛屿质心筛出：纬度 < 17.5，或经度 > 115 且纬度 < 21.5），按东沙 / 西沙 / 中沙 / 南沙分组。分组是按质心经纬度规则自动划的，不是官方逐岛名录；中沙组里质心约 115.40E、13.95N 的小面位置接近中南暗沙，是否属于中沙群岛需人工按民政部标准地名核对（已写入该要素 manual_review 字段）。
- border.geojson：100000.json 全国外轮廓面及其边界线。DataV 不单独区分陆地国界与海岸线，外轮廓线含海岸线。
- elevation.tif：142 个 SRTM 瓦片做 average 重采样到 1/60°（60 弧秒，约 1.85km）网格，范围 73~136E、3~54N，3780×3060，int16，nodata=-32768（海洋 / 无数据）。
- landcover.tif：GLAD 2020 点采样结果拼接到 0.01°（约 1.1km）网格，6300×5100，uint8，nodata=255，按 landcover_legend.json 映射成 9 类（灌丛类为空）。landcover_glad_raw.tif 保存 GLAD 原始值。nodata=255 约占全幅 25%，几乎全在远海（GLAD 远海不发布像元），前端要按海洋渲染，不要当成缺数据。城镇类沿用 GLAD 建成区（built-up）定义，含农村居民点与道路等不透水面，国内陆域占 6.0%，口径大于官方建设用地统计，展示时须说明口径，不得当作官方建设用地数字。
- rivers.geojson / lakes.geojson：Natural Earth 10m 裁到全国外轮廓（外扩 0.02°），附 clipped 标记与等积投影近似长度/面积。保留 Natural Earth 原中文名于 name_zh_ne，修正后的名字写 name_zh，name_zh_status 标记来源（ne / simplified / corrected / named_from_course / unnamed），name_note 写依据。

脚本：scripts/geo_download_datav.py、geo_list_srtm.py、geo_fetch_glad_lc.py、geo_build_boundaries.py、geo_build_elevation.py、geo_build_landcover.py、geo_build_hydro.py；ETOPO 备用：geo_fetch_etopo.py、geo_build_elevation_etopo.py（待数据补齐后使用）。

## 校验结果（2026-11-28 实跑）

- 省级单元 34 个（含台湾省 710000、香港 810000、澳门 820000）；所有几何 is_valid。
- 地级单元 370 个 = 地级 333（地级市/地区/自治州/盟）+ 省直辖县级 30 + 直辖市整体 4 + 港澳整体 2 + 台湾省整体 1；34 个省级单元均有下级记录，adcode 无重复。
- elevation.tif：范围 73~136E、3~54N，1/60°，nodata=-32768（占全幅 34%，基本是海洋）。珠峰附近（86.7~87.1E、27.8~28.2N）最大值 8208m（1.85km 格内平均，真值 8849m 被平均削低）；四川盆地（104~106.5E、29~31N）均值 385m（最小 185、最大 878）；藏北核心区均值 4945m；吐鲁番盆地最低 -156m。
- landcover.tif：国内陆域内各类占比 耕地 12.1%、森林 22.8%、草地(含灌丛) 28.7%、荒漠裸地 26.2%、冰雪 0.6%、水体 2.0%、湿地 1.4%、城镇 6.0%、无数据 0.06%。抽查：北京城区为城镇，塔克拉玛干全为荒漠裸地，大兴安岭以森林为主，青海湖为水体，呼伦贝尔为草地，珠峰附近以冰雪为主。

## 水系中文名修正（2026-11-28，按核验意见，修正表写在 scripts/geo_build_hydro.py，重新生成导出物）

- 境外河名改为国内名：Lancang 湄公河→澜沧江；Dihang 布拉马普特拉河→雅鲁藏布江（藏南段）；Indus 印度河→狮泉河（森格藏布）；Ghaghara 加格拉河→孔雀河（马甲藏布）；Sapt 萨普特河→朋曲；Luhit 卢希特河→察隅河（藏南段）；Da 沱江（越南沱江的中文名）→李仙江；N'Mai 独龙江－恩梅江→独龙江；Manas 玛纳斯河（不丹河名，与新疆玛纳斯河重名）→娘江曲。
- NE 中文名错配：Hailar 额尔古纳河→海拉尔河；Dam 水库→当曲（在囊极巴陇与沱沱河汇合的长江南源）；Yi 伊河→沭河（经莒县，不经临沂）；Huan 洹河→马莲河（环江）；Quan 泉河→沙颍河（经漯河、周口）；Hudi 胡迪河→淮河（洪泽湖段及入江水道）；Rong 榕江→融江；Dan 丹河→丹江（2 段）；Dali 大里溪→大理河；Bogcang 博格卡河→波仓藏布；Di'er Songhua 松花江→第二松花江（3 段）；Erdao 二道河→二道松花江。共 24 条要素改名。
- NE 无名河段按起止点和流经地补名 5 条：西巴霞曲、措勤藏布、噶尔藏布、裕溪河、吴淞江；另 5 条无法可靠判定，name_zh 置空、name_zh_status=unnamed，地图上不标注。
- 删除边界外扩带入的境外河流碎段 4 条：恒河 5.6km、比金河 3.7km、结雅河 6.6km、石勒喀河 3.4km。
- 繁体转简体（OpenCC t2s）：東江、九龍江、圖們江、無定河、呼倫湖、駱馬湖、烏梁素海、阿其克庫勒湖。
- 湖泊：Po Hu 鄱湖→泊湖（安徽宿松、望江，非鄱阳湖重复）；无名湖（约 1009km²，85.6E、30.9N）→扎日南木错；Supung 苏邦水库→水丰水库。其余 63 个无名小湖保持无名（name_zh_status=unnamed）。
- 注意：以上按走向补名/改名的依据写在每条要素的 name_note 里，属于本项目判定，未逐条比对官方水系名录；公开发布前可再抽查。

