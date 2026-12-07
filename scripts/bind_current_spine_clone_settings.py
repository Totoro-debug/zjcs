"""Bind the installed clone renderer settings to identical current native objects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from bind_current_map14_environment_prefabs import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/battle-animation/spine-clone-settings-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-spine-clone-settings-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/SkillClones/renderer-settings.json'
BUNDLE = 'defaultpackage_assets_prefabs_ecentity_fight_fightskill_13100.bundle'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'spine-clone-settings-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and len(history['inputs']) == 15
    outputs = {row['path']: row['sha256'] for row in history['outputs']}
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == outputs[TARGET] and sha(meta) == outputs[TARGET + '.meta']
    assert sha(read('scripts/prepare_battle_spine_clone_sources.py')) == history['generator']['sha256']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and len(old['nodes']) == 1
    previous = history['inputs'][0]['source']
    assert previous['bundle'] == BUNDLE and previous['manifest'] == history['manifest']
    old_path = '.tools/source-packages/cloud/DefaultPackage/' + previous['bundle_hash'] + '.bundle'
    raw = read(old_path)
    assert len(raw) == previous['bundle_size'] and sha(raw) == previous['bundle_sha256']
    assert hashlib.md5(raw).hexdigest() == previous['bundle_hash']
    prior = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(raw)).objects}
    source = OfficialSource()
    assert source.version == '911_156995'
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    evidence, controls, nodes = [], [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current = {str(obj.path_id): obj for obj in apk.objects(BUNDLE)}

        def compare(original, obj):
            assert original.type == obj.type and original.assets_file.version == obj.assets_file.version
            assert original.assets_file.name.lower() == obj.assets_file.name.lower()
            assert original.get_raw_data() == obj.get_raw_data()
            fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
            previous_external = [item.path.lower() for item in original.assets_file.externals]
            current_external = [item.path.lower() for item in obj.assets_file.externals]
            refs = []
            for field, pointer in pointers(fields):
                if pointer['m_FileID']:
                    cab = current_external[pointer['m_FileID'] - 1]
                    assert previous_external[pointer['m_FileID'] - 1] == cab
                else:
                    cab = obj.assets_file.name.lower()
                refs.append(dict(field=field, pointer=pointer, cab=cab))
            return fields, refs

        for row in history['inputs']:
            previous_object = row['source']
            assert previous_object['bundle'] == BUNDLE and previous_object['bundle_hash'] == previous['bundle_hash']
            key = previous_object['path_id']
            original, obj = prior[key], current[key]
            assert sha(original.get_raw_data()) == row['object_sha256']
            fields, refs = compare(original, obj)
            assert fields == row['fields']
            evidence.append(dict(historical_source=previous_object, historical_sha256=row['object_sha256'],
                                 source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), references=refs))
        for key, obj in current.items():
            if obj.type.name != 'MonoBehaviour':
                continue
            script = obj.read(check_read=False).m_Script.read()
            if script.m_ClassName != 'MyPlayableSpineClone' or script.m_Namespace:
                continue
            fields, refs = compare(prior[key], obj)
            target = PPtr(**fields['SkeletonAnimation'], assetsfile=obj.assets_file).deref()
            assert any(str(target.path_id) == row['source']['path_id'] for row in history['inputs'])
            skeleton = schemas.read(target)
            go = PPtr(**skeleton['m_GameObject'], assetsfile=target.assets_file).deref()
            mesh = next(ref.component.deref() for ref in go.read().m_Component
                        if ref.component.deref().type.name == 'MeshRenderer')
            strip = lambda value: {name: v for name, v in value.items() if name != 'm_GameObject'}
            nodes.append(dict(name=go.read().m_Name, components=[
                dict(type='Spine.Unity.SkeletonAnimation', fields=strip(skeleton)),
                dict(type='MeshRenderer', fields=strip(mesh.read_typetree(check_read=True)))]))
            controls.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), references=refs))
    assert len(controls) == 5 and all(node == old['nodes'][0] for node in nodes)
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current_data = json.loads(payload)
    current_data['manifest'] = old['manifest']
    assert current_data == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py',
                 'scripts/bind_current_map14_environment_prefabs.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'renderer-settings.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                historical_bundle=dict(source=previous, sha256=sha(raw), bytes=len(raw)),
                native_objects=evidence, clone_controls=controls,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
                format_changed=False, operation='Preserve the existing renderer projection after comparing all five current clone controls, their fifteen renderer objects and actual references with the historical source. Update only its source version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current clone renderer settings for five existing targets.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'spine-clone-settings-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'renderer-settings.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current clone renderer settings source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
