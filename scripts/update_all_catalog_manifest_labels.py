"""Switch runtime catalog manifest labels to the fixed 911 source."""
import hashlib
import json
from pathlib import Path

from official_source import ROOT

VERSIONS = {'854_156383', '864_156496', '871_156598', '881_156673', '884_156692'}
RECEIPT = 'assets/reference/current-catalog-manifest-labels-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    changed = []
    for path in sorted((ROOT / 'unity/Assets').rglob('catalog.json')):
        raw = path.read_bytes()
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            continue
        version = document.get('manifest')
        if version not in VERSIONS:
            continue
        document['manifest'] = '911_156995'
        updated = json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode()
        assert updated != raw and json.loads(updated)['manifest'] == '911_156995', path
        path.write_bytes(updated)
        changed.append(dict(path=path.relative_to(ROOT).as_posix(), previous_manifest=version,
            previous_sha256=sha(raw), sha256=sha(updated), bytes=len(updated)))
    result = dict(format=1, manifest='911_156995', changed=changed,
        operation='Switch runtime catalog manifest labels for all existing catalogs carrying 854_156383, 864_156496, 871_156598, 881_156673 or 884_156692 to the fixed 911_156995 source. Preserve catalog structure and resource payloads; the label update is configuration-only. Historical source receipts remain separate audit evidence.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated catalog labels:', len(changed), flush=True)


if __name__ == '__main__':
    main()
