"""Stage current mesh rendering for the existing home backdrop stars only."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace
import yaml

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from bind_current_existing_mesh_payloads import self_contained, normalize_empty_buffers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from prepare_partner_card_native import Dumper
from refresh_current_weapon_meshes import same_native_fields, documents as mesh_documents
from inventory_resource_source_versions import sha

TARGET = 'unity/Assets/Official/Home/BackdropNative/BackGround.prefab'
MESH_FOLDER = 'unity/Assets/Official/Home/BackdropNative/'
RECEIPT = 'assets/reference/current-home-backdrop-mesh-particles-source-manifest.json'


def stage(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent input', name)
        raw = (ROOT / name).read_bytes(); inputs[name] = sha(raw); return raw
    source = OfficialSource()
    history = json.loads(read('assets/reference/home-backdrop-native-source-manifest.json'))
    partial = json.loads(read('assets/reference/current-home-backdrop-particles-source-manifest.json'))
    assert partial['manifest'] == source.version and partial['installed']
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == partial['staged_sha256'] and sha(meta) == partial['meta_sha256']
    old_raw = (work / (partial['historical_source']['bundle_hash'] + '.bundle')).read_bytes()
    assert sha(old_raw) == partial['historical_bundle_sha256']
    assert hashlib.md5(old_raw).hexdigest() == partial['historical_source']['bundle_hash']
    old = UnityPy.load(Apk.decode(old_raw)); old.path = str(work)
    old_root, = [obj for obj in old.objects if str(obj.path_id) == partial['historical_source']['path_id']]
    installed = documents(before.decode('utf-8-sig'))
    mapping = {}
    def walk(obj, local_id):
        raw = obj.read(); local = installed[local_id]['GameObject']
        assert raw.m_Name == local['m_Name']
        mapping[str(obj.path_id)] = local_id
        for a, b in zip(raw.m_Component, local['m_Component'], strict=True):
            a = a.component.deref(); b = b['component']['fileID']
            assert a.type.name in installed[b]
            mapping[str(a.path_id)] = b
        transform = raw.m_Component[0].component.read()
        local_transform = next(iter(installed[local['m_Component'][0]['component']['fileID']].values()))
        for a, b in zip(transform.m_Children, local_transform['m_Children'], strict=True):
            walk(a.read().m_GameObject.deref(), next(iter(installed[b['fileID']].values()))['m_GameObject']['fileID'])
    walk(old_root, history['root']['fileID'])
    assert len(mapping) == len(installed) == 142
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items(): assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    expected = deepcopy(installed)
    patches, objects, meshes = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current_root, = [obj for obj in apk.objects(partial['historical_source']['bundle']) if obj.path_id == old_root.path_id]
        previous_graph, current_graph = graph(old_root), graph(current_root)
        assert previous_graph.keys() == current_graph.keys() == mapping.keys()
        old_external, current_external = ([e.path for e in obj.assets_file.externals] for obj in (old_root, current_root))
        for key in sorted(mapping):
            a, b = old_root.assets_file.objects[int(key)], current_root.assets_file.objects[int(key)]
            assert a.type.name == b.type.name
            if b.type.name == 'MonoBehaviour':
                left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree)); right = schemas.read(b)
            else: left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
            if b.type.name == 'ParticleSystem':
                patch = [r for r in partial['partial_component_patches'] if r['historical_path_id'] == key]
                if patch:
                    row, = patch
                    assert row['local_file_id'] == mapping[key] and row['object_sha256'] == sha(b.get_raw_data())
                    for field in row['fields']:
                        v = left; actual = installed[mapping[key]]['ParticleSystem']
                        for item in field['path'][:-1]: v = v[item]; actual = actual[item]
                        leaf = field['path'][-1]
                        assert exact_numbers(v[leaf]) == exact_numbers(field['previous'])
                        v[leaf] = field['current']
                        assert actual[leaf] == field['current']
            if b.type.name == 'ParticleSystemRenderer' and exact_numbers(canonical(left, old_external)) != exact_numbers(canonical(right, current_external)):
                changed = {name for name in left if exact_numbers(canonical(left[name], old_external)) != exact_numbers(canonical(right[name], current_external))}
                assert changed == {'m_Mesh', 'm_RenderMode', 'm_Flip'}
                assert left['m_RenderMode'] == 0 and right['m_RenderMode'] == 4
                assert left['m_Mesh'] == dict(m_FileID=0, m_PathID=0)
                mesh = pointer(right['m_Mesh'], b)
                assert mesh.type.name == 'Mesh' and mesh.peek_name() in ('Fx_GuangDian_87_C_88_single_mesh', 'Fx_GuangDian_68_1_F_88_single_mesh')
                mesh_id = identity(mesh)
                if mesh_id not in meshes:
                    mesh_guid = hashlib.md5(('zjcs:current-home-backdrop-star-mesh:' + mesh_id).encode()).hexdigest()
                    mesh_ref = dict(fileID=4300000, guid=mesh_guid, type=2)
                    target = MESH_FOLDER + mesh.peek_name() + '.asset'
                    assert not (ROOT / target).exists() and not (ROOT / (target + '.meta')).exists()
                    native = source.prepared_path / 'native-conversion/native-export'
                    exports = json.loads(read((native.parent / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()))
                    assert exports['manifest'] == source.version
                    export_path = native / ('ExportedProject/Assets/Effect/textures_gen_meshes/' + mesh.peek_name() + '.asset')
                    mesh_data = read(export_path.relative_to(ROOT).as_posix())
                    assert sha(mesh_data) == next(r['sha256'] for r in exports['outputs'] if r['path'] == export_path.relative_to(native).as_posix())
                    native_fields = mesh.read_typetree(check_read=True)
                    self_contained(native_fields)
                    same_native_fields(native_fields, normalize_empty_buffers(native_fields, next(iter(mesh_documents(mesh_data).values()))['Mesh']))
                    meshes[mesh_id] = dict(source=apk.provenance(mesh), identity=mesh_id, object_sha256=sha(mesh.get_raw_data()), pointer=mesh_ref,
                        target=target, staged_data=mesh_data.hex())
                mesh_proof = meshes[mesh_id]
                mesh_ref = mesh_proof['pointer']
                assert sha(mesh.get_raw_data()) == mesh_proof['object_sha256']
                local = expected[mapping[key]]['ParticleSystemRenderer']
                assert local['m_RenderMode'] == 0 and local['m_Mesh'] == {'fileID': 0}
                local.update(m_Mesh=mesh_ref, m_RenderMode=right['m_RenderMode'], m_Flip=right['m_Flip'])
                patches.append(dict(local_file_id=mapping[key], source=apk.provenance(b), object_sha256=sha(b.get_raw_data()), fields={k:local[k] for k in sorted(changed)}))
                for name in changed: left[name] = right[name]
                # These replacement fields have already been checked through
                # their real current dependency; compare every other field.
                for name in changed: left.pop(name); right.pop(name)
            assert exact_numbers(canonical(left, old_external)) == exact_numbers(canonical(right, current_external)), ('Other field or actual reference changed', key)
            objects.append(dict(path_id=key, type=b.type.name, previous_sha256=sha(a.get_raw_data()), sha256=sha(b.get_raw_data())))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    assert len(patches) == 10 and len(meshes) == 2
    text = before.decode('utf-8-sig')
    for row in patches:
        local_id = row['local_file_id']
        expression = re.compile(r'(?ms)^--- !u!199 &' + str(local_id) + r'\n.*?(?=^--- !u!|\Z)')
        assert len(expression.findall(text)) == 1
        section = '--- !u!199 &' + str(local_id) + '\n' + yaml.dump(expected[local_id], Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
        text = expression.sub(lambda _: section, text)
    assert documents(text) == expected
    candidate = text.encode()
    payloads = [(TARGET, candidate)]
    for mesh in meshes.values():
        mesh_meta = ('fileFormatVersion: 2\nguid: ' + mesh['pointer']['guid'] + '\nNativeFormatImporter:\n  externalObjects: {}\n').encode()
        payloads.extend([(mesh['target'], bytes.fromhex(mesh.pop('staged_data'))), (mesh['target'] + '.meta', mesh_meta)])
    outputs = []
    for name, payload in payloads:
        path = work / 'home-backdrop-mesh-staged' / name
        path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(payload)
        outputs.append(dict(path=name, staged=path.relative_to(ROOT).as_posix(), previous_sha256=sha(before) if name == TARGET else None, sha256=sha(payload)))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/prepare_partner_card_native.py', 'scripts/refresh_current_weapon_meshes.py', 'scripts/bind_current_existing_mesh_payloads.py'):
        read(name)
    for name, digest in inputs.items(): assert sha((ROOT / name).read_bytes()) == digest, name
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, target_meta_sha256=sha(meta),
        native_objects=objects, patches=patches, meshes=list(meshes.values()), installed=False,
        validation_required=True, reason='Existing star renderer changes from billboard to the current authored mesh; retain prior current scalar parameters and complete other native fields. Only the existing backdrop and its required mesh dependency are selected.')
    (work / 'home-backdrop-mesh-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Staged current backdrop mesh-renderer changes:', len(patches), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
