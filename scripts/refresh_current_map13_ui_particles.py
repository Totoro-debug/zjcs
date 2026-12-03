"""Bind existing Map13 UI particle carriers and configuration to current native inputs."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import traceback

from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from compare_native_pointer_indices import compare
from bind_current_map14_environment_prefabs import pointers
from refresh_current_weapon_meshes import same_native_fields, same_format, documents
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter
from UnityPy.classes.PPtr import PPtr


HISTORY = 'assets/reference/official-map/map13-native-ui-particle-assets-source-manifest.json'
SOURCE = 'unity/Assets/Official/World/Map/13/Source/native-ui-components.json'
RECEIPT = 'assets/reference/official-map/current-map13-ui-particles-source-manifest.json'
CONFIG = 'unity/Assets/Official/World/Map/13/UIParticles/bindings.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scalar_changes(before, after, path=()):
    if isinstance(before, dict):
        assert before.keys() == after.keys(), ('Particle field schema changed', path)
        return sum((scalar_changes(v, after[k], path + (k,)) for k, v in before.items()), [])
    if isinstance(before, list):
        assert len(before) == len(after), ('Particle array content needs explicit migration', path)
        return sum((scalar_changes(v, after[i], path + (i,)) for i, v in enumerate(before)), [])
    equal = struct.pack('<f', before) == struct.pack('<f', after) if isinstance(before, float) else before == after
    return [] if equal else [(path, before, after)]


def replace_scalar(text, path, value):
    assert all(isinstance(k, str) for k in path), ('Particle array scalar needs explicit migration', path)
    lines = text.splitlines(keepends=True)
    start, end, indent = 0, len(lines), 2
    for ordinal, key in enumerate(path):
        matches = [i for i in range(start, end) if re.match(r'^' + ' ' * indent + re.escape(key) + r':', lines[i])]
        assert len(matches) == 1, (path, key, matches)
        index = matches[0]
        if ordinal == len(path) - 1:
            rendered = str(int(value)) if isinstance(value, bool) else str(value)
            lines[index] = ' ' * indent + key + ': ' + rendered + '\n'
        else:
            start = index + 1
            end = next((i for i in range(start, end) if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) <= indent), end)
            indent += 2
    return ''.join(lines)


def pointer_layout(value):
    if isinstance(value, dict):
        if 'fileID' in value and value.keys() <= {'fileID', 'guid', 'type'}:
            # Null/local/external targets are contents of the same Unity PPtr
            # field, not different asset serialization formats.
            return {'fileID': '0'}
        return {k: pointer_layout(v) for k, v in value.items()}
    if isinstance(value, list):
        return [pointer_layout(v) for v in value]
    return value


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, evidence, writes, meshes = {}, [], [], {}, {}, {}
    consumers, consumer_proofs = {}, []
    template_revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    export_raw = read(history['source']['path'])
    assert sha(export_raw) == history['source']['sha256']
    export = json.loads(export_raw)
    input_path = 'assets/reference/official-map/map13-native-ui-particle-input-source-manifest.json'
    input_raw = read(input_path)
    assert sha(input_raw) == next(r['sha256'] for r in export['inputs'] if r['path'] == input_path)
    historical_files = {r['serialized_file'].lower(): r for r in json.loads(input_raw)['serialized_files']}
    native_raw = read(SOURCE)
    assert next(r['sha256'] for r in export['inputs'] if r['path'] == SOURCE) == sha(native_raw)
    native = json.loads(native_raw)
    records = {r['identity']: r for r in native['objects']}
    installed = {r['path']: r for r in history['outputs']}
    config_raw, config_meta = read(CONFIG), read(CONFIG + '.meta')
    assert sha(config_raw) == installed[CONFIG]['sha256'] and sha(config_meta) == installed[CONFIG]['meta_sha256']
    config = json.loads(config_raw)
    assert config['carriers'] == history['carriers'] and config['coffee'] == history['coffee']
    assert len(config['carriers']) == 80 and len(config['coffee']) == 32
    old_envs, current_objects, panels = {}, {}, {}
    schemas = None
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def mesh_dependency(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            if key in meshes:
                return meshes[key]['pointer']
            cache = source.prepared_path / 'native-conversion'
            receipt_raw = read((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix())
            receipt = json.loads(receipt_raw)
            assert receipt['manifest'] == source.version
            relative = 'ExportedProject/Assets/Effect/textures_gen_meshes/' + obj.peek_name() + '.asset'
            expected, = [r for r in receipt['outputs'] if r['path'] == relative]
            raw = read((cache / 'native-export' / relative).relative_to(ROOT).as_posix())
            assert sha(raw) == expected['sha256']
            native_fields = obj.read_typetree(check_read=True)
            exported = documents(raw)[4300000]['Mesh']
            template_raw = subprocess.check_output(['git', 'show', template_revision + ':' + history['meshes'][0]['path']], cwd=ROOT)
            assert sha(template_raw) == installed[history['meshes'][0]['path']]['sha256']
            template = documents(template_raw)[4300000]['Mesh']
            same_format(template, exported)
            same_native_fields(native_fields, exported)
            assert exported['m_VertexData']['m_Channels'] == template['m_VertexData']['m_Channels']
            assert exported['m_IndexFormat'] == template['m_IndexFormat']
            path = 'unity/Assets/Official/World/Map/13/UIParticles/Meshes/' + sha(key.encode())[:16] + '.asset'
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            guid = hashlib.md5(('zjcs-map13-original-ui-particle:' + path).encode()).hexdigest()
            meta = ('fileFormatVersion: 2\nguid: ' + guid + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 4300000\n').encode()
            pointer = dict(fileID=4300000, guid=guid, type=2)
            writes[path], writes[path + '.meta'] = raw, meta
            record = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), pointer=pointer,
                format='Required current Mesh dependency; existing Mesh serialization, index format and complete vertex channel layout retained')
            meshes[key] = record
            return pointer

        def objects(record):
            original = record['source']
            name = original['bundle']
            if name not in old_envs:
                current_objects[name] = {str(o.path_id): o for o in apk.objects(name)}
                path = '.tools/source-packages/cloud/DefaultPackage/' + original['bundle_hash'] + '.bundle'
                old_envs[name] = {}
                if (ROOT / path).exists():
                    raw = read(path)
                    assert hashlib.md5(raw).hexdigest() == original['bundle_hash']
                    assert sha(raw) == original.get('bundle_sha256', original.get('raw_sha256'))
                    env = UnityPy.load(Apk.decode(raw))
                    old_envs[name] = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
            before = old_envs[name].get(tuple(record['identity'].split(':')))
            after = current_objects[name][original['path_id']]
            if before is not None:
                assert sha(before.get_raw_data()) == record['object_sha256'] and before.type == after.type
                assert before.assets_file.name.lower() == after.assets_file.name.lower()
            assert record['identity'].split(':')[0] == after.assets_file.name.lower()
            return before, after

        def component(record):
            nonlocal schemas
            identity = record['identity']
            if identity in evidence:
                return evidence[identity]
            before, after = objects(record)
            if after.type.name == 'MonoBehaviour':
                if schemas is None:
                    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
                    for path, digest in basis['inputs'].items():
                        if path.endswith('.dll') or path.endswith('/code-manifest.json') or path.endswith('/global-metadata.dat'):
                            assert sha(read(path)) == digest, path
                    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
                fields = schemas.read(after)
                script = after.read(check_read=False).m_Script.read()
                assert '.'.join(filter(None, (script.m_Namespace, script.m_ClassName))) == record['type']
                tree = schemas.tree(script.m_AssemblyName, record['type'])
            else:
                fields = after.read_typetree(check_read=True)
                assert after.type.name == record['type']
                tree = after._get_typetree_node()
            historical_file = historical_files[record['identity'].split(':')[0]]
            assert after.assets_file.unity_version == historical_file['unity_version']
            old_external = historical_file['externals']
            new_external = [r.path for r in after.assets_file.externals]
            restored_fields = copy.deepcopy(fields)
            content_changes = {}
            if after.type.name == 'ParticleSystem':
                actual_refs, prior_refs = dict(pointers(fields)), dict(pointers(record['fields']))
                assert actual_refs.keys() == prior_refs.keys()
                for field, pointer in actual_refs.items():
                    old_pointer = prior_refs[field]
                    assert pointer['m_PathID'] == old_pointer['m_PathID'] and bool(pointer['m_FileID']) == bool(old_pointer['m_FileID'])
                    if pointer['m_FileID']:
                        assert old_external[old_pointer['m_FileID'] - 1] == new_external[pointer['m_FileID'] - 1]
                for path, previous, current in scalar_changes(record['fields'], fields):
                    if path[-1] in ('m_FileID', 'm_PathID'):
                        continue
                    assert all(isinstance(k, str) for k in path)
                    content_changes['/'.join(path)] = dict(previous=previous, current=current)
                if content_changes:
                    # Every reference must still denote the original resource;
                    # scalar particle changes do not authorize new dependencies.
                    for field, pointer in pointers(fields):
                        old_pointer = dict(pointers(record['fields']))[field]
                        assert pointer['m_PathID'] == old_pointer['m_PathID']
                        if pointer['m_FileID']:
                            assert old_external[old_pointer['m_FileID'] - 1] == new_external[pointer['m_FileID'] - 1]
                    restored_fields = copy.deepcopy(record['fields'])
            if after.type.name == 'ParticleSystemRenderer':
                for name in ('m_Mesh', 'm_RenderMode', 'm_Flip'):
                    if fields[name] != record['fields'][name]:
                        content_changes[name] = dict(previous=record['fields'][name], current=fields[name])
                        restored_fields[name] = copy.deepcopy(record['fields'][name])
            old_refs, new_refs = dict(pointers(record['fields'])), dict(pointers(restored_fields))
            assert old_refs.keys() == new_refs.keys(), ('Pointer fields changed', sorted(old_refs.keys() - new_refs.keys()), sorted(new_refs.keys() - old_refs.keys()))
            replacements, changes = {}, []
            for field, pointer in pointers(restored_fields):
                old = old_refs[field]
                assert pointer['m_PathID'] == old['m_PathID'] and bool(pointer['m_FileID']) == bool(old['m_FileID']), ('Pointer target changed', field, old, pointer)
                if pointer['m_FileID']:
                    if not (after.type.name == 'ParticleSystemRenderer' and field == '/m_Mesh' and 'm_Mesh' in content_changes) and after.type.name != 'ParticleSystem':
                        assert old_external[old['m_FileID'] - 1] == new_external[pointer['m_FileID'] - 1], ('External identity changed', field)
                if pointer['m_FileID'] != old['m_FileID']:
                    replacements[struct.pack('<iq', pointer['m_FileID'], pointer['m_PathID'])] = struct.pack('<iq', old['m_FileID'], old['m_PathID'])
                    changes.append(dict(field=field, current_file_id=pointer['m_FileID'], historical_file_id=old['m_FileID']))
                    pointer['m_FileID'] = old['m_FileID']
            same_native_fields(record['fields'], restored_fields)
            same_native_fields(restored_fields, record['fields'])
            raw = after.get_raw_data()
            if content_changes:
                writer = EndianBinaryWriter(endian=after.reader.endian)
                TypeTreeHelper.write_typetree(fields, tree, writer, after.assets_file)
                assert writer.bytes == raw, 'Current renderer typed roundtrip differs'
                writer = EndianBinaryWriter(endian=after.reader.endian)
                TypeTreeHelper.write_typetree(restored_fields, tree, writer, after.assets_file)
                restored = writer.bytes
            else:
                restored = re.sub(b'|'.join(re.escape(key) for key in replacements), lambda match: replacements[match[0]], raw) if replacements else raw
            assert sha(restored) == record['object_sha256'], 'Native bytes differ beyond typed PPtr indices'
            decoded = TypeTreeHelper.read_typetree(tree, EndianBinaryReader(restored, endian=after.reader.endian),
                as_dict=True, assetsfile=after.assets_file, byte_size=len(restored), check_read=True)
            same_native_fields(decoded, record['fields'])
            same_native_fields(record['fields'], decoded)
            normalization = dict(restored_historical_sha256=sha(restored), changes=changes)
            result = dict(source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), type=after.type.name,
                historical_identity=identity, historical_object_sha256=record['object_sha256'],
                normalization=normalization, content_changes=content_changes)
            if content_changes and after.type.name == 'ParticleSystemRenderer':
                assert fields['m_RenderMode'] == 4 and fields['m_Flip'] == dict(x=0.0, y=1.0, z=0.0)
                mesh = PPtr(**fields['m_Mesh'], assetsfile=after.assets_file).deref()
                result['mesh_pointer'] = mesh_dependency(mesh)
            evidence[identity] = result
            return result

        def at(panel, indices):
            if panel not in panels:
                root, = [r['hierarchy']['object'] for r in native['prefabs'] if r['key'] == panel]
                _, panels[panel] = objects(records[root])
            obj = panels[panel]
            for i in indices:
                transform, = [p.component.deref() for p in obj.read().m_Component if p.component.type.name in ('Transform', 'RectTransform')]
                obj = transform.read().m_Children[i].read().m_GameObject.deref()
            return obj

        for carrier in config['carriers']:
            path = carrier['path']
            try:
                renderer = records[carrier['original_renderer_identity']]
                ps, = [r for r in records.values() if r['type'] == 'ParticleSystem' and
                    r['identity'].split(':')[0] == renderer['identity'].split(':')[0]
                    and r['fields']['m_GameObject'] == renderer['fields']['m_GameObject']]
                components = [component(renderer), component(ps)]
                current_go = at(carrier['panel'], carrier['indices'])
                assert current_go.path_id == renderer['fields']['m_GameObject']['m_PathID']
                payload, meta = read(path), read(path + '.meta')
                record = installed[path]
                assert sha(payload) == record['sha256'] and sha(meta) == record['meta_sha256']
                converted = payload
                renderer_proof = components[0]
                if any(proof['content_changes'] for proof in components):
                    text = payload.decode('utf8')
                    newline = '\r\n' if '\r\n' in text else '\n'
                    text = text.replace('\r\n', '\n')
                    if renderer_proof['content_changes']:
                        pointer = renderer_proof['mesh_pointer']
                        replacements = dict(m_RenderMode='4', m_Flip='{x: 0, y: 1, z: 0}',
                            m_Mesh='{fileID: 4300000, guid: ' + pointer['guid'] + ', type: 2}')
                        for name, value in replacements.items():
                            text, count = re.subn(r'(?m)^(  ' + name + r': )[^\n]*$', lambda match: match[1] + value, text)
                            assert count == 1, name
                    for field, change in components[1]['content_changes'].items():
                        text = replace_scalar(text, tuple(field.split('/')), change['current'])
                    converted = text.replace('\n', newline).encode()
                    same_format(pointer_layout(documents(payload)), pointer_layout(documents(converted)))
                    writes[path] = converted
                    consumer_path = 'unity/Assets/Game/Resources/Map13/UI/' + carrier['panel'] + '.prefab'
                    if consumer_path not in consumers:
                        consumer_raw = read(consumer_path)
                        consumers[consumer_path] = dict(previous=consumer_raw, text=consumer_raw.decode('utf8').replace('\r\n', '\n'))
                    consumer = consumers[consumer_path]
                    docs = documents(consumer['text'].encode())
                    go_id, = [i for i, d in docs.items() if d['__class__'] == 1 and d['GameObject']['m_Name'] == carrier['panel']]
                    for child_index in carrier['indices']:
                        go = docs[go_id]['GameObject']
                        transform_id, = [p['component']['fileID'] for p in go['m_Component'] if docs[p['component']['fileID']]['__class__'] in (4, 224)]
                        transform = docs[transform_id].get('RectTransform', docs[transform_id].get('Transform'))
                        child = docs[transform['m_Children'][child_index]['fileID']]
                        go_id = child.get('RectTransform', child.get('Transform'))['m_GameObject']['fileID']
                    ids = [p['component']['fileID'] for p in docs[go_id]['GameObject']['m_Component']]
                    for class_id, kind, proof in ((199, 'ParticleSystemRenderer', components[0]), (198, 'ParticleSystem', components[1])):
                        component_id, = [i for i in ids if docs[i]['__class__'] == class_id]
                        pattern = r'(?ms)^--- !u!' + str(class_id) + ' &' + str(component_id) + r'\n.*?(?=^--- !u!|\Z)'
                        block, = re.findall(pattern, consumer['text'])
                        previous_block = block
                        if class_id == 199 and proof['content_changes']:
                            pointer = proof['mesh_pointer']
                            for name, value in dict(m_RenderMode='4', m_Flip='{x: 0, y: 1, z: 0}',
                                m_Mesh='{fileID: 4300000, guid: ' + pointer['guid'] + ', type: 2}').items():
                                block, count = re.subn(r'(?m)^(  ' + name + r': )[^\n]*$', lambda m: m[1] + value, block)
                                assert count == 1, (consumer_path, component_id, name)
                        elif class_id == 198:
                            for field, change in proof['content_changes'].items():
                                block = replace_scalar(block, tuple(field.split('/')), change['current'])
                        same_format(pointer_layout(documents(previous_block.encode())), pointer_layout(documents(block.encode())))
                        consumer['text'], count = re.subn(pattern, lambda m: block, consumer['text'])
                        assert count == 1
                    consumer_proofs.append(dict(installed_path=consumer_path, indices=carrier['indices'], carrier_path=path,
                        sources=components, scope='Only the native particle/renderer component projection; other prefab contents retain independent provenance'))
                outputs.append(dict(path=path, sha256=sha(converted), previous_sha256=sha(payload), meta_sha256=sha(meta),
                    sources=components, historical=dict(receipt=HISTORY, record=record),
                    current_hierarchy_indices=carrier['indices'], panel=carrier['panel'],
                    format='Existing particle/renderer serialization layout and metadata retained; changed direction-guide render mode, flip and required mesh references migrated without altering other fields'))
                inputs.pop(path)
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(path=path, reason=str(error), location=traceback.extract_tb(error.__traceback__)[-1].lineno))
        coffee_proofs = []
        for item in config['coffee']:
            try:
                record = records[item['source_identity']]
                original = component(record)
                _, obj = objects(record)
                if schemas is None:
                    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
                    for path, digest in basis['inputs'].items():
                        if path.endswith('.dll') or path.endswith('/code-manifest.json') or path.endswith('/global-metadata.dat'):
                            assert sha(read(path)) == digest, path
                    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
                fields = schemas.read(obj)
                same_native_fields(fields, record['fields'])
                same_native_fields(record['fields'], fields)
                assert at(item['panel'], item['indices']).path_id == fields['m_GameObject']['m_PathID']
                canvas, = [r for r in records.values() if r['type'] == 'CanvasRenderer' and
                    r['identity'].split(':')[0] == record['identity'].split(':')[0] and
                    r['fields']['m_GameObject'] == record['fields']['m_GameObject']]
                canvas_proof = component(canvas)
                _, canvas_obj = objects(canvas)
                assert canvas_obj.read().m_CullTransparentMesh == item['canvas_cull_transparent']
                assert len(fields['m_Particles']) == len(item['particles'])
                for pointer, target in zip(fields['m_Particles'], item['particles']):
                    assert pointer['m_FileID'] == 0
                    particle = obj.assets_file.objects[pointer['m_PathID']]
                    assert particle.type.name == 'ParticleSystem'
                    assert particle.read().m_GameObject.path_id == at(item['panel'], target['indices']).path_id
                coffee_proofs.append(dict(panel=item['panel'], indices=item['indices'], source=original, canvas_source=canvas_proof))
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(source_identity=item['source_identity'], reason=str(error)))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('refresh_current_map13_ui_particles.py', 'compare_native_pointer_indices.py',
                 'current_native_apk.py', 'official_apk.py', 'current_component_schemas.py', 'official_unity_schema.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    if not pending:
        for path, consumer in consumers.items():
            raw = consumer['text'].replace('\n', '\r\n' if b'\r\n' in consumer['previous'] else '\n').encode()
            writes[path] = raw
            inputs.pop(path)
            for proof in consumer_proofs:
                if proof['installed_path'] == path:
                    proof['previous_installed_sha256'] = sha(consumer['previous'])
                    proof['installed_sha256'] = sha(raw)
        config['manifest'] = source.version
        raw = (json.dumps(config, ensure_ascii=False, indent=2) + '\n').encode()
        writes[CONFIG] = raw
        outputs.append(dict(path=CONFIG, previous_sha256=sha(config_raw), sha256=sha(raw), meta_sha256=sha(config_meta),
            format='Existing binding configuration schema and ordered selections retained; manifest updated'))
        inputs.pop(CONFIG)
        importer_path = 'unity/Assets/Game/Editor/Map13UiParticles/OfficialMap13UiParticleTools.cs'
        importer = read(importer_path)
        assert importer.count(b'data.manifest != "871_156598"') == 1
        converted = importer.replace(b'data.manifest != "871_156598"', b'data.manifest != "911_156995"')
        writes[importer_path] = converted
        inputs.pop(importer_path)
        outputs.append(dict(path=importer_path, previous_sha256=sha(importer), sha256=sha(converted),
            operation='Synchronize the existing importer source version constraint with its verified current binding configuration'))
    elif writes:
        # Do not install dependency additions or partial carrier edits before the
        # entire existing binding set is established.
        raise ValueError('Particle changes remain unresolved: ' + str(pending))
    for path, raw in writes.items():
        (ROOT / path).write_bytes(raw)
    outputs.extend(meshes.values())
    retired = []
    old_mesh = history['meshes'][0]['path']
    assert old_mesh.startswith('unity/Assets/Official/World/Map/13/UIParticles/Meshes/')
    old_meta = old_mesh + '.meta'
    old_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / old_meta).read_bytes())[1].decode()
    references = subprocess.run(['rg', '-l', '--fixed-strings', old_guid, 'unity/Assets'], cwd=ROOT, capture_output=True)
    assert references.returncode in (0, 1)
    remaining = [p for p in references.stdout.decode().splitlines() if (ROOT / p).resolve() != (ROOT / old_meta).resolve()]
    if not remaining:
        assert sha((ROOT / old_mesh).read_bytes()) == installed[old_mesh]['sha256']
        assert sha((ROOT / old_meta).read_bytes()) == installed[old_mesh]['meta_sha256']
        (ROOT / old_mesh).unlink()
        (ROOT / old_meta).unlink()
        retired.append(dict(historical=dict(path=old_mesh, sha256=installed[old_mesh]['sha256'], meta_sha256=installed[old_mesh]['meta_sha256'], revision=template_revision),
            reason='No remaining Unity GUID consumers after migrating the current direction-guide components; historical template is read from Git'))
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, coffee=coffee_proofs, component_installations=consumer_proofs, retired_resources=retired,
        historical_mesh_template=dict(revision=template_revision, path=old_mesh, sha256=installed[old_mesh]['sha256']),
        schemas=schemas.records if schemas else {},
        operation='Bind only existing UI particle carriers after full native byte and typed PPtr comparison; independently check current hierarchy indices and Coffee field/order projections. Preserve carrier format and GUIDs without runtime validation. Dependency payloads and UI prefab/runtime code retain independent sources; unused resources are not converted.')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'ui-particle-selection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if outputs:
        (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Current UI particle carriers:', len(outputs), 'Coffee bindings:', len(coffee_proofs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
