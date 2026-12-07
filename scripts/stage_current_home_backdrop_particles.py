"""Stage current particle scalar fields in the existing home backdrop prefab."""
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_map13_ui_particles import replace_scalar, scalar_changes

HISTORY = 'assets/reference/home-backdrop-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/BackdropNative/BackGround.prefab'
FIELDS = {('InitialModule', 'startSize', 'scalar'), ('InitialModule', 'startSize', 'minScalar'),
          ('InitialModule', 'startRotationX', 'minMaxState'), ('InitialModule', 'startRotationY', 'minMaxState'),
          ('InitialModule', 'startRotation', 'scalar'), ('InitialModule', 'startRotation', 'minScalar'),
          ('InitialModule', 'rotation3D')}


def stage(work, old_bundle):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert old_bundle.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    selection, = [r for r in history['recovery']['prefabs'] if r['name'] == 'Back_Ground']
    original = selection['originalSource']
    assert original['manifest'] == history['manifest'] and not selection['pendingBindings']
    raw = old_bundle.read_bytes()
    assert len(raw) == original['raw_size'] and sha(raw) == original['raw_sha256']
    assert hashlib.md5(raw).hexdigest() == original['bundle_hash']
    old_env = UnityPy.load(Apk.decode(raw))
    old_root, = [obj for obj in old_env.objects if str(obj.path_id) == original['path_id']]
    assert selection['originalRoot'].lower() == old_root.assets_file.name.lower() + ':' + str(old_root.path_id)
    before, meta = read(TARGET), read(TARGET + '.meta')
    for path, data in ((TARGET, before), (TARGET + '.meta', meta)):
        assert history['installed_output_sha256'][path] in (sha(data), sha(data.replace(b'\r\n', b'\n'))), path
    assert b'\r\n' not in before
    docs = documents(before.decode('utf-8-sig'))
    expected = deepcopy(docs)
    changes, local_ids = [], set()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current_root, = [obj for obj in apk.objects(original['bundle']) if str(obj.path_id) == original['path_id']]
        old_objects, new_objects = hierarchy(old_root), hierarchy(current_root)
        assert old_objects.keys() == new_objects.keys() and len(old_objects) == selection['mapped_objects']
        assert old_root.assets_file.name.lower() == current_root.assets_file.name.lower()

        def walk(old_go, local_go):
            prior = old_go.read()
            local = docs[local_go]['GameObject']
            assert prior.m_Name == local['m_Name']
            original_components = [entry.component.deref() for entry in prior.m_Component]
            local_components = [entry['component']['fileID'] for entry in local['m_Component']]
            assert len(original_components) == len(local_components)
            for component, local_id in zip(original_components, local_components):
                assert component.type.name in docs[local_id]
                new = new_objects[str(component.path_id)]
                assert component.type == new.type
                if component.type.name != 'ParticleSystem':
                    continue
                delta = scalar_changes(component.read_typetree(check_read=True), new.read_typetree(check_read=True))
                if not delta:
                    continue
                assert {item[0] for item in delta} == FIELDS
                fields = docs[local_id]['ParticleSystem']
                for path, previous, current in delta:
                    value = fields
                    target = expected[local_id]['ParticleSystem']
                    for key in path[:-1]:
                        value, target = value[key], target[key]
                    value = value[path[-1]]
                    assert math.isclose(value, previous, rel_tol=0, abs_tol=1e-6), (local_id, path, value, previous)
                    target[path[-1]] = int(current) if isinstance(current, bool) else current
                assert local_id not in local_ids
                local_ids.add(local_id)
                changes.append(dict(local_file_id=local_id, game_object=prior.m_Name,
                                    historical_path_id=str(component.path_id), historical_sha256=sha(component.get_raw_data()),
                                    source=apk.provenance(new), object_sha256=sha(new.get_raw_data()),
                                    fields=[dict(path=list(p), previous=a, current=b) for p, a, b in delta]))
            old_transform, = [c for c in original_components if c.type.name in ('Transform', 'RectTransform')]
            local_transform, = [i for i in local_components if 'Transform' in docs[i] or 'RectTransform' in docs[i]]
            old_children = old_transform.read().m_Children
            local_children = next(iter(docs[local_transform].values()))['m_Children']
            assert len(old_children) == len(local_children)
            for child, target in zip(old_children, local_children):
                next_go = next(iter(docs[target['fileID']].values()))['m_GameObject']['fileID']
                walk(child.deref().read().m_GameObject.deref(), next_go)

        walk(old_root, history['root']['fileID'])
    assert len(changes) == 10
    text = before.decode('utf-8-sig')
    for row in changes:
        pattern = re.compile(r'(?ms)^--- !u!198 &' + str(row['local_file_id']) + r'\n.*?(?=^--- !u!|\Z)')
        matches = list(pattern.finditer(text))
        match, = matches
        section = match.group()
        for field in row['fields']:
            section = replace_scalar(section, tuple(field['path']), field['current'])
        text = text[:match.start()] + section + text[match.end():]
    updated = text.encode('utf8')
    assert documents(text) == expected
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_map14_environment_prefabs.py',
                 'scripts/refresh_current_map13_ui_particles.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                target=TARGET, previous_sha256=sha(before), staged_sha256=sha(updated), meta_sha256=sha(meta),
                historical_source=original, historical_bundle_sha256=sha(raw), partial_component_patches=changes,
                generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                operation='Update existing backdrop particle scalar fields in their original serialization. Other components and external dependencies remain separately tracked.')
    (work / 'home-backdrop-particles.prefab').write_bytes(updated)
    (work / 'home-backdrop-particles-plan.json').write_bytes(encode(plan))
    print('Staged 10 existing backdrop particle components:', work)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--historical-bundle', type=Path, required=True)
    args = parser.parse_args()
    stage(args.work, args.historical_bundle)
