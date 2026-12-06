"""Add real .asmref-owned source directories omitted from a focused snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repair(work, snapshot):
    work, snapshot = work.resolve(), snapshot.resolve()
    assert work.parent == snapshot.parent == (ROOT / 'output/validation').resolve()
    source, project = snapshot / 'source/unity', work / 'focused-unity'
    overlay_path = work / 'focused-currency-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    assert not overlay.get('asmref_repair') and Path(overlay['project']).resolve() == project
    selected = set(overlay['assemblies'])
    guid_map = {}
    with (work / 'snapshot-guid-index.txt').open(encoding='utf8') as stream:
        for line in stream:
            path, guid = line.rstrip('\n\r').rsplit(':guid: ', 1)
            guid_map[guid] = path[:-5].replace('\\', '/')
    names = subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.asmref'], cwd=source).decode().splitlines()
    copied = {}
    for name in names:
        path = source / name
        reference = json.loads(path.read_text('utf-8-sig'))['reference']
        assert reference.startswith('GUID:') and reference[5:] in guid_map
        assembly = source / guid_map[reference[5:]]
        if json.loads(assembly.read_text('utf-8-sig'))['name'] not in selected:
            continue
        for item in (path, *path.parent.rglob('*.cs')):
            relative = item.relative_to(source)
            target = project / relative
            assert not target.exists(), target
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            meta = Path(str(item) + '.meta')
            if meta.exists():
                shutil.copy2(meta, Path(str(target) + '.meta'))
            copied[relative.as_posix()] = sha(item)
    assert copied and any(p.endswith('.asmref') for p in copied)
    overlay['asmref_repair'] = copied
    overlay['asset_paths'] = sorted(set(overlay['asset_paths']) | set(copied))
    overlay['asset_count'] = len(overlay['asset_paths'])
    overlay_path.write_text(json.dumps(overlay, indent=2) + '\n', encoding='utf8')
    print('Restored source files from selected Unity assembly references:', len(copied), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    args = parser.parse_args()
    repair(args.work, args.snapshot)
