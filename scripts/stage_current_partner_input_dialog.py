"""Stage the current installed input dialog graph, retaining local resource bindings."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr
from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_unchanged_map14_prefab_graphs import graph
from bind_current_884_shifted_ui_prefabs import canonical
from prepare_current_partner_native import documents
from inventory_resource_source_versions import sha

HISTORY = 'assets/reference/partner-input-dialog-source-manifest.json'
TARGET = 'unity/Assets/Official/Partners/UI/Input/InputDialog.prefab'
SPRITES = 'assets/reference/current-existing-sprites-source-manifest.json'


class UnityDumper(yaml.SafeDumper):
    pass


def unity_mapping(dumper, value):
    return dumper.represent_mapping('tag:yaml.org,2002:map', value.items(),
        flow_style=bool(value) and all(not isinstance(v, (dict, list)) for v in value.values()))


UnityDumper.add_representer(dict, unity_mapping)


def stage(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert history['manifest'] == '884_156692'
    assert history['installed_output_sha256'][TARGET] in (sha(before), sha(before.replace(b'\r\n', b'\n')))
    selected, = [r for r in history['native_recovery']['prefabs'] if r['name'] == 'InputDialog']
    origin = selected['originalSource']
    comparison = json.loads((work / 'comparison.json').read_bytes())
    download = comparison['downloads'][origin['bundle_hash']]
    bundle_path = Path(download['path'])
    assert bundle_path.resolve().parent == work and bundle_path.name == origin['bundle_hash'] + '.bundle'
    bundle = bundle_path.read_bytes()
    assert sha(bundle) == download['sha256'] == origin['bundle_sha256']
    old_env = UnityPy.load(Apk.decode(bundle))
    old, = [o for o in old_env.objects if str(o.path_id) == origin['path_id']]
    local = documents(before.decode('utf-8-sig'))
    mapping, external, scripts = {}, {}, {}

    def fields(obj):
        return schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)

    def pair_node(go, local_id):
        native = go.read_typetree(check_read=True)
        installed = local[local_id]['GameObject']
        assert native['m_Name'] == installed['m_Name']
        mapping[go.path_id] = local_id
        assert len(native['m_Component']) == len(installed['m_Component'])
        transform = None
        for left, right in zip(native['m_Component'], installed['m_Component']):
            obj = PPtr(**left['component'], assetsfile=go.assets_file).deref()
            file_id = right['component']['fileID']
            assert obj.type.name in local[file_id]
            mapping[obj.path_id] = file_id
            if obj.type.name in ('Transform', 'RectTransform'):
                transform = obj
            elif obj.type.name == 'MonoBehaviour':
                script = obj.read(check_read=False).m_Script.read()
                scripts[script.m_ClassName] = local[file_id]['MonoBehaviour']['m_Script']
        assert transform
        children = transform.read_typetree(check_read=True)['m_Children']
        local_children = local[mapping[transform.path_id]][transform.type.name]['m_Children']
        assert len(children) == len(local_children)
        for child, reference in zip(children, local_children):
            obj = PPtr(**child, assetsfile=go.assets_file).deref()
            pair_node(obj.read().m_GameObject.deref(), local[reference['fileID']][obj.type.name]['m_GameObject']['fileID'])

    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
        og, ng = graph(old), graph(current)
        pair_node(old, history['roots']['InputDialog']['fileID'])
        assert set(mapping) == {int(pid) for pid in og} and len(mapping) == len(local) == 209
        added, removed = set(ng) - set(og), set(og) - set(ng)
        assert len(added) == 6 and len(removed) == 1
        for pid in sorted(added):
            mapping[int(pid)] = int(sha(('current-input-dialog:' + pid).encode())[:15], 16)
        assert len(set(mapping.values())) == len(mapping)
        old_ext, new_ext = [e.path for e in old.assets_file.externals], [e.path for e in current.assets_file.externals]

        def learn(native, converted, owner):
            if isinstance(native, dict) and set(native) == {'m_FileID', 'm_PathID'}:
                if native['m_PathID'] and native['m_FileID'] and isinstance(converted, dict) and converted.get('guid'):
                    key = tuple(canonical(native, [e.path for e in owner.assets_file.externals]).values())
                    if key in external:
                        assert external[key] == converted
                    external[key] = converted
            elif isinstance(native, dict) and isinstance(converted, dict):
                for key in native.keys() & converted.keys():
                    learn(native[key], converted[key], owner)
            elif isinstance(native, (list, tuple)) and isinstance(converted, list) and len(native) == len(converted):
                for a, b in zip(native, converted):
                    learn(a, b, owner)

        for pid in sorted(set(og) & set(ng)):
            obj = old.assets_file.objects[int(pid)]
            learn(fields(obj), local[mapping[int(pid)]][obj.type.name], obj)
        sprite_proof = json.loads(read(SPRITES))
        assert sprite_proof['manifest'] == source.version
        sprite, = [r for r in sprite_proof['sprites'] if r['path'] == 'unity/Assets/Official/ProfessionUI/Native/Image/UI/Common/Common_Atlas/ImgLine.asset']
        assert sha(read(sprite['path'])) == sprite['sha256'] and sha(read(sprite['path'] + '.meta')) == sprite['meta_sha256']
        line = current.assets_file.objects[2326527658482929578]
        line_sprite = PPtr(**fields(line)['m_Sprite'], assetsfile=line.assets_file).deref()
        assert sha(line_sprite.get_raw_data()) == sprite['object_sha256']
        assert apk.provenance(line_sprite) == sprite['source']
        external[('archive:/cab-b162472e6e43e3e3d8cef5582d2f004d/cab-b162472e6e43e3e3d8cef5582d2f004d', -275994116814867042)] = dict(fileID=sprite['local_file_id'], guid=sprite['guid'], type=2)

        def project(value, owner, field=''):
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    if field == 'm_Script':
                        script = PPtr(**value, assetsfile=owner.assets_file).deref().read()
                        return scripts[script.m_ClassName]
                    if not value['m_FileID']:
                        return dict(fileID=mapping[value['m_PathID']])
                    key = tuple(canonical(value, new_ext).values())
                    return external[key]
                return {k: project(v, owner, k) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [project(v, owner) for v in value]
            return int(value) if isinstance(value, bool) else value

        after = deepcopy(local)
        changes = []
        for pid in sorted(removed):
            obj = old.assets_file.objects[int(pid)]
            assert obj.read(check_read=False).m_Script.read().m_ClassName == 'UIBloomGroup'
            del after[mapping[int(pid)]]
        for pid in sorted(set(og) & set(ng)):
            obj, previous = current.assets_file.objects[int(pid)], old.assets_file.objects[int(pid)]
            old_fields, new_fields = fields(previous), fields(obj)
            a, b = canonical(old_fields, old_ext), canonical(new_fields, new_ext)
            body = after[mapping[int(pid)]][obj.type.name]

            def patch(left, right, target, address=''):
                assert type(left) == type(right), address
                if isinstance(left, dict) and set(left) != {'m_FileID', 'm_PathID'}:
                    assert set(left) == set(right), address
                    for key in left:
                        if canonical(left[key], old_ext) != canonical(right[key], new_ext):
                            assert key in target, (pid, address, key)
                            target[key] = patch(left[key], right[key], target[key], address + '/' + key)
                    return target
                changes.append(dict(path_id=pid, field=address))
                return project(right, obj, address.rsplit('/', 1)[-1])

            if a != b:
                patch(old_fields, new_fields, body)
        for pid in sorted(added):
            obj = current.assets_file.objects[int(pid)]
            native = fields(obj)
            if obj.type.name == 'MonoBehaviour':
                name = obj.read(check_read=False).m_Script.read().m_ClassName
                template = next(v['MonoBehaviour'] for v in local.values() if 'MonoBehaviour' in v and v['MonoBehaviour'].get('m_Script') == scripts[name])
            else:
                template = next(v[obj.type.name] for v in local.values() if obj.type.name in v)
            body = deepcopy(template)
            for key, value in native.items():
                if key == 'm_Tag':
                    assert value == 0
                    body['m_TagString'] = 'Untagged'
                else:
                    assert key in body, (obj.type.name, key)
                    body[key] = project(value, obj, key)
            after[mapping[int(pid)]] = {obj.type.name: body}
        assert len(after) == 214
        pieces = ['%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n']
        classes = {int(pid): current.assets_file.objects[int(pid)].class_id for pid in ng}
        reverse = {local_id: native for native, local_id in mapping.items()}
        for file_id, document in after.items():
            pieces.append('--- !u!' + str(classes[reverse[file_id]]) + ' &' + str(file_id) + '\n')
            pieces.append(yaml.dump(document, Dumper=UnityDumper, sort_keys=False, allow_unicode=True, width=1000000))
        payload = ''.join(pieces).encode()
        assert documents(payload.decode()) == after
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
        current_source = apk.provenance(current)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    (work / 'input-dialog-candidate.prefab').write_bytes(payload)
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_source=origin, current_source=current_source, previous_graph=og, current_graph=ng,
        added=sorted(added), removed=sorted(removed), changes=changes, mapping=mapping,
        output=dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)),
        format_changed=True, installed=False, required_validation='Original native input dialog layout, submit/cancel/close, production text input and pointer ownership in isolated Unity Play Mode; inspect rendered result.')
    (work / 'input-dialog-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Staged current input dialog:', len(changes), 'changed fields; 6 added objects, 1 removed. Unity runtime validation required.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
