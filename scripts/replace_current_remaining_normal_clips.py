"""Replace installed Normal clips from an authenticated existing current conversion."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

from bind_current_materials import pointers
from bind_current_remaining_animation_inputs import historical_snapshot, native_records, sha
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/current-remaining-normal-clips-source-manifest.json'
CURRENT = 'assets/reference/current-native-animation-assets-source-manifest.json'
RECOVERED = 'assets/reference/current-remaining-animation-recovered-inputs-source-manifest.json'
CANONICAL = 'unity/Assets/Official/Home/UI/CartWindows/Animation/UI/Common/Normal.anim'
MINIMAP = 'assets/reference/official-map/mainline-current-minimap-panel-source-manifest.json'
TARGETS = (
    'unity/Assets/Game/Resources/World/Mainline/HandIn/Normal.anim',
    'unity/Assets/Official/World/Shared/NativeMiniMapPanelCurrent/Animation/UI/Common/Normal_0.anim',
    'unity/Assets/Game/Resources/Map14/UI/HandIn/Normal.anim',
)


def clip(raw):
    docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
    assert len(docs) == 1
    root, = docs.values()
    assert list(root) == ['AnimationClip']
    return root['AnimationClip']


def same_format(old, new):
    """Array length and dictionary values are data within the declared clip schema."""
    if type(old) is not type(new):
        return False
    if isinstance(old, dict):
        return old.keys() == new.keys() and all(same_format(old[k], new[k]) for k in old)
    if isinstance(old, list):
        # Unity's typed arrays retain their element schema when previously empty.
        return not old or not new or all(same_format(old[0], v) for v in new)
    return True


def stage(work):
    selected = OfficialSource()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    current = json.loads(read(CURRENT))
    recovered = json.loads(read(RECOVERED))
    assert current['manifest'] == recovered['manifest'] == selected.version
    assert current['apk_sha256'] == recovered['apk_sha256'] == selected.apk_sha256
    record, = [r for r in current['outputs'] if r['path'] == CANONICAL]
    replacement = read(CANONICAL)
    assert sha(replacement) == record['sha256']
    assert sha(read(CANONICAL + '.meta')) == record['meta_sha256']
    new = clip(replacement)
    outputs = []
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        read(apk.native_union_identity['path'])
        obj, = [o for o in apk.objects(record['source']['bundle'])
                if str(o.path_id) == record['source']['path_id'] and o.assets_file.name == record['cab']]
        assert obj.type.name == 'AnimationClip' and sha(obj.get_raw_data()) == record['original_sha256']
        fields = obj.read_typetree(check_read=True)
        assert not list(pointers(fields)) and fields['m_Name'] == new['m_Name'] == 'Normal'
        assert new['serializedVersion'] == 7 and new['m_Legacy'] == 0
        for path in TARGETS:
            raw, meta = read(path), read(path + '.meta')
            old = clip(raw)
            assert same_format(old, new), ('Stage a changed-format clip separately', path)
            assert old['serializedVersion'] == new['serializedVersion'] and old['m_Legacy'] == new['m_Legacy']
            assert old['m_Name'] == new['m_Name']
            assert not re.findall(rb'guid: [a-f0-9]{32}', raw + replacement)
            if '/HandIn/' in path:
                prior, = [r for r in recovered['outputs'] if r['path'] == str(Path(path).with_name('UIDialog_Hide.anim')).replace('\\', '/')]
                binding = prior['native_inputs'][0]
                snapshot = binding['historical_snapshot']
                owner = json.loads(read(snapshot['owner_receipt']))
                assert any(p == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                           for p, digest, _, _, _ in records(owner))
                historical, revision = historical_snapshot(snapshot['path'], snapshot['sha256'])
                assert historical is not None and revision == snapshot['revision']
                candidates = [r for r in native_records(json.loads(historical)) if r['record'].get('name') == 'Normal']
                assert candidates
                historical_mapping = dict(receipt=snapshot['owner_receipt'], snapshot=snapshot)
            else:
                owner = json.loads(read(MINIMAP))
                assert any(p == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                           for p, digest, _, _, _ in records(owner))
                candidates = [r for r in native_records(owner) if any(Path(p).name == Path(path).name for p in r['paths'])]
                historical_mapping = dict(receipt=MINIMAP)
            identities = {(r['record']['source']['bundle'], str(r['record']['source']['path_id']), r['sha256']) for r in candidates}
            assert identities == {(record['source']['bundle'], record['source']['path_id'],
                                   'ba857058e3722d722cf1daa0074dd40992385f6dd09926ca7f78e88a00cb48ff')}
            # Preserve the installed serialized object ID and original newline convention.
            old_id = re.search(rb'(?m)^--- !u!74 &(-?\d+)', raw)[1]
            converted = re.sub(rb'(?m)^(--- !u!74 &)-?\d+', lambda m: m[1] + old_id, replacement)
            if b'\r\n' in raw:
                converted = converted.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            else:
                converted = converted.replace(b'\r\n', b'\n')
            assert clip(converted) == new
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(converted)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(converted),
                meta_sha256=sha(meta), guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(),
                source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                historical_original_sha256=next(iter(identities))[2], historical_mapping=historical_mapping,
                historical_object_pointers=[r['pointer'] for r in candidates],
                current_conversion=dict(receipt=CURRENT, path=CANONICAL, sha256=sha(replacement)),
                serialized_version=7, format_change=False,
                changed_fields=[k for k in old if old[k] != new[k]],
                operation='Replace complete current clip data using the existing authenticated conversion; retain installed object ID and metadata.'))
            inputs.pop(path)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/bind_current_remaining_animation_inputs.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/inventory_resource_source_versions.py'):
        read(path)
    assert outputs
    proof = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256, inputs=inputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        outputs=outputs, operation='Update only the three historically mapped installed Normal clips. Both sides are Unity AnimationClip serializedVersion 7 with identical declared field schema and consumer mode. Changed curve-array contents, bindings and loop settings are current data; no format conversion or unused resource conversion. Same-format replacement requires no runtime validation.')
    (work / 'remaining-normal-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged current Normal clips:', len(outputs), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'remaining-normal-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    assert [r['path'] for r in proof['outputs']] == list(TARGETS)
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
    # Finish the actual snapshot before any installed payload is changed.
    with zipfile.ZipFile(work / 'installed-preimages.zip', 'x', zipfile.ZIP_DEFLATED) as backup:
        for row in proof['outputs']:
            for path in (row['path'], row['path'] + '.meta'):
                backup.write(ROOT / path, path)
    with zipfile.ZipFile(work / 'installed-preimages.zip') as backup:
        assert backup.testzip() is None
        for row in proof['outputs']:
            assert sha(backup.read(row['path'])) == row['previous_sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current Normal clips:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
