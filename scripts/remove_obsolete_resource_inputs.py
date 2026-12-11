"""Remove clean obsolete source records and installed payloads without current coverage."""
import argparse
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import sha


def remove(work, selection_path, obsolete, apply=False):
    assert work.parent == ROOT / 'output/validation'
    assert selection_path.is_relative_to(ROOT / 'output/validation')
    assert obsolete and OfficialSource().version not in obsolete
    work.mkdir(exist_ok=True)
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == OfficialSource().version
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')) - {''}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')) - {''}
    staged = set(subprocess.check_output(['git', 'diff', '--cached', '--name-only', '-z'], cwd=ROOT).decode().split('\0')) - {''}
    current = {r['path'] for r in selection['covered']}
    removal, pending = {}, []

    def choose(path, kind, expected=None):
        if path in dirty or path in staged or path + '.meta' in dirty:
            pending.append(dict(path=path, reason='Concurrent edit', kind=kind))
            return
        target = ROOT / path
        if path not in tracked or not target.is_file():
            return
        raw = target.read_bytes()
        if expected is not None and sha(raw) != expected:
            pending.append(dict(path=path, reason='Changed since source inventory', kind=kind))
            return
        removal[path] = dict(path=path, sha256=sha(raw), kind=kind, bytes=len(raw))

    for path in sorted(p for p in tracked if p.startswith('assets/reference/') and p.endswith('.json')):
        target = ROOT / path
        if not target.is_file():
            continue
        try:
            document = json.loads(target.read_bytes())
        except (ValueError, UnicodeError):
            continue
        if isinstance(document, dict) and any(document.get(k) in obsolete for k in
                ('manifest', 'source_manifest', 'source_version', 'version') if isinstance(document.get(k), str)):
            choose(path, 'obsolete_source_record')
    for row in selection['remaining']:
        path = row['path']
        if path in current or not any(h['manifest'] in obsolete for h in row['historical']):
            continue
        if any(h['receipt'] in dirty for h in row['historical']):
            pending.append(dict(path=path, reason='Concurrent source record', kind='obsolete_payload'))
            continue
        choose(path, 'obsolete_payload', row['sha256'])
        if path in removal:
            choose(path + '.meta', 'obsolete_payload_importer')
    for row in removal.values():
        resolved = (ROOT / row['path']).resolve()
        assert resolved.is_relative_to(ROOT) and row['path'].startswith(('assets/reference/', 'unity/Assets/'))
        assert sha(resolved.read_bytes()) == row['sha256']
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == head
    plan = dict(manifest=OfficialSource().version, head=head,
        selection_sha256=sha(selection_path.read_bytes()), removal=list(removal.values()), pending=pending,
        current_covered_resources_preserved=len(current),
        operation='Remove clean obsolete source documents and installed old payloads with no current coverage. No resource payload backup is created. Reintroduce only previously installed resources from selected current official inputs; the temporary selection remains outside committed runtime assets.')
    (work / 'removal-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Removal files:', len(removal), 'payloads:', sum(r['kind'] == 'obsolete_payload' for r in removal.values()),
          'source records:', sum(r['kind'] == 'obsolete_source_record' for r in removal.values()),
          'concurrent:', len(pending), flush=True)
    if not apply:
        return
    for row in removal.values():
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    for row in removal.values():
        (ROOT / row['path']).unlink()
    assert all(not (ROOT / path).exists() for path in removal)
    (work / 'removed-paths.nul').write_bytes(('\0'.join(removal) + '\0').encode())
    print('Removed selected obsolete files; current covered resources and concurrent work preserved.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--obsolete-manifests', nargs='+', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    remove(args.work.resolve(), args.selection.resolve(), set(args.obsolete_manifests), args.apply)
