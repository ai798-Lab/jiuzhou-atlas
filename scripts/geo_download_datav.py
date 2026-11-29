"""Download DataV GeoAtlas national + provincial _full boundary JSONs.
Usage: python -I geo_download_datav.py <out_dir>"""
import sys, os, json, time, requests
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0"}
BASE = "https://geo.datav.aliyun.com/areas_v3/bound/"
def get(name):
    p = os.path.join(out, name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return json.load(open(p, encoding="utf-8"))
    for i in range(4):
        try:
            r = requests.get(BASE + name, headers=H, timeout=60)
            if r.status_code == 200:
                open(p, "wb").write(r.content); time.sleep(0.3)
                return r.json()
            print("HTTP", r.status_code, name)
        except Exception as e:
            print("err", name, e)
        time.sleep(2)
    return None
nat = get("100000_full.json")
get("100000.json")
for f in nat["features"]:
    ad = f["properties"].get("adcode")
    if not isinstance(ad, int): continue
    lvl = f["properties"].get("level")
    print(ad, f["properties"].get("name"), lvl, f["properties"].get("childrenNum"))
    if f["properties"].get("childrenNum"):
        get(f"{ad}_full.json")
    get(f"{ad}.json")
print("done")
