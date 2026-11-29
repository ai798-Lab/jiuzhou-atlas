"""Fetch ETOPO 2022 60-arcsec surface elevation subset (lon 73-136, lat 3-54) from NOAA NCEI THREDDS OPeNDAP,
in row chunks (DAP2 binary .dods), parallel with retries. Saves raw .dods chunk responses unchanged.
Usage: python -I geo_fetch_etopo.py <out_dir>"""
import sys, os, time, requests
from concurrent.futures import ThreadPoolExecutor
out = sys.argv[1]
B = "https://www.ngdc.noaa.gov/thredds/dodsC/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc"
I0, I1 = 5580, 8639  # lat rows (ascending from -90, cell centres): 3N .. 54N
J0, J1 = 15180, 18959  # lon cols: 73E .. 136E
STEP = 10
def get(i):
    a, b = i, min(i + STEP - 1, I1)
    fn = os.path.join(out, f"z_{a}_{b}.dods")
    if os.path.exists(fn) and os.path.getsize(fn) > (b - a + 1) * (J1 - J0 + 1) * 4: return fn, "cached"
    for k in range(4):
        try:
            r = requests.get(f"{B}.dods?z[{a}:1:{b}][{J0}:1:{J1}]", timeout=300)
            r.raise_for_status()
            if len(r.content) > (b - a + 1) * (J1 - J0 + 1) * 4:
                open(fn, "wb").write(r.content); return fn, "ok"
        except Exception as e:
            print("retry", a, k, e, flush=True); time.sleep(20)
    return fn, "FAILED"
with ThreadPoolExecutor(3) as ex:
    for fn, st in ex.map(get, range(I0, I1 + 1, STEP)): print(os.path.basename(fn), st, flush=True)
r = requests.get(f"{B}.ascii?lat[{I0}:1:{I0}]", timeout=120); print(r.text[-200:])
r = requests.get(f"{B}.ascii?lon[{J0}:1:{J0}]", timeout=120); print(r.text[-200:])
