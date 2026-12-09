"""Retain installed prefabs whose complete selected official input is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from bind_current_map14_environment_prefabs import hierarchy

RECEIPT = 'assets/reference/current-additional-identical-prefab-inputs-source-manifest.json'
TARGETS = (
    ('assets/reference/home-story-furniture-collider-source-manifest.json', 'unity/Assets/Official/Home/StoryColliderNative/DiningTableUnrepairedTouch.prefab'),
    ('assets/reference/partner-player-portraits-source-manifest.json', 'unity/Assets/Official/Partners/PlayerPortraits/CharacterPortraitStudio.prefab'),
    *[('assets/reference/official-map/mainline-current-minimap-panel-source-manifest.json',
       'unity/Assets/Official/World/Shared/NativeMiniMapPanelCurrent/Dependencies/Prefabs/UI/Map/MiniMap/Filter/' + name + '.prefab')
      for name in ('MarkUIFilterEntryItem', 'MiniMapMarkFilterItem')],
    *[('assets/reference/home-cart-native-source-manifest.json', 'unity/Assets/Official/Home/Cart/Native/' + name + '.prefab')
      for name in ('Cart', 'CartMaidCafe', 'CartMaidCafeSnow', 'CartSnow', 'CartSpring', 'CartSpringSnow')],
)


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for history_path, target in TARGETS:
            history = json.loads(read(history_path))
            assert history['manifest'] in ('884_156692', '903_156948')
            assert target in tracked and target + '.meta' in tracked
            raw, meta = read(target), read(target + '.meta')
            assert any(path == target and digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
                       for path, digest, version, pointer, _ in records(history) if version == history['manifest'])
            installed_meta = subprocess.check_output(['git', 'show', 'HEAD:' + target + '.meta'], cwd=ROOT)
            assert installed_meta.replace(b'\r\n', b'\n') == meta.replace(b'\r\n', b'\n')
            candidates = [r for r in nodes(history) if r.get('name') == Path(target).stem and 'originalSource' in r]
            identities = {json.dumps(r, sort_keys=True): r for r in candidates}
            row, = identities.values()
            original = row['originalSource']
            assert apk.index[original['bundle']] == original['bundle_hash']
            verified = apk.reader.read('DefaultPackage', original['bundle'])
            assert sha(verified.data) == original.get('raw_sha256', original.get('bundle_sha256'))
            assert len(verified.data) == original.get('raw_size', original.get('bundle_size'))
            assert hashlib.md5(verified.data).hexdigest() == original['bundle_hash']
            obj, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
            assert obj.type.name == 'GameObject'
            assert re.search(rb'(?m)^  m_Name: ' + re.escape(obj.peek_name().encode()) + rb'\r?$', raw), ('Native object name absent from installed projection', target)
            assert obj.assets_file.name.lower() + ':' + str(obj.path_id) == row['originalRoot'].lower()
            objects = hierarchy(obj)
            assert len(objects) == row['mapped_objects']
            outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta), historical_receipt=history_path,
                historical_source=original, source=apk.provenance(obj), raw_bundle_sha256=sha(verified.data),
                objects={str(pid): dict(type=o.type.name, sha256=sha(o.get_raw_data())) for pid, o in objects.items()}))
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_bundle_reader.py',
                 'scripts/bind_current_map14_environment_prefabs.py', 'scripts/inventory_resource_source_versions.py'):
        read(name)
    name = Path(__file__).relative_to(ROOT).as_posix()
    inputs[name] = sha(Path(__file__).read_bytes())
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected, ('Concurrent edit', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs, outputs=outputs,
        operation='Complete official bundle MD5, SHA256 and size equal the retained conversion input; exact current root identity, full hierarchy and installed snapshot checked. Retain existing prefab bytes and GUIDs without runtime validation. External assets and runtime logic keep separate provenance. Only already installed prefabs are selected.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained current identical prefab inputs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
