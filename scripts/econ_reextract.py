"""对已下载的公报原文重新跑字段抽取（不联网）。
用法: python -I econ_reextract.py <raw_dir> <in_jsonl> <out_jsonl>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import extract
from bs4 import BeautifulSoup
def text(fp):
    raw = open(fp, 'rb').read()
    if os.path.exists(fp + '.txt') and raw[:4] != b'%PDF':
        return open(fp + '.txt', encoding='utf-8', errors='ignore').read()
    if raw[:4] == b'%PDF':
        return open(fp + '.txt', encoding='utf-8', errors='ignore').read() if os.path.exists(fp + '.txt') else ''
    for e in ['utf-8', 'gb18030']:
        try:
            s = raw.decode(e); break
        except Exception:
            s = raw.decode('utf-8', 'ignore')
    b = BeautifulSoup(s, 'html.parser')
    for x in b(['script', 'style']): x.decompose()
    return b.get_text('\n')
def main():
  R, inp, outp = sys.argv[1:4]
  out = []
  for l in open(inp, encoding='utf-8'):
      d = json.loads(l)
      fp = os.path.join(R, d['adcode'], d.get('file') or '_')
      if d.get('file') and os.path.exists(fp):
          ex = extract(text(fp))
          keep = {k: v for k, v in d.items() if k in ('adcode', 'name', 'url', 'title', 'src', 'file', 'candidates')}
          # 保留原先由摘要补齐的字段
          for k, v in d.items():
              if k not in keep and k not in ex and d.get('src', '').endswith('snippet'):
                  ex[k] = v
          keep.update(ex); d = keep
      out.append(d)
  with open(outp, 'w', encoding='utf-8') as f:
      for d in out: f.write(json.dumps(d, ensure_ascii=False) + '\n')
  print(len(out))

if __name__ == '__main__':
    main()
