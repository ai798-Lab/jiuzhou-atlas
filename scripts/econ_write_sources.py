"""生成 data/sources/econ.md 来源登记。用法: python -I econ_write_sources.py <project_root>"""
import sys, os, csv, json, glob
ROOT = sys.argv[1]
C = os.path.join(ROOT, 'data/clean/econ'); RAW = os.path.join(ROOT, 'data/raw/econ')
def sz(p):
    p = os.path.join(ROOT, p)
    return f"{os.path.getsize(p):,} B" if os.path.exists(p) else '—'
H = '| 名称 | 发布机构 | URL | 数据年份 | 口径/单位 | 下载文件名与大小 | 许可或使用说明 | 备注 |\n|---|---|---|---|---|---|---|---|\n'
L = ['# econ 领域来源登记（人口与经济）', '', '生成脚本：scripts/econ_write_sources.py；抓取日期 2026-11-28。全部为政府/统计机构公开发布资料，未使用需登录的数据源。',
     '政府信息公开资料按《政府信息公开条例》公开，可引用并注明出处；港澳为特区政府统计机构公开数据；台湾数据为台湾地区主计总处数据经中华经济研究院转载。', '',
     '## 一、全国与港澳台、基础代码', '', H.rstrip('\n')]
L += [
 f"| 2024年中华人民共和国县以上行政区划代码 | 民政部 | https://www.mca.gov.cn/mzsj/xzqh/2025/202401xzqh.html | 截至2024-12-31 | 6位代码 | mca_xzqh_2024/202401xzqh.html {sz('data/raw/econ/mca_xzqh_2024/202401xzqh.html')} | 政府公开 | 2025版页面返回403，用2024版；地级单元333个 |",
 f"| 中华人民共和国2025年国民经济和社会发展统计公报 | 国家统计局 | https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1962662.html | 2025 | 亿元/万人/元 | nbs_national_bulletin_2025/t20260228_1962662.html {sz('data/raw/econ/nbs_national_bulletin_2025/t20260228_1962662.html')} | 政府公开 | 全国GDP 1401879亿元、年末人口140489万人、美元年均汇率7.1429，用于校验与汇率 |",
 f"| 第七次全国人口普查公报（第六号） | 国家统计局 | https://www.stats.gov.cn/sj/tjgb/rkpcgb/qgrkpcgb/202302/t20230206_1902006.html | 2020 | 每十万人大学（大专及以上）文化程度人数 | nbs_census7_bulletin6/t20230206_1902006.html {sz('data/raw/econ/nbs_census7_bulletin6/t20230206_1902006.html')} | 政府公开 | college_per_100k；不含港澳台 |",
 f"| 中国统计年鉴2025（导航页） | 国家统计局 | https://www.stats.gov.cn/sj/ndsj/2025/indexch.htm | 2024 | — | nbs_yearbook_2025/left.htm {sz('data/raw/econ/nbs_yearbook_2025/left.htm')} | 政府公开 | 表格均为JPG图片，未采用；data.stats.gov.cn 接口返回403(WAF)，未采用 |",
 f"| 香港统计年刊2026 | 香港特区政府统计处 | https://www.censtatd.gov.hk/en/data/stat_report/product/B1010003/att/B10100032026AN26B0100.pdf | 2025（产业占比2024） | 百万港元/港元/平方公里/汇率 | hk_annual_digest_2026/B10100032026AN26B0100.pdf {sz('data/raw/econ/hk_annual_digest_2026/B10100032026AN26B0100.pdf')} | 特区政府公开，注明出处可引用 | GDP 3,329,843百万港元；表10.15人民币年均1.0845港元；表4.7产业占比；表17.12陆地面积1,115 |",
 f"| 二零二五年年底人口数字（人口估计 scode150） | 香港特区政府统计处 | https://www.censtatd.gov.hk/sc/scode150.html | 2025年底 | 千人 | hk_censtatd_2025/search_*.txt（检索摘要） | 特区政府公开 | 修订后7,508.7千人；本机直连香港站点失败，经检索与 WebFetch 取得 |",
 f"| 澳门特区资料2025年主要指标 | 澳门特区政府统计暨普查局 | https://www.dsec.gov.mo/getAttachment/d5538e11-1d34-4d70-870d-856b7631c2dc/C_MN_PUB_2026_Y.aspx | 2025（产业结构2024p） | 百万澳门元/千人/平方公里 | mo_dsec_2025/C_MN_PUB_2026_Y.pdf {sz('data/raw/econ/mo_dsec_2025/C_MN_PUB_2026_Y.pdf')} | 特区政府公开 | GDP 418,040百万澳门元；年终人口68.89万；面积33.4；澳门元按1港元=1.03澳门元联系汇率折算 |",
 f"| 台湾重要经济变动指标（转载台湾地区主计总处2026-08-14国民所得统计） | 中华经济研究院（原始：台湾地区主计总处） | https://www.cier.edu.tw/wp-content/uploads/2026/11/11511.pdf | 2025 | 十亿新台币/% | tw_cier_indicators_202611/11511.pdf {sz('data/raw/econ/tw_cier_indicators_202611/11511.pdf')} | 公开出版物 | 名目GDP 28,715十亿新台币、产业结构、汇率31.19；主计总处网站本机与WebFetch均不可达(403/TLS)，故用转载 |",
 f"| 台湾地区2025年底户籍人口 | 台湾地区内务主管部门（新华社报道） | http://tw-app.people.cn/n1/2026/0109/c14657-40642355.html | 2025年底 | 人 | tw_dgbas_2025/search_32.txt | 新闻转载 | 23,299,132人 |",
 f"| DataV 省级边界（geo 领域产物） | 阿里云DataV/高德 | data/clean/geo/provinces.geojson | — | 平方公里（计算） | 复用 geo 领域文件 | 见 sources/geo.md | 仅用于 area_km2 估算（estimated=true） |",
]
L += ['', '## 二、31 省（区、市）2025 年统计公报', '', H.rstrip('\n')]
for l in open(os.path.join(C, '_prov_extract.jsonl'), encoding='utf-8'):
    d = json.loads(l)
    f = d.get('file') or ''
    L.append(f"| {d.get('title','').split('_')[0][:40] or d['name']+'2025年公报'} | {d['name']}统计局/国家统计局调查总队 | {d.get('url','')} | 2025 | 亿元/万人/%/元 | prov_bulletins_2025/{d['adcode']}/{f} {sz('data/raw/econ/prov_bulletins_2025/'+d['adcode']+'/'+f) if f else ''} | 政府公开 | 抽取方式：{d.get('src','')}；补录见 provinces.csv source_note |")
L += ['', '## 三、地级单元 2025 年统计公报（每市一行）', '',
      'source_type：official=政府域名原文；mirror=转载（日报电子版、红黑库、新闻网等，数值与公报一致性未逐一人工复核）；+search_snippet=部分字段来自搜索引擎收录的原文摘要。', '', H.rstrip('\n')]
for r in csv.DictReader(open(os.path.join(C, 'prefectures.csv'), encoding='utf-8')):
    if r['unit_type'] not in ('prefecture', 'province_direct_county', 'bingtuan_city'): continue
    if r['unit_type'] == 'bingtuan_city':
        L.append(f"| {r['name']}（兵团师市） | — | {r['source_url']} | 2025 | — | 无（不单列） | — | overlap_in_host：GDP/人口已并入地州或分片总量，本表不单列 |"); continue
    sub = 'city_bulletins_2025' if r['unit_type'] == 'prefecture' else 'county_bulletins_2025'
    d = os.path.join(RAW, sub, r['adcode'])
    files = [os.path.basename(x) for x in glob.glob(os.path.join(d, '*')) if not x.endswith('.txt')]
    tot = sum(os.path.getsize(os.path.join(d, x)) for x in files)
    L.append(f"| {r['name']}2025年统计公报 | {r['name']}统计局 | {r['source_url'] or '未取得'} | 2025 | 亿元/万人 | {sub}/{r['adcode']}/（{len(files)}个文件，{tot:,} B） | 政府公开/转载 | {r['source_type']}；{r['note'][:120]} |")
def dsz(sub):
    d = os.path.join(RAW, sub)
    fs = [x for x in glob.glob(os.path.join(d, '**', '*'), recursive=True) if os.path.isfile(x)]
    return f"{len(fs)}个文件，{sum(os.path.getsize(x) for x in fs):,} B"
L += ['', '## 四、第二轮核验修复补充来源（2026-11-28）', '', H.rstrip('\n')]
L += [
 f"| 2025年民政事业发展统计公报 | 民政部 | https://www.mca.gov.cn/n156/n2679/c1662004999980013510/attr/468811.pdf | 截至2025年底 | 个 | round2_search_2025/qz_bj_2025.txt（检索摘要） | 政府公开 | 2025年底地级行政区划单位333个，与所用2024版代码表地级数一致；2025年调整（如重庆撤江北、渝北设两江新区）为县级，不影响地级行 |",
 f"| 新疆维吾尔自治区2025年国民经济和社会发展统计公报 | 新疆维吾尔自治区统计局 | https://www.xinjiang.gov.cn/xinjiang/tjgb/202607/2bb53ad182344d03a31714993ecd71af.shtml | 2025 | 亿元 | round2_docs_2025/xj_prov/page.html {sz('data/raw/econ/round2_docs_2025/xj_prov/page.html')} | 政府公开 | 南疆6438.98/北疆13192.11/东疆1831.05亿元分片GDP，用于核对地州加总与兵团口径 |",
 f"| 昌吉回族自治州2025年国民经济和社会发展统计公报（附件doc） | 昌吉州统计局 | https://www.cj.gov.cn/u/cms/tjj/202610/09111418c73h.doc | 2025 | 亿元/万人 | round2_docs_2025/changji/bulletin.doc {sz('data/raw/econ/round2_docs_2025/changji/bulletin.doc')} | 政府公开 | 常住人口164.12万；GDP含辖区兵团与五家渠、人口不含兵团 |",
 f"| 2025年牡丹江市国民经济和社会发展统计公报（附件PDF） | 牡丹江市统计局 | https://www.mdj.gov.cn/mdjsrmzf/c100093/202604/c03_1045548.shtml | 2025 | 亿元/元 | round2_docs_2025/mdj/bulletin.pdf {sz('data/raw/econ/round2_docs_2025/mdj/bulletin.pdf')} | 政府公开 | 只发布户籍人口；人均GDP 50567元，用于反推常住人口（estimated） |",
 f"| 2025年1-12月份各设区市主要经济指标 | 江西省统计局 | http://tjj.jiangxi.gov.cn/jxstjj/col/col38582/content/content_2016057245191639040.html | 2025 | 亿元 | round2_docs_2025/jx_table/page.html {sz('data/raw/econ/round2_docs_2025/jx_table/page.html')} | 政府公开 | 景德镇1189.6、新余1215.6亿元 |",
 f"| 克州2025年经济运行情况分析 | 克孜勒苏柯尔克孜自治州统计局 | https://www.xjkz.gov.cn/xjkz/c101981/202602/f84517a0e8dd492da90deef35018337f.shtml | 2025 | 亿元 | round2_docs_2025/kezhou/analysis.html {sz('data/raw/econ/round2_docs_2025/kezhou/analysis.html')} | 政府公开 | GDP 272.24亿元 |",
 "| 上海市2025年全国1%人口抽样调查主要数据公报 | 上海市统计局 | https://tjj.sh.gov.cn/cmsres/e1/e13781fcde1246beb5034aa91ffab8f2/6583f56408ca0d207cbc360129165c03.pdf | 2025-11-01 | % | round2_search_2025/sh_urban.txt（检索摘要） | 政府公开 | 城镇人口占89.94%，与《中国统计年鉴2026》上海2025年城镇化率一致 |",
 "| 迪庆：抓实涉藏工作推动长治久安与高质量发展 | 中共云南省委统战部 | https://ynswtzb.gov.cn/info/26404 | 2025 | 亿元 | round2_search_2025/diqing_31665.txt（检索摘要） | 政府公开 | 迪庆州2025年GDP 316.65亿元 |",
 "| 开局起步“十五五”：新疆和田进入历史上最好、最快、最稳发展时期 | 中国日报网 | https://xj.chinadaily.com.cn/a/202605/21/WS6a0eccc1a310942cc49ad950.html | 2025 | 亿元 | round2_search_2025/hetian_648.txt（检索摘要） | 媒体报道 | 和田GDP 648.11亿元；南疆五地州加总与自治区分片值严格相等，作为交叉验证 |",
 "| 2024—2025年全市人口与卫生有关统计指标(一) | 南京市卫生健康委员会 | https://wjw.nanjing.gov.cn/njswshjhsywyh/202607/t20260727_5883557.html | 2025年末 | 万人 | round2_search_2025/nanjing_pop.txt（检索摘要） | 政府公开 | 南京常住人口963.85万 |",
 "| 乐山市《人口情况》 | 乐山市人民政府办公室 | https://www.leshan.gov.cn/lsswszf/rkqk/785824119189573.html | 2025年末 | 万人 | round2_search_2025/leshan_pop.txt（检索摘要） | 政府公开 | 常住人口315.1万 |",
 "| 阿坝概况 | 阿坝州人民政府 | http://www.abazhou.gov.cn/abazhou/jjfzqk/ypwz.shtml | 2025年末 | 万人 | round2_search_2025/aba_pop.txt（检索摘要） | 政府公开 | 常住人口82.8万（2025年末） |",
 "| 遵义《人文》 | 遵义市人民政府 | https://www.zunyi.gov.cn/zmzy/yxzy/rw/ | 2025年末 | 万人 | pop_search_2025_r3/520300/ | 政府公开 | 常住人口646.69万 |",
 "| 区划地名网（行政区划网）各市县页 | xzqh.org（民间整理，转引统计公报） | http://www.xzqh.org/ | 2025年末 | 万人 | round2_search_2025/*.txt、pop_search_2025_r3/ | 非官方转载 | 仅用于景德镇、新余、濮阳、西双版纳、琼海的常住人口，source_type/备注均标 mirror |",
 f"| 第二轮检索原始结果 | 火山引擎联网搜索返回的网页摘要 | — | — | — | round2_search_2025/（{dsz('round2_search_2025')}） | 检索摘要，仅作定位与核对 | 每个查询一个 txt，首行为查询词 |",
 f"| 第二轮下载原文 | 各政府网站 | — | 2025 | — | round2_docs_2025/（{dsz('round2_docs_2025')}）；county_bulletins_2025/（{dsz('county_bulletins_2025')}）；pop_bulletins_2025_r3/（{dsz('pop_bulletins_2025_r3')}） | 政府公开 | 济源、湖北4个省直管、海南15个省直辖市县的2025年公报 |",
]
L += ['', '## 五、字段口径说明', '',
 '- population_wan：常住人口（万人），年末口径。**例外：台湾省为户籍人口**（台湾地区内务主管部门2025年底户籍统计），港澳为特区政府年底人口估计；跨单元比较人口、人均值时注意。',
 '- estimated=true 的字段见 estimated_fields，估算方法写在 provinces.csv 的 estimate_method 或 prefectures.csv 的 note 中（如牡丹江、本溪常住人口 = GDP ÷ 公报人均GDP，约等于年平均常住人口）。',
 '- 香港 primary_share=0：原文“农业、渔业、采矿及采石业”占比标为 §（少于0.05%），已在 estimated_fields 标注。',
 '- prefectures.csv unit_type：prefecture（地级）、province_direct_county（省直辖县级：济源、湖北仙桃/潜江/天门/神农架、海南15个市县）、bingtuan_city（新疆兵团师市，不单列）、municipality_whole/sar_whole/taiwan_whole（整体单元，同省级口径）。',
 '- data_status：ok=GDP与人口都有；partial=只有其一；missing=都缺；overlap_in_host=兵团师市，数据已并入地州或分片总量，前端应显示“未单列”而非 0。',
 '- 伊犁哈萨克自治州（654000）用“州直”口径（不含塔城、阿勒泰），避免与 654200、654300 重复。',
 '- source_type：official=政府域名原文；mirror=转载；media=媒体报道；+search_snippet=部分字段来自搜索引擎收录的原文摘要。']
open(os.path.join(ROOT, 'data/sources/econ.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print(len(L))
