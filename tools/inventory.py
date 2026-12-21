"""Build a private, inert inventory without extracting or running archive code."""
from fieldbook import ROOT
import hashlib, json, re, sys, zipfile
from pathlib import Path
from collections import Counter
from html.parser import HTMLParser

class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.count = Counter()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'form': self.count['forms'] += 1
        if tag == 'script' and a.get('src'): self.count['scripts'] += 1
        if tag == 'iframe': self.count['frames'] += 1

def inventory(path):
    rows = []
    with zipfile.ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist()) > 64*1024**2:
            raise ValueError('Archive exceeds 64 MiB inspection limit')
        for f in z.infolist():
            if f.is_dir(): continue
            data = z.read(f)
            html = f.filename.lower().endswith('.html')
            parser = Audit()
            if html:
                parser.feed(data.decode('utf8','replace'))
                parser.close()
            rows.append(dict(path=f.filename, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                group='Streams' if f.filename.startswith('tools/video/') else 'Pages' if html else 'Assets',
                opens=len(re.findall(rb'window\.open\s*\(',data)) if html else 0,
                forms=parser.count['forms'], scripts=parser.count['scripts'], frames=parser.count['frames']))
    return dict(archive=hashlib.sha256(path.read_bytes()).hexdigest(), files=rows)

if __name__ == '__main__':
    report=inventory(Path(sys.argv[1]))
    (ROOT / 'inventory.js').write_text('const audit = '+json.dumps(report,indent=1)+';\n', encoding='utf8')
    print(Counter(x['group'] for x in report['files']))
    print({k:sum(x[k] for x in report['files']) for k in ['forms','opens','scripts','frames']})
