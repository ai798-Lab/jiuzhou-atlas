"""预告片导出：Playwright 无界面逐帧 seek + 截图（30fps，确定性，不受实时掉帧影响），管道送 ffmpeg 编 H.264。
同时导出关键帧 PNG（v2 前缀）。端口 8500，关缓存；结束关浏览器和服务器。
用法：python3 -I export.py <输出目录>
"""
import sys, subprocess, threading, functools, http.server, socketserver, pathlib, shutil

WEB = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FPS, DUR = 30, 30.0
KEY = {'01_title': 2.6, '02_terrain_plateau': 7.3, '03_terrain_texture': 9.6, '04_pop_density': 11.8, '05_gdp_yrd_plates': 15.0,
       '06_gdp_total': 16.6, '07_wonders': 21.6, '08_city_shenzhen': 26.6, '09_end': 29.8}
from playwright.sync_api import sync_playwright

class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store'); super().end_headers()
    def log_message(self, *a): pass

socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 8500), functools.partial(H, directory=str(WEB)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
mp4 = OUT / 'jiuzhou_trailer_30s.mp4'
ff = shutil.which('ffmpeg')
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1920, 'height': 1080})
        pg.goto('http://127.0.0.1:8500/trailer/index.html?export=1')
        pg.wait_for_function('window.__trailer && window.__trailer.ready', timeout=60000)
        clip = {'x': 0, 'y': 0, 'width': 1920, 'height': 1080}
        for name, t in KEY.items():
            pg.evaluate(f'window.__trailer.seek({t})')
            pg.screenshot(path=str(OUT / f'jiuzhou_trailer_v2_key_{name}.png'), clip=clip)
        proc = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'png', '-i', '-',
                                 '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(mp4)],
                                stdin=subprocess.PIPE)
        n = int(FPS * DUR)
        for k in range(n):
            pg.evaluate(f'window.__trailer.seek({k / FPS})')
            proc.stdin.write(pg.screenshot(clip=clip, type='png'))
            if k % 150 == 0: print('frame', k, '/', n, flush=True)
        proc.stdin.close(); proc.wait()
        b.close()
finally:
    srv.shutdown(); srv.server_close()
print('done', mp4)
