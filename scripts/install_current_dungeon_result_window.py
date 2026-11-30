"""Install the selected native result window; record full-flow checks separately."""
import argparse
import json
import os
import re
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from conversion_provenance import verify_recorded_source


def shared_outputs(proof):
    canonical = {}
    for name in ('current-window-source-manifest.json', 'current-room-source-manifest.json'):
        document = json.loads((ROOT / 'assets/reference/dungeon-ui' / name).read_bytes())
        for row in document['installed_outputs']:
            path = ROOT / row['path']
            if not row['path'].endswith('.meta') or not path.is_file() or not Path(str(path)[:-5]).is_file():
                continue
            tokens = re.findall(r'^guid: ([a-f0-9]{32})$', path.read_text('utf-8-sig'), re.M)
            if tokens:
                canonical[tokens[0]] = Path(str(path)[:-5])
    rows = {row['path']: row for row in proof['outputs']}
    selected, reused = [], []
    for row in proof['outputs']:
        if row['path'].endswith('.meta'):
            continue
        meta = rows[row['path'] + '.meta']
        token, = re.findall(r'^guid: ([a-f0-9]{32})$', (ROOT / meta['staged']['path']).read_text('utf-8-sig'), re.M)
        target = canonical.get(token)
        if target is not None and target != ROOT / row['path']:
            if target.read_bytes() != (ROOT / row['staged']['path']).read_bytes():
                raise ValueError('Shared current native dependency differs: ' + str(target))
            reused.append(dict(path=row['path'], canonical=identity(target), guid=token))
        else:
            selected.extend((row, meta))
    return selected, reused


def deduplicate(work):
    work = work_directory(work)
    proof = json.loads((work / 'current-dungeon-result-window/source-manifest.json').read_bytes())
    _, reused = shared_outputs(proof)
    receipt_path = ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    original = {row['path']: row for row in receipt['installed_outputs']}
    removed = []
    for row in reused:
        path = ROOT / row['path']
        if path.exists():
            if path.read_bytes() != (ROOT / row['canonical']['path']).read_bytes():
                raise ValueError('Preserve an independently changed duplicate')
            meta = Path(str(path) + '.meta')
            actual = meta.read_text('utf-8-sig')
            staged = next(r for r in proof['outputs'] if r['path'] == row['path'] + '.meta')
            expected = (ROOT / staged['staged']['path']).read_text('utf-8-sig')
            if re.sub(r'^guid: .*$', 'guid: GUID', actual, flags=re.M) != re.sub(r'^guid: .*$', 'guid: GUID', expected, flags=re.M):
                raise ValueError('Unexpected duplicate metadata change')
            path.unlink(); meta.unlink()
        removed.extend((row['path'], row['path'] + '.meta'))
    for path in sorted((ROOT / 'unity/Assets/Official/Dungeons/ResultWindow').rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            meta = Path(str(path) + '.meta')
            if meta.is_file() and meta.relative_to(ROOT).as_posix() in original:
                removed.append(meta.relative_to(ROOT).as_posix()); meta.unlink()
            path.rmdir()
    receipt['installed_outputs'] = [row for row in receipt['installed_outputs'] if row['path'] not in removed]
    receipt['reused'] = reused
    receipt['deduplicated'] = removed
    temporary = work / ('native-result-deduplicated-' + uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode())
    os.replace(temporary, receipt_path)
    print('Reused', len(reused), 'byte-identical current native dependencies and removed their duplicate copies.')


def install_bindings(work):
    work = work_directory(work)
    proof_path = work / 'current-dungeon-result-window/bindings-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use current result-window bindings')
    for row in (proof['generator'], proof['mapper']):
        verify_recorded_source(row)
    row = proof['output']
    target, staged = ROOT / row['path'], ROOT / row['staged']['path']
    if identity(staged) != row['staged'] or identity(target) != row['previous']:
        raise ValueError('Preserve independently changed result bindings')
    before, after = json.loads(target.read_bytes()), json.loads(staged.read_bytes())
    for document in (before, after):
        document['prefabs'] = [entry for entry in document['prefabs'] if entry['name'] != 'GameEndPanelDailyDungeon']
    if before != after:
        raise ValueError('Preserve every other result binding')
    temporary = work / ('native-result-bindings-' + uuid.uuid4().hex)
    temporary.write_bytes(staged.read_bytes())
    os.replace(temporary, target)
    print('Installed the exact current result-window fields and reward timing; preserved all other bindings.')


def install(work):
    work = work_directory(work)
    path = work / 'current-dungeon-result-window/source-manifest.json'
    proof = json.loads(path.read_bytes())
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the selected current native window')
    for row in (proof['generator'], proof['binding_generator']):
        verify_recorded_source(row)
    result = work / 'dungeon-result-window-result.json'
    if json.loads(result.read_bytes()).get('passed') is not True:
        raise ValueError('Validate the exact staged hierarchy before installation')
    selected, reused = shared_outputs(proof)
    for row in selected:
        if identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('Staged native result changed: ' + row['path'])
        target = ROOT / row['path']
        if target.exists() and identity(target)['sha256'] != row['staged']['sha256']:
            raise ValueError('Preserve another change: ' + row['path'])
    old = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Fight/GameEndPanelDailyDungeon.prefab'
    receipt_path = ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'
    retired = ([identity(Path(str(old) + suffix)) for suffix in ('', '.meta')] if old.is_file()
        else json.loads(receipt_path.read_bytes())['retired'])
    old_guid = Path(str(old) + '.meta').read_bytes() if old.is_file() else (ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/GameEndPanelDailyDungeon.prefab.meta').read_bytes()
    new_meta = next(r for r in proof['outputs'] if r['path'].endswith('/GameEndPanelDailyDungeon.prefab.meta'))
    if old_guid != (ROOT / new_meta['staged']['path']).read_bytes():
        raise ValueError('Preserve the existing resource GUID')
    folders = set()
    for row in selected:
        parent = (ROOT / row['path']).parent
        while parent.is_relative_to(ROOT / 'unity/Assets') and parent != ROOT / 'unity/Assets':
            if not parent.exists():
                folders.add(parent)
            parent = parent.parent
    # Remove the two replaced resources before importing the preserved GUID.
    # Their historical bytes remain available through Git; no asset backup is made.
    for row in retired:
        if (ROOT / row['path']).exists() and identity(ROOT / row['path']) != row:
            raise ValueError('Superseded native result changed')
    for row in retired:
        (ROOT / row['path']).unlink(missing_ok=True)
    for row in selected:
        target = ROOT / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = work / ('native-result-install-' + uuid.uuid4().hex)
        temporary.write_bytes((ROOT / row['staged']['path']).read_bytes())
        os.replace(temporary, target)
    metadata = []
    for folder in sorted(folders):
        meta = Path(str(folder) + '.meta')
        if meta.exists():
            continue
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-dungeon-folder:' + folder.relative_to(ROOT).as_posix()).hex
        meta.write_bytes(('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
        metadata.append(identity(meta))
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, staged_source=identity(path),
        installation_generator=identity(Path(__file__).resolve()), retired=retired,
        installed_outputs=[identity(ROOT / row['path']) for row in selected] + metadata, reused=reused,
        scope='Current native result window installed at a generic path with its original resource GUID; full rendered local flow validation remains pending.')
    target = ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'
    temporary = work / ('native-result-receipt-' + uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode())
    os.replace(temporary, target)
    print('Installed the current result hierarchy and deleted the superseded prefab and metadata; full rendered flow remains pending.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install-bindings', action='store_true')
    parser.add_argument('--deduplicate', action='store_true')
    args = parser.parse_args()
    (deduplicate if args.deduplicate else install_bindings if args.install_bindings else install)(args.work.resolve())
