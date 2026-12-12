"""One-time, optional photo setup. No profile data is transmitted."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1] / 'public' / 'campus'
manifest = json.loads((root / 'manifest.json').read_text())

def jpeg(data):
    return len(data) > 1000 and data.startswith(b'\xff\xd8\xff') and data.rstrip().endswith(b'\xff\xd9')

def download(item):
    dest = root / (item['key'] + '.jpg')
    if dest.exists() and jpeg(dest.read_bytes()):
        return True, f"{item['name']}: cached"
    try:
        req = Request(item['original'], headers={'User-Agent': 'ScholarPathAcademicDemo/0.2 (local university campus photos; Wikimedia Commons attribution)'})
        with urlopen(req, timeout=30) as res:
            data = res.read(18_000_001)
        if len(data) > 18_000_000 or not jpeg(data):
            raise ValueError('Response is not a valid-size JPEG')
        tmp = dest.with_suffix('.part')
        tmp.write_bytes(data)
        tmp.replace(dest)
        return True, f"{item['name']}: downloaded ({len(data):,} bytes)"
    except Exception as exc:
        return False, f"{item['name']}: unavailable ({exc}); source: {item['source']}"

if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(download, manifest))
    for _, line in results:
        print(line)
    count = sum(ok for ok, _ in results)
    print(f'{count}/{len(results)} campus photos available locally. Missing photos use institution-name fallback.')
    raise SystemExit(0 if count == len(results) else 1)
