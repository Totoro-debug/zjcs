"""Bind existing minimap roots, managers and HUD projections to current native graphs."""
import argparse
from copy import copy, deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request
import yaml
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter

from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_map14_environment_prefabs import hierarchy, pointers
from bind_current_minimap_prefab_graphs import managed_indices, field_layout, sha
from compare_native_pointer_indices import compare
from refresh_current_weapon_meshes import documents, same_format
from refresh_current_map13_ui_particles import replace_scalar, pointer_layout


RECEIPT = 'assets/reference/official-map/current-minimap-root-manager-graphs-source-manifest.json'


def root_mapping(root, payload):
    text = re.sub(r'(?m)^%[^\n]*\n', '', payload.decode('utf8'))
    text = re.sub(r'(?m)^--- !u!(\d+) &(-?\d+)[^\n]*', r'---\n__class__: \1\n__id__: \2', text)
    docs = {int(d['__id__']): d for d in yaml.load_all(text, Loader=getattr(yaml, 'CBaseLoader', yaml.BaseLoader))}
    root_id, = [i for i, d in docs.items() if int(d['__class__']) == 1 and d['GameObject']['m_Name'] == root.peek_name()]
    pending, mapping = [(root, root_id)], {}
    while pending:
        obj, local_id = pending.pop()
        mapping[str(obj.path_id)] = local_id
        data = docs[local_id]['GameObject']
        assert data['m_Name'] == obj.peek_name()
        assert len(data['m_Component']) == len(obj.read().m_Component)
        for native, local in zip(obj.read().m_Component, data['m_Component']):
            component = native.component.deref()
            component_id = int(local['component']['fileID'])
            mapping[str(component.path_id)] = component_id
            doc = docs[component_id]
            assert int(doc['__class__']) == int(component.type)
            if component.type.name in ('Transform', 'RectTransform'):
                children = doc[component.type.name]['m_Children']
                assert len(children) == len(component.read().m_Children)
                for before, after in zip(component.read().m_Children, children):
                    child = docs[int(after['fileID'])]
                    go_id = int(child.get('RectTransform', child.get('Transform'))['m_GameObject']['fileID'])
                    pending.append((before.read().m_GameObject.deref(), go_id))
    return docs, mapping


def root_layout(root, fields, payload, script_bindings, read):
    docs, mapping = root_mapping(root, payload)
    checked, projections = 0, []
    for pid, component in hierarchy(root).items():
        if component.type.name != 'MonoBehaviour':
            continue
        doc = docs[mapping[pid]]
        value = fields[pid]
        script = component.read(check_read=False).m_Script.read()
        if script.m_ClassName in ('ButtonSound', 'UIClickSound'):
            field = {'ButtonSound': 'ClickEvent', 'UIClickSound': 'AkEvent'}[script.m_ClassName]
            port = script_bindings[script.m_ClassName]
            assert doc['MonoBehaviour']['m_Script']['guid'] == port['pointer']['guid']
            assert ('public AudioClip ' + field).encode() in read(port['path'])
            assert re.search(rb'(?m)^guid: ' + port['pointer']['guid'].encode() + rb'\r?$', read(port['path'] + '.meta'))
            clip = doc['MonoBehaviour'][field]
            assert 'fileID' in clip and clip.keys() <= {'fileID', 'guid', 'type'}
            value = deepcopy(value)
            projections.append(dict(owner=pid, field=field, native=value[field], installed_pointer=clip, script=port['path']))
            value[field] = dict(m_FileID=0, m_PathID=0)
        try:
            field_layout(value, doc['MonoBehaviour'])
        except AssertionError as error:
            raise AssertionError((script.m_ClassName, pid, str(error))) from error
        checked += 1
    return checked, projections


def removed_bloom(before, after, payload, document):
    """Apply the official removal without regenerating the existing UI projection."""
    a, b = hierarchy(before), hierarchy(after)
    removed = a.keys() - b.keys()
    assert not b.keys() - a.keys() and len(removed) == 1, 'Unexpected hierarchy change'
    pid, = removed
    component = a[pid]
    assert component.type.name == 'MonoBehaviour'
    script = component.read(check_read=False).m_Script.read()
    assert script.m_ClassName == 'UIBloomGroup' and not script.m_Namespace
    docs, mapping = root_mapping(before, payload)
    local_id = mapping[pid]
    local = docs[local_id]['MonoBehaviour']
    assert local['m_Script']['guid'] == document['scripts']['UIBloomGroup']['pointer']['guid']
    owner = component.read(check_read=False).m_GameObject.deref()
    assert owner.path_id == before.path_id, 'Only the verified root bloom component is removed'
    fields = before.read_typetree(check_read=True)
    tree = before._get_typetree_node()
    writer = EndianBinaryWriter(endian=before.reader.endian)
    TypeTreeHelper.write_typetree(fields, tree, writer, before.assets_file)
    assert writer.bytes == before.get_raw_data(), 'Original GameObject roundtrip differs'
    fields['m_Component'] = [r for r in fields['m_Component'] if str(r['component']['m_PathID']) != pid]
    assert len(fields['m_Component']) + 1 == len(before.read().m_Component)
    writer = EndianBinaryWriter(endian=before.reader.endian)
    TypeTreeHelper.write_typetree(fields, tree, writer, before.assets_file)
    projected = copy(before)
    projected.reader = EndianBinaryReader(writer.bytes, endian=before.reader.endian)
    projected.byte_start, projected.byte_size = 0, len(writer.bytes)
    assert projected.get_raw_data() == writer.bytes
    compare(projected, after)
    text = payload.decode('utf8').replace('\r\n', '\n')
    assert len(re.findall(r'\{fileID: ' + str(local_id) + r'\}', text)) == 1, 'Removed component is still referenced'
    text, n = re.subn(r'(?m)^  - component: \{fileID: ' + str(local_id) + r'\}\n', '', text)
    assert n == 1
    text, n = re.subn(r'(?ms)^--- !u!114 &' + str(local_id) + r'\n.*?(?=^--- !u!|\Z)', '', text)
    assert n == 1
    converted = text.replace('\n', '\r\n' if b'\r\n' in payload else '\n').encode()
    current_docs, current_mapping = root_mapping(after, converted)
    assert {k: v for k, v in mapping.items() if k != pid} == current_mapping
    assert current_docs.keys() == docs.keys() - {local_id}
    info = dict(native_path_id=pid, local_file_id=local_id, script='UIBloomGroup',
        historical_sha256=sha(component.get_raw_data()), historical_installed_fields=local,
        owner_historical_sha256=sha(before.get_raw_data()), owner_without_component_sha256=sha(writer.bytes),
        format='Existing component class removed by current official prefab; remaining serialization and hierarchy unchanged')
    return converted, projected, info


def apply_particle(payload, component, root, proof):
    docs, mapping = root_mapping(root, payload)
    cid = mapping[str(component.path_id)]
    text = payload.decode('utf8').replace('\r\n', '\n')
    pattern = r'(?ms)^--- !u!' + str(int(component.type)) + ' &' + str(cid) + r'\n.*?(?=^--- !u!|\Z)'
    block, = re.findall(pattern, text)
    previous = block
    if component.type.name == 'ParticleSystemRenderer':
        assert set(proof['content_changes']) <= {'m_Mesh', 'm_RenderMode', 'm_Flip'}
        pointer = proof['mesh_pointer']
        replacements = dict(m_RenderMode='4', m_Flip='{x: 0, y: 1, z: 0}',
            m_Mesh='{fileID: 4300000, guid: ' + pointer['guid'] + ', type: 2}')
        for name, value in replacements.items():
            block, n = re.subn(r'(?m)^(  ' + name + r': )[^\n]*$', lambda m: m[1] + value, block)
            assert n == 1
    else:
        assert component.type.name == 'ParticleSystem'
        for field, change in proof['content_changes'].items():
            block = replace_scalar(block, tuple(field.split('/')), change['current'])
    same_format(pointer_layout(documents(previous.encode())), pointer_layout(documents(block.encode())))
    text, n = re.subn(pattern, lambda m: block, text)
    assert n == 1
    return text.replace('\n', '\r\n' if b'\r\n' in payload else '\n').encode()


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, bundle_inputs, writes = {}, [], [], {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    config = json.loads(read('official-source.json'))
    assert config['active'] == source.version
    roots = []
    for receipt in sorted((ROOT / 'assets/reference/official-map').glob('*current-minimap*-source-manifest.json')):
        document = json.loads(read(receipt.relative_to(ROOT).as_posix()))
        record = document.get('root_source')
        pointer = document.get('root_pointer')
        if not isinstance(record, dict) or not record.get('originalRoot') or not pointer:
            continue
        if pointer['type'] == 2:
            assert 'manager_fields' in document, ('Root catalog needs an explicit prefab projection', receipt)
            catalogs = []
            for path in document['outputs']:
                if not path.endswith('.asset'):
                    continue
                meta = read(path + '.meta')
                match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)
                if match and match[1].decode() == pointer['guid']:
                    catalogs.append(path)
            assert len(catalogs) == 1
            raw = read(catalogs[0])
            assert sha(raw) == document['outputs'][catalogs[0]]
            pointer = documents(raw)[pointer['fileID']]['MonoBehaviour']['ManagerPrefab']
        paths = []
        for path in document['outputs']:
            if not path.endswith('.prefab'):
                continue
            meta = read(path + '.meta')
            match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)
            if match and match[1].decode() == pointer['guid']:
                paths.append(path)
        assert len(paths) == 1, ('Unique installed root pointer required', receipt, paths)
        roots.append((receipt.relative_to(ROOT).as_posix(), document, record, paths[0]))
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith('.dll') or path.endswith('/code-manifest.json') or path.endswith('/global-metadata.dat'):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    particle_receipt = 'assets/reference/official-map/current-map13-ui-particles-source-manifest.json'
    particles = json.loads(read(particle_receipt))
    assert particles['manifest'] == source.version and particles['apk_sha256'] == source.apk_sha256
    particle_proofs = {}
    for output in particles['outputs']:
        for proof in output.get('sources', []):
            key = (proof['source']['bundle'], proof['source']['path_id'])
            assert key not in particle_proofs or particle_proofs[key] == proof
            particle_proofs[key] = proof
    for mesh in particles['outputs']:
        if mesh.get('pointer') and mesh['path'].endswith('.asset'):
            assert sha(read(mesh['path'])) == mesh['sha256']
            assert sha(read(mesh['path'] + '.meta')) == mesh['meta_sha256']
    original_objects, current_objects = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def historical(original):
            digest = original['bundle_hash']
            if digest in original_objects:
                return original_objects[digest]
            profile = config['profiles'][original['manifest']]
            target = ROOT / profile['cloud_cache'] / 'DefaultPackage' / (digest + '.bundle')
            assert target.resolve().is_relative_to((ROOT / '.tools/source-packages').resolve())
            paths = (target, ROOT / '.tools/source-packages/cloud/DefaultPackage' / (digest + '.bundle'))
            path = next((p for p in paths if p.exists()), target)
            if path.exists():
                raw = read(path.relative_to(ROOT).as_posix())
            elif original.get('apk_entry') in apk.available:
                raw = apk.archive.read(original['apk_entry'])
            else:
                url = original.get('url')
                if not url:
                    manifest, = [m for m in profile['manifests'] if m['package'] == 'DefaultPackage']
                    url = manifest['url'].rsplit('/', 1)[0] + '/' + digest + '.bundle'
                with urllib.request.urlopen(url, timeout=30) as response:
                    raw = response.read()
            assert hashlib.md5(raw).hexdigest() == digest and sha(raw) == original.get('bundle_sha256', original.get('raw_sha256'))
            if not path.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                path = target
                read(path.relative_to(ROOT).as_posix())
            env = UnityPy.load(Apk.decode(raw))
            original_objects[digest] = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
            bundle_inputs[digest] = dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw), source=original)
            return original_objects[digest]

        for receipt, document, record, path in roots:
            context = None
            try:
                original = record['originalSource']
                before = historical(original)[tuple(record['originalRoot'].split(':'))]
                name = original['bundle']
                if name not in current_objects:
                    current_objects[name] = {str(o.path_id): o for o in apk.objects(name)}
                after = current_objects[name][original['path_id']]
                assert before.type.name == after.type.name == 'GameObject'
                assert before.peek_name() == after.peek_name() == record['name']
                assert before.assets_file.name.lower() == after.assets_file.name.lower()
                a, b = hierarchy(before), hierarchy(after)
                payload, meta = read(path), read(path + '.meta')
                assert sha(payload) == document['outputs'][path]
                assert sha(meta) == document['outputs'][path + '.meta']
                previous_payload = payload
                removal = None
                projected = None
                if a.keys() != b.keys():
                    payload, projected, removal = removed_bloom(before, after, payload, document)
                objects, fields, indices, particle_changes = {}, {}, {}, {}
                for pid, obj in b.items():
                    context = dict(path_id=pid, type=obj.type.name)
                    previous = a[pid]
                    comparison_before = projected if projected is not None and pid == str(before.path_id) else previous
                    assert previous.type == obj.type and previous.assets_file.unity_version == obj.assets_file.unity_version
                    if obj.type.name == 'MonoBehaviour':
                        value = schemas.read(obj)
                        script = obj.read(check_read=False).m_Script.read()
                        full = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                        tree = schemas.tree(script.m_AssemblyName, full)
                        has_registry = any(n['type'] == 'ReferencedObject' for n in schemas.records[script.m_AssemblyName + ':' + full])
                        proof = managed_indices(previous, obj, value, tree, schemas, has_registry)
                    else:
                        value = obj.read_typetree(check_read=True)
                        if comparison_before.get_raw_data() == obj.get_raw_data():
                            for _, pointer in pointers(value):
                                i = pointer['m_FileID']
                                if i:
                                    assert previous.assets_file.externals[i - 1].path == obj.assets_file.externals[i - 1].path
                            proof = dict(changes=[], comparison='Complete native bytes and all used external entries identical')
                        else:
                            try:
                                proof = compare(comparison_before, obj)
                            except AssertionError:
                                assert obj.type.name in ('ParticleSystem', 'ParticleSystemRenderer')
                                migration = particle_proofs[(name, pid)]
                                assert migration['type'] == obj.type.name
                                assert migration['historical_identity'] == previous.assets_file.name.lower() + ':' + pid
                                assert migration['historical_object_sha256'] == sha(previous.get_raw_data())
                                assert migration['object_sha256'] == sha(obj.get_raw_data())
                                assert migration['content_changes']
                                assert migration['source'] == apk.provenance(obj)
                                payload = apply_particle(payload, obj, after, migration)
                                particle_changes[pid] = migration
                                proof = migration['normalization']
                    fields[pid] = value
                    objects[pid] = dict(type=obj.type.name, historical_sha256=sha(previous.get_raw_data()), sha256=sha(obj.get_raw_data()))
                    if proof['changes']:
                        indices[pid] = proof
                    for _, pointer in pointers(value):
                        if not pointer['m_FileID'] and str(pointer['m_PathID']) not in b:
                            x, y = previous.assets_file.objects[pointer['m_PathID']], obj.assets_file.objects[pointer['m_PathID']]
                            assert x.type == y.type and x.peek_name() == y.peek_name()
                layout_count, projections = root_layout(after, fields, payload, document['scripts'], read)
                outputs.append(dict(path=path, previous_sha256=sha(previous_payload), sha256=sha(payload), meta_sha256=sha(meta),
                    source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), objects=objects,
                    historical=dict(receipt=receipt, root=record), typed_reference_index_changes=indices,
                    installed_managed_field_layouts_checked=layout_count,
                    existing_field_projections=projections,
                    official_component_removal=removal,
                    current_particle_projections=particle_changes,
                    historical_external_table=[r.path for r in before.assets_file.externals],
                    current_external_table=[r.path for r in after.assets_file.externals],
                    format='Existing root/subtree projection, field layouts, local IDs and GUID retained; native changes limited to typed reference indices, explicitly recorded official component removal and previously authenticated current particle projections'))
                if payload != previous_payload:
                    writes[path] = payload
                inputs.pop(path)
            except (AssertionError, KeyError, ValueError, OSError) as error:
                pending.append(dict(path=path, receipt=receipt, reason=str(error), object=context))
            print('Compared minimap root:', path, 'bound:', len(outputs), 'pending:', len(pending), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_minimap_roots.py', 'bind_current_minimap_prefab_graphs.py', 'compare_native_pointer_indices.py', 'refresh_current_map13_ui_particles.py', 'refresh_current_weapon_meshes.py',
                 'bind_current_map14_environment_prefabs.py', 'current_component_schemas.py', 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for path, payload in writes.items():
        (ROOT / path).write_bytes(payload)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, historical_bundle_inputs=list(bundle_inputs.values()), schemas=schemas.records,
        operation='Bind only previously installed minimap roots, manager subtrees and HUD/panel projections selected by their original catalog GUIDs. Compare full current/historical native hierarchy bytes, typed PPtr identities and installed managed-field layouts; preserve authenticated detached-parent projections and loading identities. Same format/content requires no runtime validation. Changed objects and external payloads remain separately migrated; no unused resource is converted.')
    (work / 'minimap-root-selection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if outputs:
        (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
