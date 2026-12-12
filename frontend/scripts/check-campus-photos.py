"""Check local campus assets; exact university manifest, no external calls."""
from pathlib import Path
import json
root = Path(__file__).resolve().parents[1] / 'public' / 'campus'
manifest = json.loads((root / 'manifest.json').read_text())
valid = 0
for item in manifest:
    file = root / (item['key'] + '.jpg')
    try:
        data = file.read_bytes()
        ok = len(data) > 1000 and data.startswith(b'\xff\xd8\xff') and data.rstrip().endswith(b'\xff\xd9')
    except OSError:
        ok = False
    valid += int(ok)
    print(f"{'OK' if ok else 'MISSING / INVALID'}: {item['name']} — {file.name}")
print(f'{valid}/{len(manifest)} local JPEG files passed the signature check; actual image decoding is checked by the browser.')
raise SystemExit(0 if valid == len(manifest) else 1)
