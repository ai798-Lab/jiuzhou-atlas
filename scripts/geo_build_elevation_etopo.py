"""Assemble ETOPO 2022 60s surface elevation OPeNDAP chunks (.dods, DAP2 binary) -> elevation.tif
Grid: 1/60 deg cell-registered, lon 73-136E, lat 3-54N, EPSG:4326, int16 metres (EGM2008 heights; bathymetry negative).
Usage: python -I geo_build_elevation_etopo.py <dods_chunk_dir> <out_tif>"""
import sys, os, glob, re, numpy as np, rasterio
from rasterio.transform import from_origin
src, out = sys.argv[1], sys.argv[2]
I0, I1, J0, J1 = 5580, 8639, 15180, 18959
W, H = J1 - J0 + 1, I1 - I0 + 1
arr = np.full((H, W), np.nan, np.float32)
files = sorted(glob.glob(os.path.join(src, "z_*_*.dods")))
for fn in files:
    a, b = map(int, re.findall(r"z_(\d+)_(\d+)\.dods", os.path.basename(fn))[0])
    raw = open(fn, "rb").read()
    k = raw.index(b"\nData:\n") + 7
    n1, n2 = np.frombuffer(raw[k:k + 8], ">u4")
    n = (b - a + 1) * W
    assert n1 == n2 == n, (fn, n1, n)
    z = np.frombuffer(raw[k + 8:k + 8 + 4 * n], ">f4").reshape(b - a + 1, W)
    lat_rows = slice(a - I0, b - I0 + 1)
    arr[lat_rows] = z
assert not np.isnan(arr).any(), "missing chunks"
arr[arr <= -99990] = np.nan
north_up = arr[::-1]  # source lat ascending (south->north)
ND = -32768
outa = np.where(np.isnan(north_up), ND, np.round(north_up)).astype(np.int16)
tr = from_origin(73.0, 54.0, 1 / 60, 1 / 60)
prof = dict(driver="GTiff", dtype="int16", width=W, height=H, count=1, crs="EPSG:4326", transform=tr,
            nodata=ND, compress="deflate", predictor=2, tiled=True, blockxsize=256, blockysize=256)
with rasterio.open(out, "w", **prof) as d:
    d.write(outa, 1)
    d.update_tags(source="NOAA NCEI ETOPO 2022 v1, 60 arc-second surface elevation (ETOPO_2022_v1_60s_N90W180_surface.nc), subset via THREDDS OPeNDAP",
                  units="metres, EGM2008 height; negative = below sea level (bathymetry included)",
                  license="NOAA/NCEI data: public domain (US Government work); cite NOAA NCEI 2022, doi:10.25921/fd45-gt74",
                  resampling="none (native 60 arc-second cells)")
print("written", out, W, H, "chunks", len(files), "nodata cells", int((outa == ND).sum()))
