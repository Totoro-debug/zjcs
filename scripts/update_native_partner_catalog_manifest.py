"""Switch the already-current NativePartners catalog compatibility label to 911."""
import hashlib
import json
from pathlib import Path

from official_source import ROOT

CATALOG = 'unity/Assets/Official/Combat/NativePartners/catalog.json'
OLD = '16fb18038440cdbec323c9d727e3192bedec7fe47bf181633b1851e37747b918'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    path = ROOT / CATALOG
    raw = path.read_bytes()
    document = json.loads(raw)
    assert document['manifest'] == '884_156692'
    document['manifest'] = '911_156995'
    updated = json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode()  # catalog is one-line JSON
    assert sha(raw) == OLD and b'"manifest":"884_156692"' in raw
    new_hash = sha(updated)
    path.write_bytes(updated)
    changed = []
    for receipt in sorted((ROOT / 'assets/reference').rglob('*.json')):
        before = receipt.read_bytes()
        if OLD.encode() not in before:
            continue
        after = before.replace(OLD.encode(), new_hash.encode())
        assert after != before
        receipt.write_bytes(after)
        changed.append(dict(path=receipt.relative_to(ROOT).as_posix(), previous_sha256=sha(before), sha256=sha(after)))
    result = dict(format=1, manifest='911_156995', catalog=CATALOG,
        previous_catalog_sha256=OLD, catalog_sha256=new_hash, updated_receipts=changed,
        operation='The NativePartners catalog payload and all used resources were already authenticated by current 911 receipts. Replace its remaining 884 compatibility label and update every current receipt that stores the catalog hash. No resource conversion or payload rewrite.')
    out = ROOT / 'assets/reference/battle-animation/current-native-partners-catalog-manifest-source-manifest.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated NativePartners catalog and receipts:', len(changed), flush=True)


if __name__ == '__main__':
    main()
