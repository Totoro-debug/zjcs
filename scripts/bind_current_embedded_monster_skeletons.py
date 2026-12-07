"""Bind existing embedded monster skeleton instances to identical current fields."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_battle_spine_component import read_component
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_partner_detail_prefab_components import normalize

HISTORY = 'assets/reference/battle-animation/embedded-monster-skeletons-source-manifest.json'
PACKETS = 'assets/reference/battle-animation/current-remaining-monster-packets-source-manifest.json'
GRAPHS = 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json'
TEXTURES = 'assets/reference/current-retained-texture-assets-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-embedded-monster-skeletons-source-manifest.json'
TARGET = 'unity/Assets/Official/Combat/EmbeddedMonsterSkeletons/Resources/Combat/EmbeddedMonsterSkeletons/bindings.json'
CONSUMER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/EmbeddedMonsterNativeSkeleton.cs'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'embedded-monster-skeletons-current-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, packets, graphs, textures = (json.loads(read(path)) for path in (HISTORY, PACKETS, GRAPHS, TEXTURES))
    assert history['manifest'] == '884_156692' and all(doc['manifest'] == '911_156995' for doc in (packets, graphs, textures))
    before, meta = read(TARGET), read(TARGET + '.meta')
    consumer, consumer_meta = read(CONSUMER), read(CONSUMER + '.meta')
    assert sha(before) == history['outputs'][TARGET] and sha(meta) == history['outputs'][TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and len(old['graphs']) == 8
    packet_outputs = {row['path']: row for row in packets['outputs']}
    graph_outputs = {row['path']: row for row in graphs['outputs']}
    texture_outputs = {row['path']: row for row in textures['outputs']}
    resources = 'unity/Assets/Official/Combat/EmbeddedMonsterSkeletons/Resources/'
    for row in old['graphs']:
        packet_path = resources + row['package'] + '.bytes'
        assert sha(read(packet_path)) == packet_outputs[packet_path]['sha256']
        assert sha(read(packet_path + '.meta')) == packet_outputs[packet_path]['meta_sha256']
        material_path = 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources/' + row['material'] + '.mat'
        assert sha(read(material_path)) == graph_outputs[material_path]['sha256']
        if row['high_texture']:
            texture_path = resources + row['high_texture'] + '.asset'
            assert sha(read(texture_path)) == texture_outputs[texture_path]['sha256']
            assert sha(read(texture_path + '.meta')) == texture_outputs[texture_path]['meta_sha256']
        suffix = '/' + str(row['skill_id']) + '/' + row['prefab'] + '.prefab'
        prefab, = [path for path in graph_outputs if path.endswith(suffix)]
        assert sha(read(prefab)) == graph_outputs[prefab]['sha256']
        roots = [entry for entry in graphs['originals'] if entry.get('original_game_object_name') == row['prefab']]
        assert roots and all(entry['source']['manifest'] == '911_156995' for entry in roots)
    source = OfficialSource()
    assert source.version == '911_156995'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT)))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT))) == record['decoded_sha256']
    schemas = CurrentSchemas(managed)
    updated = copy.deepcopy(old)
    old_bundles, new_bundles, observations = {}, {}, []

    def old_objects(origin):
        name = origin['bundle']
        if name not in old_bundles:
            path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
            data = read(path)
            assert len(data) == origin.get('bundle_size', origin.get('raw_size'))
            assert sha(data) == origin.get('bundle_sha256', origin.get('raw_sha256'))
            assert hashlib.md5(data).hexdigest() == origin['bundle_hash']
            old_bundles[name] = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(data)).objects}
        return old_bundles[name]

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def current_objects(name):
            if name not in new_bundles:
                new_bundles[name] = {str(obj.path_id): obj for obj in apk.objects(name)}
            return new_bundles[name]

        for previous_row, current_row in zip(old['graphs'], updated['graphs']):
            record = history['sources'][previous_row['original']]
            origin = record['source']
            old_objects_for_skill = old_objects(origin)
            new_objects_for_skill = current_objects(origin['bundle'])
            key = origin['path_id']
            old_obj, new_obj = old_objects_for_skill[key], new_objects_for_skill[key]
            assert sha(old_obj.get_raw_data()) == record['object_sha256']
            assert old_obj.type.name == new_obj.type.name == 'MonoBehaviour'
            old_renderer = read_component(old_obj.get_raw_data(), 'SkeletonAnimation')
            new_renderer = read_component(new_obj.get_raw_data(), 'SkeletonAnimation')
            old_renderer['m_Enabled'] = bool(old_obj.read(check_read=False).m_Enabled)
            new_renderer['m_Enabled'] = bool(new_obj.read(check_read=False).m_Enabled)
            assert old_renderer == previous_row['renderer']
            assert normalize(old_renderer, old_obj) == normalize(new_renderer, new_obj)
            current_row['renderer'] = new_renderer
            game_id = str(old_obj.read(check_read=False).m_GameObject.path_id)
            game = old_objects_for_skill[game_id].read()
            mesh_id, = [str(ref.component.path_id) for ref in game.m_Component
                        if old_objects_for_skill[str(ref.component.path_id)].type.name == 'MeshRenderer']
            old_mesh, new_mesh = old_objects_for_skill[mesh_id], new_objects_for_skill[mesh_id]
            old_mesh_fields, new_mesh_fields = old_mesh.read_typetree(), new_mesh.read_typetree()
            assert old_mesh_fields == previous_row['mesh_renderer']
            assert normalize(old_mesh_fields, old_mesh) == normalize(new_mesh_fields, new_mesh)
            current_row['mesh_renderer'] = new_mesh_fields
            extras = []
            for old_extra, new_extra in zip(previous_row['original_components'], current_row['original_components']):
                ident = old_extra['original'].split(':')[-1]
                old_component, new_component = old_objects_for_skill[ident], new_objects_for_skill[ident]
                old_key = old_extra['original']
                assert sha(old_component.get_raw_data()) == history['sources'][old_key]['object_sha256']
                current_fields = schemas.read(new_component)
                assert normalize(old_extra['fields'], old_component) == normalize(current_fields, new_component)
                new_extra['fields'] = current_fields
                if 'loader' in old_extra:
                    pointer = old_extra['fields']['mTextureLoader']
                    loader_record, = [record for record in history['sources'].values()
                                      if record['source']['path_id'] == str(pointer['m_PathID'])]
                    old_loader = old_objects(loader_record['source'])[str(pointer['m_PathID'])]
                    assert sha(old_loader.get_raw_data()) == loader_record['object_sha256']
                    new_loader = PPtr(**current_fields['mTextureLoader'], assetsfile=new_component.assets_file).deref()
                    loader_fields = schemas.read(new_loader)
                    assert normalize(old_extra['loader'], old_loader) == normalize(loader_fields, new_loader)
                    new_extra['loader'] = loader_fields
                    extras.append(dict(type='loader', source=apk.provenance(new_loader), sha256=sha(new_loader.get_raw_data())))
                extras.append(dict(type=old_extra['type'], source=apk.provenance(new_component), sha256=sha(new_component.get_raw_data())))
            observations.append(dict(skill_id=previous_row['skill_id'], path=previous_row['path'],
                                     renderer=dict(source=apk.provenance(new_obj), sha256=sha(new_obj.get_raw_data())),
                                     mesh=dict(source=apk.provenance(new_mesh), sha256=sha(new_mesh.get_raw_data())),
                                     extras=extras))
    updated['manifest'] = source.version
    payload = encode(updated)
    assert consumer.count(b'"884_156692"') == 1
    current_consumer = consumer.replace(b'"884_156692"', b'"911_156995"')
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_apk.py', 'scripts/official_source.py', 'scripts/official_battle_spine_component.py',
                 'scripts/stage_current_partner_detail_prefab_components.py', 'scripts/prepare_battle_embedded_monster_skeletons.py',
                 Path(__file__).relative_to(ROOT)):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'bindings.json').write_bytes(payload)
    (folder / 'EmbeddedMonsterNativeSkeleton.cs').write_bytes(current_consumer)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                instances=observations, schemas=schemas.records, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)),
                         dict(path=CONSUMER, previous_sha256=sha(consumer), sha256=sha(current_consumer),
                              meta_sha256=sha(consumer_meta))],
                operation='Compare the eight existing embedded monster skeleton instances, renderers, followers and loaders against the current source. Resolve shifted references to their actual native objects, retain existing current packets, textures, materials and skill prefabs, and synchronize the binding version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged eight equivalent current embedded monster skeleton bindings.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'embedded-monster-skeletons-current-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        payload = (folder / Path(row['path']).name).read_bytes()
        assert sha(payload) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current embedded monster skeleton bindings.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
