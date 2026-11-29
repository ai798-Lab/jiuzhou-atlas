"""Point-sample GLAD GLCLU 2020 (v2, 30m, 10x10deg tiles, 665MB each) via HTTP range reads.
Takes every STRIDE-th row/column (nearest neighbour; STRIDE=40 -> 0.01 deg) without downloading whole tiles.
Saves one small GeoTIFF per tile.  Usage: python -I geo_fetch_glad_lc.py <out_dir> [stride]"""
import sys, os, numpy as np, rasterio, requests, time
from rasterio.windows import Window
from rasterio.transform import from_origin
from concurrent.futures import ThreadPoolExecutor
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
STRIDE = int(sys.argv[2]) if len(sys.argv) > 2 else 40
BASE = "https://storage.googleapis.com/earthenginepartners-hansen/GLCLU2000-2020/v2/2020/"
tiles = [f"{lat:02d}N_{lon:03d}E" for lat in (60, 50, 40, 30, 20, 10) for lon in range(70, 140, 10)]
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_CHUNK_SIZE=16384, GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=2)
def job(t):
    dst = os.path.join(out, f"{t}_s{STRIDE}.tif")
    if os.path.exists(dst): return t, "exists"
    if requests.head(BASE + t + ".tif", timeout=60).status_code != 200: return t, "missing"
    t0 = time.time()
    with rasterio.Env(**ENV):
        with rasterio.open("/vsicurl/" + BASE + t + ".tif") as s:
            W, H = s.width, s.height; off = STRIDE // 2
            rows = range(off, H, STRIDE)
            arr = np.zeros((len(rows), len(range(off, W, STRIDE))), np.uint8)
            for i, r in enumerate(rows):
                for k in range(5):
                    try:
                        arr[i] = s.read(1, window=Window(0, r, W, 1))[0, off::STRIDE]; break
                    except Exception as e:
                        time.sleep(3)
                else:
                    raise RuntimeError(f"{t} row {r} failed")
            a = s.transform
    tr = from_origin(a.c, a.f, a.a * STRIDE, -a.e * STRIDE)
    prof = dict(driver="GTiff", dtype="uint8", width=arr.shape[1], height=arr.shape[0], count=1,
                crs="EPSG:4326", transform=tr, nodata=255, compress="deflate")
    with rasterio.open(dst + ".part", "w", **prof) as d: d.write(arr, 1)
    os.replace(dst + ".part", dst)
    return t, f"ok {time.time()-t0:.0f}s"
with ThreadPoolExecutor(14) as ex:
    for t, st in ex.map(job, tiles): print(t, st, flush=True)
