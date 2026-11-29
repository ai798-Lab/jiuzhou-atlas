"""List CGIAR SRTM 90m v4.1 tiles on GCS earthengine-public covering bbox lon 73-136, lat 3-54.
Usage: python -I geo_list_srtm.py <out_list_txt>"""
import sys, requests, re
keys = {}; token = None
while True:
    params = {"prefix": "srtm90v4/", "max-keys": 1000}
    if token: params["marker"] = token
    t = requests.get("https://storage.googleapis.com/earthengine-public", params=params, timeout=60).text
    ks = re.findall(r"<Key>(.*?)</Key><Generation>.*?<Size>(\d+)</Size>", t, re.S)
    if not ks:
        ks = [(k, s) for k, s in re.findall(r"<Key>([^<]*)</Key>.*?<Size>(\d+)</Size>", t, re.S)]
    for k, s in ks: keys[k] = int(s)
    if "<IsTruncated>true</IsTruncated>" in t: token = ks[-1][0]
    else: break
sel = []
for k, s in keys.items():
    m = re.match(r"srtm90v4/srtm_(\d\d)_(\d\d)\.zip$", k)
    if not m: continue
    x, y = int(m.group(1)), int(m.group(2))
    lon0 = -180 + (x - 1) * 5; lat1 = 60 - (y - 1) * 5
    if lon0 + 5 > 73 and lon0 < 136 and lat1 > 3 and lat1 - 5 < 54:
        sel.append((k, s))
open(sys.argv[1], "w").write("\n".join("https://storage.googleapis.com/earthengine-public/" + k for k, _ in sorted(sel)) + "\n")
print(len(keys), "total;", len(sel), "selected;", sum(s for _, s in sel) / 1e6, "MB; max", max(s for _, s in sel) / 1e6)
