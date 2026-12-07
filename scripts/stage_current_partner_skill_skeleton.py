"""Stage the existing embedded partner skeleton metadata from the current prefab."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_partner_detail_prefab_components import normalize

TARGET = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/skill-skeleton-bindings.json'
HISTORY = 'assets/reference/partner-native-skill-skeletons-source-manifest.json'
TEXTURE_PROOF = 'assets/reference/battle-animation/current-remaining-combat-png-inputs-source-manifest.json'
PREFAB_PROOF = 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json'
PREFAB = 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/58550/playable58550_Start.prefab'
RECEIPT = 'assets/reference/battle-animation/current-partner-skill-skeleton-source-manifest.json'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-skill-skeleton-current-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    texture_proof = json.loads(read(TEXTURE_PROOF))
    prefab_proof = json.loads(read(PREFAB_PROOF))
    assert history['manifest'] == '884_156692' and texture_proof['manifest'] == '911_156995'
    assert prefab_proof['manifest'] == '911_156995'
    prefab_outputs = {value['path']: value['sha256'] for value in prefab_proof['outputs']}
    assert sha(read(PREFAB)) == prefab_outputs[PREFAB]
    assert sha(read(PREFAB + '.meta')) == prefab_outputs[PREFAB + '.meta']
    raw, meta = read(TARGET), read(TARGET + '.meta')
    previous = {row['path']: row['sha256'] for row in history['outputs']}
    assert sha(raw) == previous[TARGET] and sha(meta) == previous[TARGET + '.meta']
    old = json.loads(raw)
    row, = old['graphs']
    assert old['manifest'] == history['manifest'] and row['skill_id'] == 58550
    assert row['prefab'] == 'playable58550_Start' and row['npc_id'] == 11007
    texture_path = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/npc-11007-skill-high.png'
    texture, = [value for value in texture_proof['outputs'] if value['path'] == texture_path]
    assert sha(read(texture_path)) == texture['sha256'] == previous[texture_path]
    assert sha(read(texture_path + '.meta')) == texture['meta_sha256'] == previous[texture_path + '.meta']
    components = row['original_components'] + row['original_parts'] + row['followers']
    origin = history['sources'][components[0]['source_key']]['source']
    assert all(history['sources'][part['source_key']]['source']['bundle'] == origin['bundle'] for part in components)
    old_path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
    old_bundle = read(old_path)
    assert len(old_bundle) == origin['bundle_size'] and sha(old_bundle) == origin['bundle_sha256']
    assert hashlib.md5(old_bundle).hexdigest() == origin['bundle_hash']
    original = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(old_bundle)).objects}
    source = OfficialSource()
    assert source.version == '911_156995'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT)))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, receipt in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT))) == receipt['decoded_sha256']
    schemas = CurrentSchemas(managed)
    updated = copy.deepcopy(old)
    new_row, = updated['graphs']
    native = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        current = {str(obj.path_id): obj for obj in apk.objects(origin['bundle'])}
        assert current.keys() >= {part['source_key'].split(':')[-1] for part in components}
        renderer_key = row['original_components'][0]['source_key'].split(':')[-1]
        old_obj, new_obj = original[renderer_key], current[renderer_key]
        assert old_obj.assets_file.name.lower() == new_obj.assets_file.name.lower()
        old_external = old_obj.assets_file.externals[21].path.lower()
        new_external = new_obj.assets_file.externals[22].path.lower()
        assert old_external == new_external
        prefab_root, = [obj for obj in original.values() if obj.type.name == 'GameObject' and obj.peek_name() == row['prefab']]
        root_id = str(prefab_root.path_id)
        roots = [entry for entry in prefab_proof['originals'] if entry.get('original_game_object_name') == row['prefab']]
        assert roots and all(entry['source']['bundle'] == origin['bundle']
                             and entry['source']['path_id'] == root_id
                             and entry['source']['manifest'] == source.version for entry in roots)
        old_graph, new_graph = hierarchy(prefab_root), hierarchy(current[root_id])
        assert old_graph.keys() == new_graph.keys() and len(old_graph) == 286
        old_material_pointer = {'pointer': ['cab-254276bba4eb2ad6cac1384227ac0d4d', '7434865405979346833']}
        new_material_pointer = {'pointer': ['cab-7fe8918ff79aeb53cf4618586ff89152', '7434865405979346833']}
        material_record = apk.cabs[new_material_pointer['pointer'][0]]
        current_material, = [obj for obj in apk.objects(material_record['bundle'])
                             if str(obj.path_id) == new_material_pointer['pointer'][1]]
        old_material = original[old_material_pointer['pointer'][1]]
        assert old_material.type.name == current_material.type.name == 'Material'
        assert normalize(old_material.read_typetree(), old_material) == normalize(current_material.read_typetree(), current_material)
        graph_objects, material_references = [], []
        for key, previous_object in old_graph.items():
            current_object = new_graph[key]
            assert previous_object.type == current_object.type
            if previous_object.type.name == 'MonoBehaviour':
                script = current_object.read(check_read=False).m_Script.read()
                name = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                tree = schemas.tree(script.m_AssemblyName, name)
                before_fields = previous_object.read_typetree(nodes=tree, check_read=True)
                after_fields = current_object.read_typetree(nodes=tree, check_read=True)
            else:
                before_fields = previous_object.read_typetree(check_read=True)
                after_fields = current_object.read_typetree(check_read=True)
            before_fields, after_fields = normalize(before_fields, previous_object), normalize(after_fields, current_object)
            if before_fields != after_fields:
                assert previous_object.type.name == 'ParticleSystemRenderer'
                assert before_fields['m_Materials'] == [old_material_pointer]
                assert after_fields['m_Materials'] == [new_material_pointer]
                before_fields['m_Materials'] = after_fields['m_Materials']
                assert before_fields == after_fields
                material_references.append(key)
            graph_objects.append(dict(path_id=key, type=previous_object.type.name,
                                      historical_sha256=sha(previous_object.get_raw_data()),
                                      sha256=sha(current_object.get_raw_data())))
        assert len(material_references) == 4
        material_source = dict(source=apk.provenance(current_material),
                               historical_sha256=sha(old_material.get_raw_data()),
                               sha256=sha(current_material.get_raw_data()),
                               renderer_path_ids=material_references)
        for previous_part, current_part in zip(components, new_row['original_components'] + new_row['original_parts'] + new_row['followers']):
            key = previous_part['source_key'].split(':')[-1]
            old_obj, new_obj = original[key], current[key]
            record = history['sources'][previous_part['source_key']]
            assert sha(old_obj.get_raw_data()) == record['object_sha256']
            assert old_obj.type == new_obj.type and old_obj.assets_file.name.lower() == new_obj.assets_file.name.lower()
            fields = schemas.read(new_obj)
            expected = copy.deepcopy(previous_part['fields'])
            if previous_part.get('type') == 'SkeletonAnimation':
                assert expected['skeletonDataAsset']['m_FileID'] == 22
                expected['skeletonDataAsset']['m_FileID'] = 23
                assert new_row['renderer']['skeletonDataAsset']['m_FileID'] == 22
                new_row['renderer']['skeletonDataAsset']['m_FileID'] = 23
            if previous_part.get('type') == 'SkeletonRendererHighTexturePreview':
                assert expected['mTextureLoader']['m_FileID'] == 22
                expected['mTextureLoader']['m_FileID'] = 23
            assert fields == expected, previous_part.get('type')
            current_part['fields'] = fields
            native.append(dict(source=apk.provenance(new_obj), object_sha256=sha(new_obj.get_raw_data()),
                               historical_sha256=record['object_sha256'], type=previous_part.get('type', 'AttachmentFollower')))
        animation = row['original_components'][0]
        game_object_id = str(animation['fields']['m_GameObject']['m_PathID'])
        assert original[game_object_id].get_raw_data() == current[game_object_id].get_raw_data()
        root = original[game_object_id].read()
        mesh_id, = [str(ref.component.path_id) for ref in root.m_Component
                    if original[str(ref.component.path_id)].type.name == 'MeshRenderer']
        previous_mesh = original[mesh_id].read_typetree()
        current_mesh = current[mesh_id].read_typetree()
        assert previous_mesh == row['mesh_renderer']
        expected_mesh = copy.deepcopy(previous_mesh)
        material, = expected_mesh['m_Materials']
        assert material['m_FileID'] == 22
        material['m_FileID'] = 23
        assert current_mesh == expected_mesh
        new_row['mesh_renderer'] = current_mesh
        native.append(dict(source=apk.provenance(current[mesh_id]), object_sha256=sha(current[mesh_id].get_raw_data()),
                           historical_sha256=sha(original[mesh_id].get_raw_data()), type='MeshRenderer'))
        native.append(dict(source=apk.provenance(current[game_object_id]), object_sha256=sha(current[game_object_id].get_raw_data()),
                           historical_sha256=sha(original[game_object_id].get_raw_data()), type='GameObject'))
        for part in row['original_components']:
            for field in ('skeleton_data_asset', 'texture_loader'):
                if field not in part:
                    continue
                source_key = part[field]['source_key']
                record = history['sources'][source_key]
                obj, = [value for value in apk.objects(record['source']['bundle']) if str(value.path_id) == record['source']['path_id']]
                assert sha(obj.get_raw_data()) == record['object_sha256']
                assert apk.provenance(obj)['bundle_hash'] == record['source']['bundle_hash']
                native.append(dict(source=apk.provenance(obj), object_sha256=record['object_sha256'], type=field))
    updated['manifest'] = source.version
    payload = encode(updated)
    for path in ('official-source.json', 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/official_apk.py', 'scripts/official_source.py', 'scripts/bind_current_map14_environment_prefabs.py',
                 'scripts/stage_current_partner_detail_prefab_components.py', Path(__file__).relative_to(ROOT),
                 'unity/Assets/Game/Runtime/Offline/ProfessionUI/PartnerNativeSkillSkeleton.cs'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'skill-skeleton-bindings.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                old_external=old_external, new_external=new_external, native_objects=native, schemas=schemas.records,
                current_prefab=dict(path=PREFAB, sha256=prefab_outputs[PREFAB], root_path_id=root_id,
                                    objects=graph_objects, relocated_material=material_source),
                output=dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta)),
                format_changed=False, validation_required=False, installed=False,
                operation='Bind existing embedded partner skeleton fields to the current installed skill prefab. Its 286 native hierarchy objects are equivalent after resolving references, including four references to the same relocated material. Preserve the JSON structure and historical source records.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current embedded partner skeleton fields and equivalent current skill graph.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-skill-skeleton-current-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not plan['validation_required'] and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    output = plan['output']
    payload = (folder / 'skill-skeleton-bindings.json').read_bytes()
    assert sha(payload) == output['sha256'] and sha((ROOT / TARGET).read_bytes()) == output['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == output['meta_sha256']
    plan['installed'] = True
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current embedded partner skeleton bindings.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
