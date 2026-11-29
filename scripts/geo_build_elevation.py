"""Mosaic CGIAR SRTM 90m v4.1 tiles -> elevation.tif on 1/60 deg grid (lon 73-136, lat 3-54), average resampling.
Usage: python -I geo_build_elevation.py <srtm_zip_dir> <out_tif>"""
import sys, os, glob, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
src_dir, out = sys.argv[1], sys.argv[2]
RES = 1 / 60; W0, E0, S0, N0 = 73.0, 136.0, 3.0, 54.0
w, h = round((E0 - W0) / RES), round((N0 - S0) / RES)
tr = from_origin(W0, N0, RES, RES)
ND = -32768
dst = np.full((h, w), np.nan, np.float32)
for z in sorted(glob.glob(os.path.join(src_dir, "srtm_*.zip"))):
    name = os.path.basename(z)[:-4]
    with rasterio.open(f"/vsizip/{z}/{name}.tif") as s:
        a = s.read(1).astype(np.float32)
        a[a <= -32000] = np.nan  # SRTM nodata (-32768) = ocean / outside coverage
        tmp = np.full((h, w), np.nan, np.float32)
        reproject(a, tmp, src_transform=s.transform, src_crs="EPSG:4326", src_nodata=np.nan,
                  dst_transform=tr, dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.average)
        m = ~np.isnan(tmp); dst[m] = tmp[m]
        print(name, int(m.sum()), flush=True)
outa = np.where(np.isnan(dst), ND, np.round(dst)).astype(np.int16)
prof = dict(driver="GTiff", dtype="int16", width=w, height=h, count=1, crs="EPSG:4326", transform=tr,
            nodata=ND, compress="deflate", predictor=2, tiled=True, blockxsize=256, blockysize=256)
with rasterio.open(out, "w", **prof) as d:
    d.write(outa, 1)
    d.update_tags(source="CGIAR-CSI SRTM 90m DEM v4.1 (mirror: storage.googleapis.com/earthengine-public/srtm90v4)",
                  units="metres above EGM96 geoid", resampling="average of 3-arcsec cells to 60 arcsec",
                  nodata_meaning="ocean / no SRTM coverage")
print("written", out, w, h)
