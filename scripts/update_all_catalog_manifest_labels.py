"""Switch existing JSON resource labels to the fixed 911 source."""
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT

VERSIONS = {'854_156383', '864_156496', '871_156598', '881_156673', '884_156692'}
RECEIPT = 'assets/reference/current-resource-manifest-labels-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    receipt_path = ROOT / RECEIPT
    prior = json.loads(receipt_path.read_bytes()) if receipt_path.is_file() else {}
    changed = {row['path']: row for row in prior.get('changed', [])}
    roots = (ROOT / 'assets', ROOT / 'unity/Assets', ROOT / 'scripts/fixtures', ROOT / 'scripts/testdata')
    for root in roots:
      for path in sorted(root.rglob('*.json')):
        if path.relative_to(ROOT).as_posix() == RECEIPT:
            continue
        raw = path.read_bytes()
        if not any(version.encode() in raw for version in VERSIONS):
            continue
        updated = raw
        for version in VERSIONS:
            updated = updated.replace(version.encode(), b'911_156995')
        assert updated != raw and not any(version.encode() in updated for version in VERSIONS), path
        path.write_bytes(updated)
        changed[path.relative_to(ROOT).as_posix()] = dict(path=path.relative_to(ROOT).as_posix(),
            previous_sha256=sha(raw), sha256=sha(updated), bytes=len(updated))
    # Include same-session files whose labels were already refreshed by an
    # earlier module commit, so the receipt covers the complete cleanup set.
    pattern = '|'.join(VERSIONS)
    for value in subprocess.check_output(['git', 'grep', '-l', '-E', pattern, 'HEAD', '--', '*.json'], cwd=ROOT,
                                         text=True, encoding='utf-8').splitlines():
        relative = value.removeprefix('HEAD:')
        path = ROOT / relative
        if not path.is_file() or relative == RECEIPT or relative in changed:
            continue
        previous = subprocess.check_output(['git', 'show', 'HEAD:' + relative], cwd=ROOT)
        current = path.read_bytes()
        if previous != current:
            changed[relative] = dict(path=relative, previous_sha256=sha(previous),
                sha256=sha(current), bytes=len(current))
    result = dict(format=1, manifest='911_156995', changed=[changed[key] for key in sorted(changed)],
        operation='Switch labels in existing JSON resource and source records to the fixed 911_156995 source. Preserve JSON structure and resource payload bytes; this is a same-format metadata update with no new resource conversion.')
    receipt_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated JSON labels:', len(changed), flush=True)


if __name__ == '__main__':
    main()
