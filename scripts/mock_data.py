"""生成前端外壳用的演示假数据（严格按数据契约），写入 web/data/。

用法：
  .venv/bin/python -I scripts/mock_data.py <输出目录，如 web/data>

说明：
- 全部数值为“演示假数据”，仅用于跑通页面；每个文件都带 mock 标记，前端会显示提示条。
- 国内轮廓、河流、南海诸岛要素都是用少量经纬度点手工近似的简单多边形/折线，不可用于正式出图。
- 省级单元 34 个全收录（含台湾省、香港特别行政区、澳门特别行政区）。台湾省的统计字段故意置空，
  用来测试前端的“缺数据”显示。
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point, Polygon

HEX_KM = 25.0
SIZE = HEX_KM / math.sqrt(3)  # 六边形外接圆半径
CELL_AREA = HEX_KM * HEX_KM * math.sqrt(3) / 2
ORIGIN = (105.0, 36.0)
PROJ = f"+proj=aea +lat_1=25 +lat_2=47 +lat_0={ORIGIN[1]} +lon_0={ORIGIN[0]} +datum=WGS84 +units=km +no_defs"
FWD = Transformer.from_crs("EPSG:4326", PROJ, always_xy=True)
INV = Transformer.from_crs(PROJ, "EPSG:4326", always_xy=True)

rng = random.Random(20261128)

# ---------------------------------------------------------------- 轮廓（近似）
MAINLAND = [
    (122.5, 53.5), (125.5, 53.0), (127.5, 49.8), (130.5, 48.9), (134.7, 48.3), (133.2, 45.2), (131.0, 45.0),
    (131.2, 43.2), (130.6, 42.4), (128.0, 41.9), (126.0, 40.9), (124.4, 40.0), (123.0, 39.7), (121.6, 38.9),
    (121.2, 38.8), (121.5, 39.4), (122.1, 40.3), (121.0, 40.8), (119.5, 39.8), (118.0, 39.1), (117.7, 38.4),
    (118.9, 37.6), (119.5, 37.1), (120.7, 37.8), (122.6, 37.4), (121.6, 36.8), (120.3, 36.0), (119.4, 35.0),
    (120.3, 34.3), (120.8, 32.6), (121.9, 31.7), (121.9, 30.8), (122.1, 29.9), (121.5, 28.5), (120.4, 27.0),
    (119.6, 25.8), (118.9, 25.0), (118.1, 24.4), (116.6, 23.2), (114.9, 22.6), (114.25, 22.22), (113.9, 22.4),
    (113.5, 22.12), (112.0, 21.7), (110.5, 21.2), (110.3, 20.3), (109.9, 20.4), (109.7, 21.5), (108.5, 21.6),
    (108.0, 21.5), (106.7, 22.0), (105.5, 23.2), (103.9, 22.6), (102.2, 22.4), (101.6, 21.2), (100.2, 21.5),
    (99.2, 22.1), (98.7, 23.9), (97.6, 24.0), (97.6, 24.8), (98.6, 27.5), (97.4, 28.2), (96.2, 27.3), (95.0, 27.1),
    (93.0, 26.9), (91.9, 27.4), (91.5, 28.0), (89.6, 28.2), (88.9, 27.3), (88.1, 27.9), (86.9, 27.9), (85.0, 28.4),
    (83.5, 29.3), (81.5, 30.2), (79.5, 31.0), (78.8, 31.9), (78.4, 32.6), (79.0, 34.2), (78.0, 35.5), (77.8, 35.8),
    (76.0, 36.5), (75.0, 37.0), (74.8, 37.4), (73.6, 39.4), (73.8, 39.8), (75.6, 40.5), (77.5, 41.0), (80.2, 42.1),
    (80.5, 43.2), (80.8, 45.0), (82.5, 45.2), (82.3, 46.2), (83.0, 47.2), (85.5, 47.0), (87.5, 49.1), (90.0, 47.8),
    (91.0, 46.0), (90.6, 45.3), (93.5, 44.9), (95.3, 44.3), (96.4, 42.7), (100.0, 42.6), (101.8, 42.5), (105.0, 41.6),
    (107.0, 42.4), (110.4, 42.7), (111.8, 43.7), (113.6, 44.7), (116.0, 45.6), (117.5, 46.6), (119.7, 46.6),
    (119.9, 47.6), (118.0, 48.0), (116.8, 49.8), (117.8, 49.5), (119.5, 50.3), (120.8, 52.6),
]
HAINAN = [(108.6, 19.2), (109.0, 19.8), (109.6, 20.05), (110.2, 20.1), (110.7, 20.1), (111.05, 19.6), (110.6, 18.9),
          (110.1, 18.4), (109.5, 18.18), (108.9, 18.4), (108.6, 18.6)]
TAIWAN = [(121.0, 25.3), (121.6, 25.3), (122.0, 25.0), (121.85, 24.5), (121.6, 24.0), (121.5, 23.3), (121.2, 22.7),
          (120.9, 22.0), (120.7, 21.9), (120.6, 22.3), (120.3, 22.5), (120.1, 23.0), (120.15, 23.6), (120.4, 24.3),
          (120.8, 24.9)]
# 近海遮罩：只在这个范围内生成海洋格（避开邻国陆地）
SEA_MASK = [(117.4, 41.3), (122.5, 41.3), (124.3, 39.9), (124.5, 38.5), (125.6, 37.5), (126.0, 34.5), (129.0, 32.0),
            (129.0, 26.0), (124.5, 24.0), (123.0, 21.0), (120.5, 19.5), (117.0, 18.0), (112.0, 16.8), (109.5, 16.8),
            (107.2, 16.9), (106.4, 18.0), (105.9, 19.6), (106.7, 20.6), (107.3, 21.0), (108.0, 21.45), (110.0, 23.5),
            (117.4, 41.3)]
LAKES = [(100.2, 36.9, 45), (116.3, 29.1, 30), (112.9, 29.3, 25), (120.2, 31.2, 22), (117.4, 31.5, 15), (88.0, 31.0, 25)]

RIVERS = {
    "长江": [(91.0, 33.5), (94.5, 33.0), (97.3, 32.8), (98.8, 31.0), (99.2, 28.5), (100.2, 26.8), (101.5, 26.3),
             (102.5, 26.5), (103.5, 28.0), (104.6, 28.8), (105.4, 28.9), (106.5, 29.6), (107.9, 30.5), (109.5, 31.0),
             (111.3, 30.7), (112.2, 30.3), (113.1, 29.4), (114.3, 30.6), (115.8, 29.8), (117.0, 30.5), (118.4, 31.4),
             (118.8, 32.1), (119.9, 32.2), (121.0, 31.8), (121.9, 31.4)],
    "黄河": [(96.0, 34.9), (98.2, 34.5), (100.5, 34.2), (102.1, 33.9), (101.5, 35.6), (103.5, 36.0), (103.8, 36.1),
             (104.6, 36.8), (105.5, 37.5), (106.3, 38.5), (106.8, 39.3), (107.5, 40.5), (109.8, 40.6), (111.2, 40.3),
             (111.0, 39.0), (110.5, 37.5), (110.4, 36.0), (110.3, 34.6), (111.2, 34.8), (112.5, 34.9), (113.6, 34.95),
             (114.6, 34.9), (115.5, 35.6), (116.5, 36.3), (117.0, 36.7), (118.0, 37.4), (119.1, 37.75)],
    "珠江": [(104.0, 25.5), (105.5, 24.9), (107.5, 23.7), (109.2, 23.4), (110.3, 23.4), (111.3, 23.5), (112.5, 23.1),
             (113.1, 22.8), (113.6, 22.4)],
    "黑龙江": [(121.5, 53.3), (124.5, 53.2), (126.5, 52.5), (127.5, 49.8), (130.5, 48.4), (132.5, 47.9), (134.7, 48.3)],
    "松花江": [(126.5, 44.0), (124.8, 45.2), (126.6, 45.8), (128.5, 46.0), (130.3, 46.8), (132.5, 47.7)],
    "淮河": [(113.5, 32.4), (115.0, 32.5), (116.7, 32.7), (118.5, 33.2), (119.0, 33.4)],
    "雅鲁藏布江": [(82.5, 30.3), (85.0, 29.5), (88.5, 29.3), (91.0, 29.3), (93.5, 29.4), (94.5, 29.7), (95.2, 29.2)],
    "塔里木河": [(77.5, 40.0), (81.0, 40.8), (84.0, 41.0), (86.5, 40.8), (88.0, 40.0)],
    "汉江": [(106.8, 33.0), (109.5, 32.7), (111.5, 32.6), (112.2, 32.0), (113.0, 31.0), (114.3, 30.6)],
    "澜沧江": [(96.5, 33.0), (98.0, 31.0), (99.0, 28.0), (99.5, 26.0), (100.3, 23.5), (101.0, 21.8)],
}

# 南海诸岛（近似示意）
NANHAI_DASHES = [
    [(109.6, 17.3), (109.4, 15.8)], [(109.4, 13.0), (109.6, 11.5)], [(109.0, 8.0), (110.3, 6.6)],
    [(111.6, 4.3), (112.6, 3.6)], [(115.0, 5.4), (116.0, 6.3)], [(117.3, 8.0), (118.0, 9.2)],
    [(119.0, 11.3), (119.0, 12.8)], [(119.1, 15.4), (119.3, 16.9)], [(119.6, 18.6), (120.7, 20.2)],
    [(122.3, 21.8), (122.6, 23.3)],
]
NANHAI_ISLANDS = [
    ("东沙群岛", 116.7, 20.7), ("西沙群岛", 111.6, 16.5), ("永兴岛", 112.33, 16.83), ("中沙群岛", 114.3, 15.6),
    ("黄岩岛", 117.75, 15.15), ("南沙群岛", 114.0, 10.0), ("永暑礁", 112.9, 9.55), ("美济礁", 115.5, 9.9),
    ("太平岛", 114.36, 10.38), ("曾母暗沙", 112.3, 3.97), ("双子群礁", 114.3, 11.4), ("万安滩", 109.9, 7.8),
]

# ---------------------------------------------------------------- 省级单元（34 个）
# adcode, 名称, 种子点(用于近似划分), 权重, 人口(万, 假), GDP(亿, 假)
PROVINCES = [
    (110000, "北京市", [(116.4, 40.1)], 0.42, 2186, 43760),
    (120000, "天津市", [(117.3, 39.2)], 0.36, 1364, 16737),
    (130000, "河北省", [(114.8, 38.2), (115.9, 37.6), (115.3, 41.0), (118.6, 40.0)], 1.0, 7393, 43944),
    (140000, "山西省", [(112.3, 37.6), (112.8, 39.6), (111.8, 35.7)], 1.0, 3466, 25698),
    (150000, "内蒙古自治区", [(106.0, 40.5), (111.0, 41.6), (116.0, 43.8), (120.5, 46.0), (121.0, 50.0), (101.5, 41.3)], 1.0, 2396, 24627),
    (210000, "辽宁省", [(122.6, 41.4), (120.6, 41.4)], 1.0, 4182, 30209),
    (220000, "吉林省", [(126.2, 43.6), (124.0, 44.8), (128.8, 42.7)], 1.0, 2339, 13531),
    (230000, "黑龙江省", [(127.5, 47.3), (125.0, 51.5), (131.5, 46.6), (128.5, 45.2)], 1.0, 3062, 15884),
    (310000, "上海市", [(121.45, 31.15)], 0.22, 2487, 47219),
    (320000, "江苏省", [(119.5, 33.0), (120.3, 31.7), (117.8, 34.2)], 1.0, 8526, 128222),
    (330000, "浙江省", [(120.1, 29.3), (120.4, 30.4)], 1.0, 6627, 82553),
    (340000, "安徽省", [(117.2, 31.9), (117.0, 33.4), (117.8, 30.4)], 1.0, 6121, 47051),
    (350000, "福建省", [(118.1, 26.2), (117.4, 25.0)], 1.0, 4183, 54355),
    (360000, "江西省", [(115.7, 27.8), (115.0, 25.8)], 1.0, 4515, 32201),
    (370000, "山东省", [(118.2, 36.3), (116.3, 35.9), (120.8, 36.9)], 1.0, 10123, 92069),
    (410000, "河南省", [(113.6, 34.0), (114.6, 32.6), (114.6, 35.6)], 1.0, 9815, 59132),
    (420000, "湖北省", [(112.6, 31.0), (110.2, 31.2), (114.5, 30.4)], 1.0, 5838, 55803),
    (430000, "湖南省", [(111.7, 27.6), (112.6, 26.0), (110.6, 28.9)], 1.0, 6568, 50013),
    (440000, "广东省", [(113.4, 23.6), (115.8, 23.8), (111.2, 22.0), (113.6, 24.8)], 1.0, 12706, 135673),
    (450000, "广西壮族自治区", [(108.8, 23.6), (110.3, 24.8), (106.8, 23.5)], 1.0, 5027, 27202),
    (460000, "海南省", [(109.8, 19.2)], 0.0, 1043, 7551),
    (500000, "重庆市", [(107.6, 29.9)], 0.62, 3191, 30146),
    (510000, "四川省", [(104.3, 30.4), (100.8, 31.0), (102.2, 28.0), (106.4, 31.4)], 1.0, 8368, 60133),
    (520000, "贵州省", [(106.7, 26.8), (105.3, 26.5), (108.4, 27.0)], 1.0, 3865, 20913),
    (530000, "云南省", [(101.8, 25.0), (99.6, 27.0), (100.6, 22.6), (103.8, 24.0)], 1.0, 4673, 30021),
    (540000, "西藏自治区", [(88.5, 31.5), (82.0, 32.5), (93.5, 30.8), (85.0, 29.8)], 1.0, 365, 2393),
    (610000, "陕西省", [(109.0, 35.2), (108.2, 33.3), (109.4, 37.8)], 1.0, 3952, 33786),
    (620000, "甘肃省", [(104.0, 35.8), (98.5, 39.9), (101.8, 38.3), (105.8, 34.4)], 1.0, 2465, 11864),
    (630000, "青海省", [(96.0, 35.6), (100.8, 36.3), (93.5, 37.4)], 1.0, 594, 3799),
    (640000, "宁夏回族自治区", [(106.2, 37.4)], 0.55, 729, 5315),
    (650000, "新疆维吾尔自治区", [(85.0, 42.2), (80.0, 39.0), (87.5, 45.8), (89.0, 38.0), (93.0, 42.5), (77.5, 38.0)], 1.0, 2598, 19126),
    (710000, "台湾省", [(121.0, 23.7)], 0.0, None, None),
    (810000, "香港特别行政区", [(114.17, 22.32)], 0.0, 750, 26000),
    (820000, "澳门特别行政区", [(113.55, 22.19)], 0.0, 68, 3800),
]

# 城市：名称, 省 adcode, 经度, 纬度, 人口(万, 假), GDP(亿, 假)
CITIES = """
北京市,110000,116.40,39.90,2186,43760
天津市,120000,117.20,39.13,1364,16737
石家庄市,130000,114.51,38.04,1123,7534
唐山市,130000,118.18,39.63,770,9133
保定市,130000,115.46,38.87,1150,4100
邯郸市,130000,114.54,36.63,940,4500
张家口市,130000,114.88,40.82,410,1880
秦皇岛市,130000,119.60,39.94,313,2040
太原市,140000,112.55,37.87,545,5573
大同市,140000,113.30,40.08,310,1840
长治市,140000,113.12,36.20,315,2760
运城市,140000,111.00,35.03,470,2140
呼和浩特市,150000,111.75,40.84,355,3800
包头市,150000,109.84,40.66,275,4300
鄂尔多斯市,150000,109.78,39.61,220,6000
赤峰市,150000,118.89,42.26,400,2160
呼伦贝尔市,150000,119.77,49.21,220,1450
通辽市,150000,122.24,43.65,280,1500
阿拉善盟,150000,105.70,38.84,27,450
沈阳市,210000,123.43,41.80,920,8100
大连市,210000,121.61,38.91,750,8750
鞍山市,210000,122.99,41.11,330,2000
锦州市,210000,121.13,41.10,260,1200
长春市,220000,125.32,43.82,905,7000
吉林市,220000,126.55,43.84,360,1500
延边州,220000,129.50,42.90,190,900
哈尔滨市,230000,126.53,45.80,940,5600
大庆市,230000,125.10,46.59,270,2900
齐齐哈尔市,230000,123.92,47.35,400,1350
牡丹江市,230000,129.60,44.55,230,1000
佳木斯市,230000,130.32,46.80,210,900
大兴安岭地区,230000,124.10,51.90,33,160
上海市,310000,121.47,31.23,2487,47200
南京市,320000,118.80,32.06,955,17400
苏州市,320000,120.58,31.30,1295,24650
无锡市,320000,120.31,31.49,750,15450
常州市,320000,119.97,31.81,537,10120
南通市,320000,120.89,31.98,773,11800
徐州市,320000,117.28,34.20,900,8900
扬州市,320000,119.41,32.39,457,7420
盐城市,320000,120.16,33.35,669,7400
连云港市,320000,119.22,34.60,459,4360
杭州市,330000,120.16,30.27,1252,20060
宁波市,330000,121.55,29.87,970,16450
温州市,330000,120.70,28.00,976,8730
绍兴市,330000,120.58,30.00,537,7790
嘉兴市,330000,120.76,30.75,558,7060
金华市,330000,119.65,29.08,715,6000
台州市,330000,121.42,28.66,670,6240
合肥市,340000,117.23,31.82,985,12670
芜湖市,340000,118.38,31.33,375,4740
阜阳市,340000,115.81,32.89,815,3400
安庆市,340000,117.05,30.53,410,2900
黄山市,340000,118.34,29.71,133,1000
福州市,350000,119.30,26.08,845,12930
厦门市,350000,118.09,24.48,533,8070
泉州市,350000,118.68,24.87,888,12170
漳州市,350000,117.65,24.51,510,5700
龙岩市,350000,117.02,25.08,270,3300
南昌市,360000,115.86,28.68,656,7200
赣州市,360000,114.93,25.83,900,4600
九江市,360000,116.00,29.70,455,3900
上饶市,360000,117.94,28.45,640,3400
济南市,370000,117.12,36.65,940,12760
青岛市,370000,120.38,36.07,1037,15760
烟台市,370000,121.45,37.46,705,10160
潍坊市,370000,119.16,36.71,940,7600
临沂市,370000,118.36,35.10,1100,6100
淄博市,370000,118.05,36.81,470,4560
济宁市,370000,116.59,35.41,830,5500
威海市,370000,122.12,37.51,290,3400
菏泽市,370000,115.48,35.23,870,4400
日照市,370000,119.53,35.42,297,2400
郑州市,410000,113.63,34.75,1300,13600
洛阳市,410000,112.45,34.62,707,5480
南阳市,410000,112.53,33.00,950,4600
新乡市,410000,113.93,35.30,615,3400
商丘市,410000,115.66,34.41,770,3300
信阳市,410000,114.09,32.15,620,3100
周口市,410000,114.70,33.63,880,3600
武汉市,420000,114.31,30.59,1377,20000
宜昌市,420000,111.29,30.69,390,6000
襄阳市,420000,112.14,32.04,526,5800
荆州市,420000,112.24,30.33,510,3200
十堰市,420000,110.80,32.63,315,2300
恩施州,420000,109.49,30.27,340,1500
长沙市,430000,112.94,28.23,1050,14330
株洲市,430000,113.13,27.83,385,3800
岳阳市,430000,113.13,29.36,500,4900
衡阳市,430000,112.57,26.89,650,4300
常德市,430000,111.70,29.03,520,4300
张家界市,430000,110.48,29.12,150,600
怀化市,430000,110.00,27.55,450,2000
广州市,440000,113.26,23.13,1882,30350
深圳市,440000,114.06,22.54,1779,34600
东莞市,440000,113.75,23.02,1050,11440
佛山市,440000,113.12,23.02,960,13270
惠州市,440000,114.42,23.11,607,5640
珠海市,440000,113.58,22.27,249,4230
汕头市,440000,116.68,23.35,553,3150
湛江市,440000,110.36,21.27,703,3790
江门市,440000,113.08,22.58,482,4020
中山市,440000,113.39,22.52,446,3850
韶关市,440000,113.60,24.81,285,1600
梅州市,440000,116.12,24.29,380,1400
肇庆市,440000,112.47,23.05,412,2800
南宁市,450000,108.37,22.82,890,5470
柳州市,450000,109.42,24.33,420,3100
桂林市,450000,110.29,25.27,495,2500
北海市,450000,109.12,21.48,190,1600
玉林市,450000,110.18,22.65,580,2100
百色市,450000,106.62,23.90,360,1700
防城港市,450000,108.35,21.69,105,1000
海口市,460000,110.32,20.03,300,2350
三亚市,460000,109.51,18.25,107,1020
儋州市,460000,109.58,19.52,96,900
重庆市,500000,106.55,29.56,3191,30150
成都市,510000,104.07,30.57,2140,22070
绵阳市,510000,104.68,31.47,490,4000
宜宾市,510000,104.64,28.75,460,3800
南充市,510000,106.11,30.84,550,2700
泸州市,510000,105.44,28.87,425,2600
达州市,510000,107.47,31.21,535,2600
甘孜州,510000,101.96,30.05,110,480
阿坝州,510000,102.22,31.90,82,500
凉山州,510000,102.27,27.88,485,2300
乐山市,510000,103.77,29.55,315,2400
贵阳市,520000,106.63,26.65,640,5150
遵义市,520000,106.93,27.73,660,4600
六盘水市,520000,104.83,26.59,300,1500
毕节市,520000,105.29,27.30,690,2200
黔东南州,520000,107.98,26.58,375,1300
昆明市,530000,102.83,24.88,868,7860
曲靖市,530000,103.80,25.49,575,3900
大理州,530000,100.27,25.61,335,1700
丽江市,530000,100.23,26.86,125,600
西双版纳州,530000,100.80,22.00,130,800
红河州,530000,103.38,23.36,445,2800
保山市,530000,99.17,25.11,243,1200
迪庆州,530000,99.70,27.82,39,300
昭通市,530000,103.72,27.34,500,1600
普洱市,530000,100.97,22.83,236,1100
拉萨市,540000,91.13,29.65,87,900
日喀则市,540000,88.88,29.27,80,380
昌都市,540000,97.17,31.14,77,300
那曲市,540000,92.05,31.48,50,200
阿里地区,540000,80.10,32.50,12,80
林芝市,540000,94.36,29.65,24,240
山南市,540000,91.77,29.24,36,250
西安市,610000,108.94,34.34,1307,12010
宝鸡市,610000,107.24,34.36,330,2700
咸阳市,610000,108.71,34.33,420,2900
榆林市,610000,109.73,38.29,360,7100
延安市,610000,109.49,36.59,226,2300
汉中市,610000,107.02,33.07,320,1900
兰州市,620000,103.83,36.06,442,3500
天水市,620000,105.72,34.58,295,900
酒泉市,620000,98.49,39.73,105,900
张掖市,620000,100.45,38.93,112,600
庆阳市,620000,107.64,35.71,215,1000
武威市,620000,102.64,37.93,145,650
甘南州,620000,102.91,34.98,69,230
西宁市,630000,101.78,36.62,248,1800
海西州,630000,97.37,37.37,47,800
玉树州,630000,97.00,33.00,42,100
果洛州,630000,100.24,34.47,22,60
海东市,630000,102.10,36.50,135,600
银川市,640000,106.23,38.49,290,2700
石嘴山市,640000,106.38,39.01,75,650
吴忠市,640000,106.20,37.99,140,900
固原市,640000,106.24,36.02,114,400
乌鲁木齐市,650000,87.62,43.83,408,4100
克拉玛依市,650000,84.89,45.58,49,1300
喀什地区,650000,75.99,39.47,450,1300
伊犁州,650000,81.32,43.92,470,1700
阿克苏地区,650000,80.26,41.17,270,1800
和田地区,650000,79.92,37.11,250,600
哈密市,650000,93.51,42.83,67,850
巴音郭楞州,650000,86.15,41.76,130,1500
昌吉州,650000,87.31,44.01,160,2000
阿勒泰地区,650000,88.14,47.84,67,450
吐鲁番市,650000,89.19,42.95,69,550
台北市,710000,121.56,25.04,,
新北市,710000,121.46,25.01,,
台中市,710000,120.68,24.14,,
台南市,710000,120.20,23.00,,
高雄市,710000,120.31,22.62,,
花莲县,710000,121.60,23.98,,
香港特别行政区,810000,114.17,22.32,750,26000
澳门特别行政区,820000,113.55,22.19,68,3800
"""

CLUSTERS = {
    "京津冀城市群": ["北京市", "天津市", "石家庄市", "唐山市", "保定市", "邯郸市", "张家口市", "秦皇岛市"],
    "长三角城市群": ["上海市", "南京市", "苏州市", "无锡市", "常州市", "南通市", "扬州市", "盐城市", "杭州市", "宁波市", "绍兴市",
                "嘉兴市", "金华市", "台州市", "合肥市", "芜湖市", "安庆市"],
    "粤港澳大湾区": ["广州市", "深圳市", "东莞市", "佛山市", "惠州市", "珠海市", "江门市", "中山市", "肇庆市", "香港特别行政区",
                "澳门特别行政区"],
    "成渝地区双城经济圈": ["重庆市", "成都市", "绵阳市", "宜宾市", "南充市", "泸州市", "达州市", "乐山市"],
    "长江中游城市群": ["武汉市", "宜昌市", "襄阳市", "荆州市", "长沙市", "株洲市", "岳阳市", "衡阳市", "常德市", "南昌市", "九江市", "上饶市"],
    "中原城市群": ["郑州市", "洛阳市", "新乡市", "商丘市", "周口市", "信阳市", "南阳市", "长治市", "运城市"],
    "关中平原城市群": ["西安市", "宝鸡市", "咸阳市", "天水市", "庆阳市"],
    "山东半岛城市群": ["济南市", "青岛市", "烟台市", "潍坊市", "临沂市", "淄博市", "济宁市", "威海市", "菏泽市", "日照市"],
    "粤闽浙沿海城市群": ["福州市", "厦门市", "泉州市", "漳州市", "龙岩市", "温州市", "汕头市", "梅州市"],
    "北部湾城市群": ["南宁市", "北海市", "玉林市", "防城港市", "湛江市", "海口市", "儋州市"],
    "哈长城市群": ["哈尔滨市", "大庆市", "齐齐哈尔市", "牡丹江市", "长春市", "吉林市", "延边州"],
    "辽中南城市群": ["沈阳市", "大连市", "鞍山市", "锦州市"],
    "呼包鄂榆城市群": ["呼和浩特市", "包头市", "鄂尔多斯市", "榆林市"],
    "黔中城市群": ["贵阳市", "遵义市", "毕节市", "黔东南州"],
    "滇中城市群": ["昆明市", "曲靖市", "红河州"],
    "兰州-西宁城市群": ["兰州市", "西宁市", "海东市", "武威市"],
    "宁夏沿黄城市群": ["银川市", "石嘴山市", "吴忠市"],
    "天山北坡城市群": ["乌鲁木齐市", "克拉玛依市", "昌吉州", "吐鲁番市", "哈密市"],
}

SPECIAL = {
    "深圳市": ("tech", "电子信息"), "上海市": ("finance", "金融航运"), "北京市": ("tech", "科研总部"),
    "苏州市": ("industry", "先进制造"), "东莞市": ("industry", "电子制造"), "佛山市": ("industry", "家电装备"),
    "宁波市": ("port", "港口物流"), "青岛市": ("port", "港口家电"), "天津市": ("port", "港口制造"),
    "鄂尔多斯市": ("energy", "煤炭化工"), "榆林市": ("energy", "能源化工"), "大庆市": ("energy", "石油"),
    "克拉玛依市": ("energy", "石油"), "三亚市": ("tourism", "滨海旅游"), "张家界市": ("tourism", "山岳旅游"),
    "丽江市": ("tourism", "古城旅游"), "黄山市": ("tourism", "山岳旅游"), "杭州市": ("tech", "数字经济"),
    "合肥市": ("tech", "新型显示"), "武汉市": ("hub", "交通枢纽"), "郑州市": ("hub", "交通枢纽"),
"广州市": ("trade", "商贸会展"), "成都市": ("trade", "消费服务"),
    "重庆市": ("industry", "汽车电子"), "西安市": ("tech", "航空航天"), "唐山市": ("industry", "钢铁"),
    "香港特别行政区": ("finance", "国际金融"), "澳门特别行政区": ("tourism", "旅游休闲"), "大连市": ("port", "港口石化"),
    "厦门市": ("port", "港口贸易"), "宜昌市": ("energy", "水电"),
}
DISTRICT_TYPES = {"tech": "科创区", "industry": "制造区", "port": "港口区", "finance": "金融区", "energy": "能源区",
                  "tourism": "文旅区", "agri": "农业区", "trade": "商贸区", "hub": "枢纽区"}

WONDERS = [
    ("故宫", "world_heritage", 116.39, 39.92), ("长城（八达岭）", "world_heritage", 116.02, 40.36),
    ("秦始皇陵及兵马俑坑", "world_heritage", 109.27, 34.38), ("莫高窟", "world_heritage", 94.80, 40.04),
    ("布达拉宫历史建筑群", "world_heritage", 91.12, 29.66), ("九寨沟", "world_heritage", 103.92, 33.26),
    ("黄山", "world_heritage", 118.17, 30.13), ("泰山", "world_heritage", 117.10, 36.25),
    ("武陵源", "world_heritage", 110.48, 29.35), ("杭州西湖文化景观", "world_heritage", 120.15, 30.25),
    ("苏州古典园林", "world_heritage", 120.63, 31.32), ("丽江古城", "world_heritage", 100.23, 26.87),
    ("峨眉山-乐山大佛", "world_heritage", 103.33, 29.52), ("武夷山", "world_heritage", 117.68, 27.72),
    ("平遥古城", "world_heritage", 112.18, 37.20), ("澳门历史城区", "world_heritage", 113.54, 22.19),
    ("良渚古城遗址", "world_heritage", 119.99, 30.39), ("可可西里", "world_heritage", 92.5, 35.3),
    ("鼓浪屿", "scenic_5a", 118.07, 24.45), ("桂林漓江", "scenic_5a", 110.42, 25.08),
    ("黄果树瀑布", "scenic_5a", 105.67, 25.99), ("天山天池", "scenic_5a", 88.13, 43.88),
    ("长白山", "scenic_5a", 128.06, 42.0), ("壶口瀑布", "scenic_5a", 110.45, 36.15),
    ("三江源国家公园", "national_park", 95.0, 34.0), ("大熊猫国家公园", "national_park", 103.3, 31.0),
    ("东北虎豹国家公园", "national_park", 130.8, 43.3), ("海南热带雨林国家公园", "national_park", 109.5, 18.9),
    ("武夷山国家公园", "national_park", 117.6, 27.8),
    ("清华大学", "university", 116.33, 40.00), ("北京大学", "university", 116.31, 39.99),
    ("浙江大学", "university", 120.08, 30.30), ("复旦大学", "university", 121.50, 31.30),
    ("中国科学技术大学", "university", 117.27, 31.84),
    ("三峡水利枢纽", "mega_project", 111.00, 30.82), ("港珠澳大桥", "mega_project", 113.75, 22.25),
    ("500 米口径球面射电望远镜", "mega_project", 106.86, 25.65), ("文昌航天发射场", "mega_project", 110.95, 19.60),
    ("白鹤滩水电站", "mega_project", 102.9, 27.2), ("青藏铁路（格尔木站）", "mega_project", 94.9, 36.4),
]
WONDER_RULES = {
    "world_heritage": "列入世界遗产名录的国内项目（演示：按列入年份排序）",
    "scenic_5a": "国家 5A 级旅游景区（演示：每省至多选 1 个）",
    "national_park": "正式设立的国家公园（演示：按面积排序）",
    "university": "高校综合排名前列（演示：按固定名单）",
    "mega_project": "单体投资或规模领先的重大工程（演示：按固定名单）",
}


def proj(lon, lat):
    return FWD.transform(lon, lat)


def proj_poly(coords):
    xs, ys = FWD.transform([c[0] for c in coords], [c[1] for c in coords])
    poly = Polygon(list(zip(xs, ys)))
    return poly if poly.is_valid else poly.buffer(0)


def proj_line(coords):
    xs, ys = FWD.transform([c[0] for c in coords], [c[1] for c in coords])
    return [[round(x, 1), round(y, 1)] for x, y in zip(xs, ys)]


def axial_xy(q, r):
    return HEX_KM * (q + r / 2.0), HEX_KM * math.sqrt(3) / 2.0 * r


def in_poly(lon, lat, poly):
    return Polygon(poly).contains(Point(lon, lat))


def noise(q, r):
    v = math.sin(q * 0.37 + r * 0.11) * 0.5 + math.sin(q * 0.07 - r * 0.29) * 0.35 + math.sin((q + r) * 0.9) * 0.15
    return max(-1.0, min(1.0, v))


TIBET = Polygon([(78, 35.5), (80, 36.3), (86, 36.2), (90, 36.0), (94, 35.8), (98, 35.0), (101.5, 34.0), (102.5, 32.0),
                 (101.5, 29.0), (99, 27.8), (97, 28.0), (94, 27.0), (91.5, 27.2), (88, 27.2), (85, 28.0), (81, 29.8),
                 (78.5, 31.5)])
QAIDAM = Polygon([(90.5, 38.5), (94, 39), (98, 37.5), (98, 36.3), (94, 36.0), (90.5, 37.0)])


def terrain_at(lon, lat, n):
    """返回 (terrain, elev_m, land)。规则是演示用的粗略近似。"""
    p = Point(lon, lat)
    if 120.0 <= lon <= 122.2 and 21.8 <= lat <= 25.4:  # 台湾
        if 120.75 <= lon <= 121.35:
            return "mountains", int(2400 + 600 * n), "forest"
        return "plains", int(40 + 30 * abs(n)), "cropland"
    if lat < 20.2 and lon > 108.4:  # 海南
        return ("hills" if n > -0.2 else "plains"), int(250 + 250 * n), "forest"
    if QAIDAM.contains(p):
        return "desert", int(2900 + 200 * n), "bare"
    if TIBET.contains(p):
        edge = TIBET.exterior.distance(p)
        if edge < 0.9 and (lat < 30.5 or lat > 34.8):
            if n > 0.35:
                return "snow", int(5800 + 400 * n), "snow"
            return "mountains", int(5000 + 400 * n), "shrub" if lon > 92 else "bare"
        if lon > 93 and lat < 31.2:
            return "mountains", int(3200 + 500 * n), "forest"
        if lon > 97:
            return "mountains", int(3800 + 500 * n), "forest" if lat < 31 else "grassland"
        return "plateau", int(4500 + 350 * n), "grassland" if lon > 86 else "bare"
    if 94 <= lon <= 103 and 37.3 <= lat <= 39.5:
        return ("snow" if n > 0.65 else "mountains"), int(3600 + 600 * n), "grassland"
    if ((lon - 83.5) / 6.2) ** 2 + ((lat - 39.3) / 1.8) ** 2 < 1:
        return "desert", int(1100 + 150 * n), "bare"
    if (74 <= lon <= 89 and 41.6 <= lat <= 43.7) or (89 <= lon <= 95 and 42.6 <= lat <= 43.6):
        return ("snow" if n > 0.6 else "mountains"), int(3000 + 800 * n), "grassland"
    if 82 <= lon <= 91 and 44 <= lat <= 46.8:
        return ("desert" if n < 0.2 else "grassland"), int(500 + 150 * n), "bare" if n < 0.2 else "grassland"
    if lat > 46.8 and lon < 91:
        return "mountains", int(1900 + 400 * n), "forest"
    if lon < 96 and lat > 36:
        return ("desert" if n < 0.3 else "grassland"), int(1200 + 300 * n), "bare" if n < 0.3 else "grassland"
    if 93 <= lon <= 107 and 38.5 <= lat <= 43:
        return "desert", int(1300 + 200 * n), "bare"
    if 107 <= lon <= 111.2 and 37.5 <= lat <= 40.4:
        return ("grassland" if n > -0.2 else "desert"), int(1350 + 120 * n), "grassland" if n > -0.2 else "bare"
    if 119 <= lon <= 124 and 46 <= lat <= 53.6:
        return "mountains", int(950 + 250 * n), "forest"
    if 115 <= lon <= 119 and 47 <= lat <= 50.5:
        return "grassland", int(700 + 100 * n), "grassland"
    if lat >= 40.8 and 107 <= lon <= 120 and lat < 47:
        return "grassland", int(1100 + 200 * n), "grassland"
    if 129 <= lon <= 135 and 45.5 <= lat <= 48.6:
        return ("wetland" if n > 0.25 else "plains"), int(60 + 30 * n), "wetland" if n > 0.25 else "cropland"
    if 126 <= lon <= 131.5 and 41 <= lat <= 45.5:
        return "mountains", int(900 + 300 * n), "forest"
    if 126 <= lon <= 130 and 47 <= lat <= 50.5:
        return "hills", int(500 + 150 * n), "forest"
    if 121.5 <= lon <= 128 and 41.5 <= lat <= 50:
        return "plains", int(180 + 60 * n), "cropland"
    if 121.5 <= lon <= 125 and 38.7 <= lat <= 41.5:
        return "hills", int(400 + 150 * n), "forest"
    if 103.5 <= lon <= 112.5 and 34.6 <= lat <= 39.0:
        return "hills", int(1300 + 200 * n), "cropland" if n > 0 else "grassland"
    if 112.5 <= lon <= 114 and 35 <= lat <= 40.6:
        return "mountains", int(1500 + 300 * n), "shrub"
    if 117 <= lon <= 119 and 35.5 <= lat <= 36.8:
        return "hills", int(500 + 200 * n), "cropland"
    if 114 <= lon <= 122.5 and 32 <= lat <= 40.6:
        return "plains", int(50 + 30 * n), "cropland"
    if 104 <= lon <= 112 and 31.5 <= lat <= 34.6:
        return "mountains", int(1800 + 400 * n), "forest"
    if ((lon - 105.5) / 2.3) ** 2 + ((lat - 30.2) / 1.6) ** 2 < 1:
        return ("plains" if n < 0.2 else "hills"), int(450 + 80 * n), "cropland"
    if 111.5 <= lon <= 122 and 28.5 <= lat <= 32:
        return ("wetland" if n > 0.7 else "plains"), int(30 + 20 * n), "wetland" if n > 0.7 else "cropland"
    if 97 <= lon <= 103.5 and 26 <= lat <= 34:
        return ("snow" if n > 0.75 else "mountains"), int(3500 + 700 * n), "forest"
    if 100 <= lon <= 109 and 22.5 <= lat <= 28.5:
        if lon < 104.5:
            return "plateau", int(1900 + 300 * n), "forest" if n > 0 else "cropland"
        return "hills", int(1100 + 250 * n), "forest"
    if 112.5 <= lon <= 114.5 and 22.2 <= lat <= 23.4:
        return "plains", int(15 + 10 * n), "cropland"
    if lat < 28.5:
        return "hills", int(350 + 200 * n), "forest" if n > -0.3 else "cropland"
    return "hills", int(600 + 200 * n), "cropland"


def main(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    mainland = proj_poly(MAINLAND)
    hainan = proj_poly(HAINAN)
    taiwan = proj_poly(TAIWAN)
    land = shapely.union_all([mainland, hainan, taiwan])
    sea_mask = proj_poly(SEA_MASK)
    sea_zone = sea_mask.intersection(land.buffer(170)).difference(land)

    minx, miny, maxx, maxy = land.buffer(200).bounds
    dy = HEX_KM * math.sqrt(3) / 2
    qs, rs, xs, ys = [], [], [], []
    for r in range(int(math.floor(miny / dy)), int(math.ceil(maxy / dy)) + 1):
        q0 = int(math.floor(minx / HEX_KM - r / 2)) - 1
        q1 = int(math.ceil(maxx / HEX_KM - r / 2)) + 1
        for q in range(q0, q1 + 1):
            x, y = axial_xy(q, r)
            qs.append(q); rs.append(r); xs.append(x); ys.append(y)
    xs = np.array(xs); ys = np.array(ys)
    is_land = shapely.contains_xy(land, xs, ys)
    is_sea = shapely.contains_xy(sea_zone, xs, ys) & ~is_land
    lons, lats = INV.transform(xs, ys)

    # 港澳必须有格子：找最近格强制为陆地
    for lon, lat in [(114.17, 22.32), (113.55, 22.19)]:
        px, py = proj(lon, lat)
        k = int(np.argmin((xs - px) ** 2 + (ys - py) ** 2))
        is_land[k] = True
        is_sea[k] = False

    # 省级划分：加权最近种子；海南、台湾按岛屿多边形，港澳按距离
    seeds = []
    for code, name, pts, w, *_ in PROVINCES:
        if w <= 0:
            continue
        for lon, lat in pts:
            sx, sy = proj(lon, lat)
            seeds.append((code, sx, sy, w))
    sd = np.array([[s[1], s[2], s[3]] for s in seeds])
    scode = [s[0] for s in seeds]
    hk = proj(114.17, 22.32); mo = proj(113.55, 22.19)
    in_hainan = shapely.contains_xy(hainan.buffer(8), xs, ys)
    in_taiwan = shapely.contains_xy(taiwan.buffer(8), xs, ys)

    city_rows = []
    for line in CITIES.strip().splitlines():
        name, prov, lon, lat, pop, gdp = line.split(",")
        city_rows.append({"name": name, "prov": int(prov), "lon": float(lon), "lat": float(lat),
                          "pop": float(pop) if pop else None, "gdp": float(gdp) if gdp else None})
    prov_seq = {}
    for c in city_rows:
        prov_seq[c["prov"]] = prov_seq.get(c["prov"], 0) + 1
        c["adcode"] = c["prov"] + prov_seq[c["prov"]] * 100
        c["x"], c["y"] = proj(c["lon"], c["lat"])

    cells = []
    land_idx = []
    for i in range(len(qs)):
        if not (is_land[i] or is_sea[i]):
            continue
        q, r, x, y, lon, lat = qs[i], rs[i], float(xs[i]), float(ys[i]), float(lons[i]), float(lats[i])
        n = noise(q, r)
        cell = {"q": q, "r": r, "x": round(x, 2), "y": round(y, 2), "lon": round(lon, 4), "lat": round(lat, 4)}
        if is_sea[i]:
            dist = land.distance(Point(x, y))
            cell.update({"terrain": "coast" if dist < 32 else "water", "elev_m": int(-20 - dist * 0.6), "land": "water",
                         "prov": None, "pref": None, "pop": 0, "gdp": 0, "river": False, "features": []})
            cells.append(cell)
            continue
        if (x - hk[0]) ** 2 + (y - hk[1]) ** 2 < 16 ** 2:
            prov = 810000
        elif (x - mo[0]) ** 2 + (y - mo[1]) ** 2 < 13 ** 2:
            prov = 820000
        elif in_taiwan[i]:
            prov = 710000
        elif in_hainan[i]:
            prov = 460000
        else:
            d = np.sqrt((sd[:, 0] - x) ** 2 + (sd[:, 1] - y) ** 2) / sd[:, 2]
            prov = scode[int(np.argmin(d))]
        terrain, elev, landc = terrain_at(lon, lat, n)
        for llon, llat, rad in LAKES:
            lx, ly = proj(llon, llat)
            if (x - lx) ** 2 + (y - ly) ** 2 < rad ** 2:
                terrain, landc, elev = "water", "water", elev
        cell.update({"terrain": terrain, "elev_m": int(elev), "land": landc, "prov": prov, "pref": None,
                     "pop": 0.0, "gdp": 0.0, "river": False, "features": []})
        cells.append(cell)
        land_idx.append(len(cells) - 1)

    key = {(c["q"], c["r"]): k for k, c in enumerate(cells)}

    def nearest_cell(x, y, land_only=True):
        best, bd = None, 1e18
        r0 = round(y / dy)
        for r in range(r0 - 2, r0 + 3):
            q0 = round(x / HEX_KM - r / 2)
            for q in range(q0 - 2, q0 + 3):
                k = key.get((q, r))
                if k is None:
                    continue
                c = cells[k]
                if land_only and c["prov"] is None:
                    continue
                d = (c["x"] - x) ** 2 + (c["y"] - y) ** 2
                if d < bd:
                    bd, best = d, k
        return best

    # 城市落格
    for c in city_rows:
        k = nearest_cell(c["x"], c["y"])
        if k is None:
            raise SystemExit(f"城市 {c['name']} 找不到陆地格")
        c["cell_k"] = k
        cells[k]["land"] = "urban"
        if cells[k]["terrain"] in ("water", "coast"):
            cells[k]["terrain"] = "plains"
        if cells[k]["prov"] != c["prov"]:
            cells[k]["prov"] = c["prov"]

    # 地级划分：同省最近城市
    by_prov = {}
    for c in city_rows:
        by_prov.setdefault(c["prov"], []).append(c)
    for k in land_idx:
        cell = cells[k]
        cands = by_prov.get(cell["prov"], [])
        if cands:
            best = min(cands, key=lambda c: (c["x"] - cell["x"]) ** 2 + (c["y"] - cell["y"]) ** 2)
            cell["pref"] = best["adcode"]

    # 河流
    river_lines = {}
    for name, coords in RIVERS.items():
        pl = proj_line(coords)
        river_lines[name] = pl
        buf = LineString(pl).buffer(12)
        hits = shapely.contains_xy(buf, np.array([cells[k]["x"] for k in land_idx]), np.array([cells[k]["y"] for k in land_idx]))
        for k, h in zip(land_idx, hits):
            if h:
                cells[k]["river"] = True

    # 人口 / GDP 分摊：城市核密度 + 地形底数，再按省总量归一
    base_w = {"plains": 1.0, "hills": 0.55, "mountains": 0.18, "plateau": 0.05, "desert": 0.015, "grassland": 0.08,
              "forest": 0.25, "wetland": 0.2, "snow": 0.0, "water": 0.0, "coast": 0.0}
    cxy = np.array([[c["x"], c["y"]] for c in city_rows])
    cpop = np.array([c["pop"] or 50 for c in city_rows])
    cgdp = np.array([c["gdp"] or 500 for c in city_rows])
    lx = np.array([cells[k]["x"] for k in land_idx]); ly = np.array([cells[k]["y"] for k in land_idx])
    wpop = np.zeros(len(land_idx)); wgdp = np.zeros(len(land_idx))
    for j in range(len(city_rows)):
        d2 = (lx - cxy[j, 0]) ** 2 + (ly - cxy[j, 1]) ** 2
        sig = 30 + 25 * math.sqrt(cpop[j] / 500)
        wpop += cpop[j] * np.exp(-d2 / (2 * sig ** 2)) * 0.004
        wgdp += cgdp[j] * np.exp(-d2 / (2 * (sig * 0.8) ** 2)) * 0.0006
    for t, k in enumerate(land_idx):
        bw = base_w.get(cells[k]["terrain"], 0.3)
        wpop[t] += bw
        wgdp[t] += bw * 0.6
    prov_info = {p[0]: p for p in PROVINCES}
    for code, *_ in PROVINCES:
        idx = [t for t, k in enumerate(land_idx) if cells[land_idx[t]]["prov"] == code]
        if not idx:
            continue
        pop_total, gdp_total = prov_info[code][4], prov_info[code][5]
        sp = wpop[idx].sum(); sg = wgdp[idx].sum()
        for t in idx:
            c = cells[land_idx[t]]
            if pop_total is None:
                c["pop"] = None; c["gdp"] = None
            else:
                c["pop"] = round(float(pop_total * wpop[t] / sp), 3)
                c["gdp"] = round(float(gdp_total * wgdp[t] / sg), 3)

    # 城市属性
    city_cluster = {}
    for cl, names in CLUSTERS.items():
        for nm in names:
            city_cluster.setdefault(nm, []).append(cl)
    cities_out = []
    for c in city_rows:
        pop, gdp = c["pop"], c["gdp"]
        pc = round(gdp / pop * 1e4) if pop and gdp else None
        tert = round(min(86, max(32, 38 + (pc - 50000) / 2500 + rng.uniform(-4, 4))), 1) if pc else None
        if c["prov"] == 710000:
            tier = "large" if c["name"] in ("台北市", "新北市", "台中市", "高雄市") else "medium"
        elif (gdp or 0) >= 15000 or (pop or 0) >= 1500:
            tier = "megacity"
        elif (gdp or 0) >= 5000:
            tier = "large"
        elif (gdp or 0) >= 1500:
            tier = "medium"
        else:
            tier = "small"
        if c["name"] in SPECIAL:
            dt, label = SPECIAL[c["name"]]
        elif tert and tert >= 58:
            dt, label = "trade", "商贸服务"
        elif tert and tert < 45:
            dt, label = "industry", "工业制造"
        else:
            dt, label = "agri", "农业与食品"
        coastal = any(cells[key[(cells[c["cell_k"]]["q"] + dq, cells[c["cell_k"]]["r"] + dr)]]["prov"] is None
                      for dq, dr in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
                      if (cells[c["cell_k"]]["q"] + dq, cells[c["cell_k"]]["r"] + dr) in key)
        unis = int(max(0, (pop or 80) / 25 + (gdp or 0) / 2500 + rng.uniform(-2, 2))) if tier != "small" else rng.randint(0, 4)
        dfc = 0
        if tier == "megacity":
            dfc = rng.randint(3, 12)
        if c["name"] == "北京市":
            dfc, unis = 34, 92
        if c["name"] == "上海市":
            dfc, unis = 15, 64
        airports = [f"{c['name'].rstrip('市州区盟县')}机场（演示）"] if tier in ("megacity", "large") or rng.random() < 0.35 else []
        if tier == "megacity" and rng.random() < 0.6:
            airports.append(f"{c['name'].rstrip('市')}第二机场（演示）")
        ports = [f"{c['name'].rstrip('市')}港（演示）"] if coastal else []
        k = c["cell_k"]
        cell = cells[k]
        if airports:
            cell["features"].append("airport")
        if ports:
            cell["features"].append("port")
        if unis >= 8:
            cell["features"].append("university")
        if tier in ("megacity", "large"):
            cell["features"].append("rail_hub")
        cities_out.append({
            "adcode": c["adcode"], "name": c["name"], "province_adcode": c["prov"],
            "xy": [round(c["x"], 1), round(c["y"], 1)], "cell": [cell["q"], cell["r"]],
            "stats": {"population_wan": pop, "gdp_yi": gdp, "gdp_per_capita_yuan": pc, "tertiary_share": tert},
            "specialty": {"district_type": dt, "label": f"{DISTRICT_TYPES[dt]}·{label}",
                          "evidence": "演示假数据：按简单规则生成，非真实依据"},
            "clusters": city_cluster.get(c["name"], []),
            "facilities": {"universities": unis, "double_first_class": dfc, "airports": airports, "ports": ports},
            "tier": tier,
            "sources": [{"name": "演示假数据（mock_data.py）", "url": ""}],
            "mock": True,
        })

    # 电站：能源富集区与大江大河沿线随机布点
    energy_zones = [(112.5, 38.0, 250, 40), (109.8, 39.0, 250, 40), (112.0, 41.0, 300, 30), (88.0, 44.0, 300, 25),
                    (102.5, 28.5, 250, 30), (100.5, 25.5, 250, 15), (111.0, 30.8, 120, 8), (121.0, 30.0, 300, 15),
                    (113.5, 22.6, 200, 10), (117.5, 34.5, 250, 20), (125.0, 46.5, 250, 10), (95.0, 37.0, 300, 15)]
    for lon, lat, rad, cnt in energy_zones:
        zx, zy = proj(lon, lat)
        for _ in range(cnt):
            a = rng.uniform(0, 2 * math.pi); d = rad * math.sqrt(rng.random())
            k = nearest_cell(zx + d * math.cos(a), zy + d * math.sin(a))
            if k is not None and "power" not in cells[k]["features"]:
                cells[k]["features"].append("power")

    # 奇观
    wonders_out = []
    rank_by_type = {}
    for i, (name, wt, lon, lat) in enumerate(WONDERS):
        x, y = proj(lon, lat)
        k = nearest_cell(x, y)
        rank_by_type[wt] = rank_by_type.get(wt, 0) + 1
        if "wonder" not in cells[k]["features"]:
            cells[k]["features"].append("wonder")
        wonders_out.append({"id": f"w{i + 1:03d}", "name": name, "type": wt, "xy": [round(x, 1), round(y, 1)],
                            "cell": [cells[k]["q"], cells[k]["r"]], "rule": WONDER_RULES[wt], "rank": rank_by_type[wt],
                            "source": "演示假数据（mock_data.py）", "mock": True})

    # 省级统计
    prov_out = []
    for code, name, pts, w, pop, gdp in PROVINCES:
        mine = [cells[k] for k in land_idx if cells[k]["prov"] == code]
        area = round(len(mine) * CELL_AREA)
        if mine:
            cx = sum(c["x"] for c in mine) / len(mine); cy = sum(c["y"] for c in mine) / len(mine)
        else:
            cx, cy = proj(*pts[0])
        if pop is None:
            stats = {k: None for k in ["population_wan", "gdp_yi", "gdp_per_capita_yuan", "primary_share",
                                       "secondary_share", "tertiary_share", "urbanization_rate",
                                       "disposable_income_per_capita_yuan", "college_per_100k"]}
        else:
            pc = gdp / pop * 1e4
            tert = round(min(88, max(42, 40 + (pc - 60000) / 3000 + rng.uniform(-3, 3))), 1)
            prim = round(min(22, max(0.1, 14 - (pc - 50000) / 7000 + rng.uniform(-1.5, 1.5))), 1)
            sec = round(100 - tert - prim, 1)
            stats = {"population_wan": pop, "gdp_yi": gdp, "gdp_per_capita_yuan": round(pc),
                     "primary_share": prim, "secondary_share": sec, "tertiary_share": tert,
                     "urbanization_rate": round(min(92, max(36, 45 + (pc - 50000) / 2500 + rng.uniform(-3, 3))), 1),
                     "disposable_income_per_capita_yuan": round(pc * rng.uniform(0.36, 0.46)),
                     "college_per_100k": round(min(42000, max(9000, 11000 + (pc - 60000) * 0.12 + rng.uniform(-1500, 1500))))}
        stats["area_km2"] = area
        prov_out.append({"adcode": code, "name": name, "centroid_xy": [round(cx, 1), round(cy, 1)], "stats": stats,
                         "sources": [{"name": "演示假数据（mock_data.py）", "url": ""}], "mock": True})

    # 线要素：国界（轮廓）、省界（相邻格不同省的六边形公共边）、河流、南海诸岛
    border = [proj_line(MAINLAND + [MAINLAND[0]]), proj_line(HAINAN + [HAINAN[0]]), proj_line(TAIWAN + [TAIWAN[0]])]
    corners = [(SIZE * math.cos(math.radians(30 + 60 * i)), SIZE * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    # 邻居方向 -> 公共边的两个角点（pointy-top，y 向北）
    nb = {(1, 0): (5, 0), (0, 1): (0, 1), (-1, 1): (1, 2), (-1, 0): (2, 3), (0, -1): (3, 4), (1, -1): (4, 5)}
    prov_lines = []
    for k in land_idx:
        c = cells[k]
        for (dq, dr), (a, b) in nb.items():
            if dq < 0 or (dq == 0 and dr < 0):
                continue  # 每条边只记一次
            kk = key.get((c["q"] + dq, c["r"] + dr))
            if kk is None:
                continue
            o = cells[kk]
            if o["prov"] is None or o["prov"] == c["prov"]:
                continue
            p1 = [round(c["x"] + corners[a][0], 1), round(c["y"] + corners[a][1], 1)]
            p2 = [round(c["x"] + corners[b][0], 1), round(c["y"] + corners[b][1], 1)]
            prov_lines.append([p1, p2])
    bx0, by0 = proj(106.0, 25.5); bx1, by1 = proj(123.5, 3.0)
    nanhai = {
        "bbox": [round(min(bx0, bx1), 1), round(min(by0, by1), 1), round(max(bx0, bx1), 1), round(max(by0, by1), 1)],
        "lines": [proj_line(d) for d in NANHAI_DASHES],
        "islands": [{"name": nm, "xy": [round(v, 1) for v in proj(lo, la)]} for nm, lo, la in NANHAI_ISLANDS],
        "label": "南海诸岛",
    }
    layers = {"mock": True, "provinces": prov_lines, "border": border, "nanhai_inset": nanhai,
              "rivers": [{"name": nm, "coords": pl} for nm, pl in river_lines.items()]}

    lenses = build_lenses()
    sources = [
        {"domain": "全部", "name": "演示假数据", "org": "scripts/mock_data.py", "url": "", "year": 2026,
         "note": "仅用于跑通页面外壳，所有数值、轮廓与设施均为近似或随机生成，不代表真实统计。数据管线完成后整体替换。"},
        {"domain": "地图要素", "name": "国界、省界、河流、南海诸岛（示意）", "org": "scripts/mock_data.py", "url": "", "year": 2026,
         "note": "用少量经纬度点手工近似，仅示意，不可用于正式出图。"},
    ]
    grid = {"hex_km": HEX_KM, "projection": "albers_china", "origin": list(ORIGIN), "mock": True,
            "proj4": PROJ, "cells": cells}

    def dump(name, obj):
        p = out_dir / name
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        print(f"{name}: {p.stat().st_size / 1024:.0f} KB")

    dump("grid.json", grid)
    dump("provinces.json", prov_out)
    dump("cities.json", cities_out)
    dump("wonders.json", wonders_out)
    dump("layers.json", layers)
    dump("lenses.json", lenses)
    dump("sources.json", sources)
    n_land = len(land_idx)
    print(f"cells={len(cells)} land={n_land} sea={len(cells) - n_land} provinces={len(prov_out)} "
          f"cities={len(cities_out)} wonders={len(wonders_out)} prov_edges={len(prov_lines)}")
    missing = [p["name"] for p in prov_out if p["stats"]["area_km2"] == 0]
    if missing:
        print("警告：以下省级单元没有格子：", missing)


def build_lenses():
    seq_blue = ["#16212c", "#1f3d52", "#2d6272", "#4f8f8a", "#8bbf96", "#d9e5a6"]
    seq_gold = ["#211b12", "#4a3818", "#7f5a1c", "#b88424", "#e2b440", "#fbe08c"]
    seq_violet = ["#1b1d2e", "#2e3563", "#4a5a96", "#7484c0", "#a9b4dd", "#dfe4f5"]
    seq_teal = ["#18232a", "#1f4048", "#2b6668", "#4b9187", "#87bba6", "#d1e6cf"]
    seq_rose = ["#221a22", "#43283f", "#6d3d5f", "#9c5d7d", "#c88ea2", "#efcfd3"]
    hyps = ["#4f7d56", "#8fa86a", "#c2b47a", "#b08f68", "#8c7666", "#b9b4b2", "#f2f2f2"]
    return [
        {"id": "terrain", "name": "地形", "field": "terrain", "unit": "", "scale": "category", "palette": None, "legend": None,
         "description": "按地形大类上色，并叠加土地覆盖的色调（耕地偏黄绿、城镇偏灰）。"},
        {"id": "elevation", "name": "海拔", "field": "elev_m", "unit": "米", "scale": "linear", "palette": hyps,
         "legend": {"domain": [0, 6000]}, "description": "每格的平均海拔，等高色带从低地绿到雪线白。"},
        {"id": "pop_density", "name": "人口密度", "field": "pop_density", "unit": "人/平方公里", "scale": "log", "palette": seq_blue,
         "legend": {"domain": [1, 3000]}, "description": "每格分摊人口除以格子面积，对数色阶。"},
        {"id": "gdp", "name": "GDP（金币）", "field": "gdp", "unit": "亿元/格", "scale": "log", "palette": seq_gold,
         "legend": {"domain": [0.5, 2000]}, "description": "把地区生产总值按人口与城市分布分摊到每格，越亮金币越多。"},
        {"id": "gdp_pc", "name": "人均 GDP", "field": "pref.gdp_per_capita_yuan", "unit": "元", "scale": "linear", "palette": seq_violet,
         "legend": {"domain": [20000, 200000]}, "description": "所在地级市的人均地区生产总值；缺地级数据时退回省级。"},
        {"id": "tertiary", "name": "第三产业占比", "field": "pref.tertiary_share", "unit": "%", "scale": "linear", "palette": seq_teal,
         "legend": {"domain": [35, 85]}, "description": "所在地级市第三产业增加值占 GDP 的比重；缺地级数据时退回省级。"},
        {"id": "secondary", "name": "第二产业占比", "field": "prov.secondary_share", "unit": "%", "scale": "linear", "palette": seq_rose,
         "legend": {"domain": [15, 55]}, "description": "所在省份第二产业增加值占 GDP 的比重。"},
        {"id": "urban", "name": "城镇化率", "field": "prov.urbanization_rate", "unit": "%", "scale": "linear", "palette": seq_teal,
         "legend": {"domain": [35, 92]}, "description": "所在省份城镇常住人口占常住总人口的比重。"},
        {"id": "income", "name": "人均可支配收入", "field": "prov.disposable_income_per_capita_yuan", "unit": "元", "scale": "linear",
         "palette": seq_gold, "legend": {"domain": [20000, 90000]}, "description": "所在省份居民人均可支配收入。"},
        {"id": "college", "name": "大学学历人口", "field": "prov.college_per_100k", "unit": "人/10万人", "scale": "linear",
         "palette": seq_violet, "legend": {"domain": [9000, 42000]}, "description": "所在省份每 10 万人中拥有大学（大专及以上）文化程度的人数。"},
        {"id": "universities", "name": "高校", "field": "features:university", "unit": "", "scale": "category", "palette": None,
         "legend": None, "description": "标出有较多高校的格子；点城市可看高校数与双一流数量。"},
        {"id": "transport", "name": "交通", "field": "features:airport|port|rail_hub", "unit": "", "scale": "category", "palette": None,
         "legend": None, "description": "机场、港口与高铁枢纽所在的格子。"},
        {"id": "energy", "name": "能源", "field": "features:power", "unit": "", "scale": "category", "palette": None, "legend": None,
         "description": "大型电站所在的格子（演示数据为随机布点）。"},
        {"id": "wonders", "name": "奇观", "field": "features:wonder", "unit": "", "scale": "category", "palette": None, "legend": None,
         "description": "按公开名录与规则评选出的奇观，规则见奇观列表。"},
        {"id": "clusters", "name": "城市群", "field": "city.clusters", "unit": "", "scale": "category", "palette": None, "legend": None,
         "description": "按国家规划的城市群给地级市上色，未纳入城市群的地区为灰色。"},
        {"id": "specialty", "name": "特色城区", "field": "city.specialty", "unit": "", "scale": "category", "palette": None,
         "legend": None, "description": "每个地级市按产业特长归入一种特色城区，点城市可看依据。"},
        {"id": "landcover", "name": "土地覆盖", "field": "land", "unit": "", "scale": "category", "palette": None, "legend": None,
         "description": "按土地覆盖类型上色：耕地、林地、草地、裸地、城镇等。"},
    ]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法：mock_data.py <输出目录>")
    main(Path(sys.argv[1]))
