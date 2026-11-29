"""对已下载但正文过短的公报网页，跟进页面里的附件（pdf/doc/docx），下载后转文本再抽取。
用法: python -I econ_follow_attach.py <raw_dir> <out_jsonl> <adcode,...>
附件存放在 raw_dir/<adcode>/att_*；doc/docx 用 macOS textutil 转文本（只读转换）。
"""
import sys, os, re, json, glob, subprocess, hashlib
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import extract, UA
from econ_reextract import text as doc_text

raw, outp, only = sys.argv[1], sys.argv[2], sys.argv[3].split(',')
fo = open(outp, 'a', encoding='utf-8')
def base_url(d, fp):
    # 从 search.txt 找出与该文件对应的 URL：文件名是 URL 的 md5 前缀
    h = os.path.basename(fp)[4:14]
    for s in glob.glob(os.path.join(d, 'search*.txt')):
        for u in re.findall(r'https?://\S+', open(s, encoding='utf-8', errors='ignore').read()):
            if hashlib.md5(u.encode()).hexdigest()[:10] == h:
                return u
    return None
for ad in only:
    d = os.path.join(raw, ad)
    best = None
    for fp in sorted(glob.glob(os.path.join(d, 'doc_*.html'))):
        html = open(fp, 'rb').read().decode('utf-8', 'ignore')
        bu = base_url(d, fp)
        if not bu: continue
        links = re.findall(r'(?:href|src)=["\']([^"\']+\.(?:pdf|PDF|docx?|DOCX?|wps))["\']', html)
        for ln in links[:3]:
            u = urljoin(bu, ln)
            ext = os.path.splitext(u)[1].lower()
            out = os.path.join(d, 'att_' + hashlib.md5(u.encode()).hexdigest()[:10] + ext)
            if not os.path.exists(out):
                subprocess.run(['curl', '-sL', '-m', '90', '-A', UA, '--max-filesize', '80000000', '-o', out, u], capture_output=True)
            if not os.path.exists(out) or os.path.getsize(out) < 1000: continue
            head = open(out, 'rb').read(8)
            if head[:4] == b'%PDF':
                subprocess.run(['pdftotext', '-layout', out, out + '.txt'], capture_output=True)
            else:
                subprocess.run(['textutil', '-convert', 'txt', '-output', out + '.txt', out], capture_output=True)
            if not os.path.exists(out + '.txt'): continue
            t = open(out + '.txt', encoding='utf-8', errors='ignore').read()
            ex = extract(t)
            if ex and (best is None or len(ex) > len(best) - 4):
                best = dict(adcode=ad, url=u, title='附件:' + os.path.basename(u), src='attachment', file=os.path.basename(out), **ex)
            if ex.get('gdp_yi') and ex.get('pop_wan'): break
        if best and best.get('gdp_yi') and best.get('pop_wan'): break
    if best:
        fo.write(json.dumps(best, ensure_ascii=False) + '\n'); fo.flush()
    print(ad, best and best.get('gdp_yi'), best and best.get('pop_wan'), best and best.get('url', '')[:80], flush=True)
