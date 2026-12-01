"""Replace existing native weapon Mesh assets, preserving their Unity identities."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml
from UnityPy.classes import PPtr

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from replace_current_shader_supplements import encode


RECEIPT = 'assets/reference/current-weapon-meshes-source-manifest.json'
HISTORICAL = 'assets/reference/battle-animation/weapon-prefab-assets-source-manifest.json'
DEST = 'unity/Assets/Official/Combat/WeaponPrefabs/Resources/Combat/WeaponPrefabs/'


def documents(raw):
    text = raw.decode('utf-8-sig')
    text = re.sub(r'^%[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^--- !u!(\d+) &(\d+)[^\n]*', r'---\n__class__: \1\n__id__: \2', text, flags=re.M)
    def ids(value):
        if isinstance(value, list):
            return [ids(v) for v in value]
        if isinstance(value, dict):
            return {k: int(v) if k in ('__id__', '__class__', 'fileID') else ids(v) for k, v in value.items()}
        return value
    return {int(d['__id__']): ids(d) for d in yaml.load_all(text, Loader=getattr(yaml, 'CBaseLoader', yaml.BaseLoader))}


def same_native_fields(native, exported, path=()):
    """Compare every native field, retaining binary hex and float32 precision."""
    if isinstance(native, dict):
        for key, value in native.items():
            if key == 'm_DataSize' and isinstance(value, (bytes, bytearray)):
                assert int(exported[key]) == len(value), path
                assert exported['_typelessdata'].lower() == bytes(value).hex(), path
            else:
                assert key in exported, path + (key,)
                same_native_fields(value, exported[key], path + (key,))
    elif isinstance(native, (bytes, bytearray)):
        assert bytes(native).hex() == exported.lower(), path
    elif isinstance(native, list):
        if isinstance(exported, list):
            assert len(native) == len(exported), path
            for a, b in zip(native, exported):
                same_native_fields(a, b, path)
        else:
            width = 4 if path[-1] == 'm_BoneNameHashes' or path[-2:] == ('m_VariableBoneCountWeights', 'm_Data') else 1
            raw = b''.join(struct.pack('<I', n) for n in native) if width == 4 else bytes(native)
            assert raw.hex() == exported.lower(), path
    elif isinstance(native, float):
        assert struct.pack('<f', native) == struct.pack('<f', float(exported)), (path, native, exported)
    elif isinstance(native, (int, bool)):
        assert int(native) == int(exported), path
    else:
        assert native == exported, (path, native, exported)


def same_format(before, after):
    if isinstance(before, dict) and isinstance(after, dict):
        assert before.keys() == after.keys(), 'Mesh field schema changed'
        for key in before:
            if key == 'serializedVersion':
                assert before[key] == after[key], 'Mesh serialization version changed'
            same_format(before[key], after[key])
    elif isinstance(before, list) and isinstance(after, list) and before and after:
        same_format(before[0], after[0])


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    exported = cache / 'native-export/ExportedProject/Assets'
    native_receipt = cache / 'native-export-source-manifest.json'
    proof = json.loads(native_receipt.read_bytes())
    assert proof['manifest'] == source.version
    # Mesh verification below is independent of managed code and compares every
    # current native serialized field. The full exporter is not certified here.
    current_code_sha = sha((source.prepared_path / 'code-manifest.json').read_bytes())
    verified = {r['path']: r['sha256'] for r in proof['outputs']}
    historical = json.loads((ROOT / HISTORICAL).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {HISTORICAL: sha((ROOT / HISTORICAL).read_bytes()),
              native_receipt.relative_to(ROOT).as_posix(): sha(native_receipt.read_bytes())}

    def read(path):
        raw = path.read_bytes()
        assert sha(raw) == verified[path.relative_to(cache / 'native-export').as_posix()], path
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return raw

    candidates, existing, outputs, pending = {}, {}, [], []
    for row in historical['outputs']:
        path = row['path']
        if not path.startswith(DEST) or not path.endswith('.asset'):
            continue
        raw = (ROOT / path).read_bytes()
        if not re.search(rb'^--- !u!43 &', raw, re.M):
            continue
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent Mesh modification', path)
        assert sha(raw) == row['sha256'], ('Unrecorded existing Mesh payload', path)
        existing[guid((ROOT / (path + '.meta')).read_bytes())] = dict(path=path, raw=raw)
        native = exported / path.removeprefix(DEST)
        if not native.exists():
            pending.append(dict(path=path, reason='Current exporter relocated or renamed this dependency; resolve with its consumer prefab'))
            continue
        native_raw, native_meta = read(native), read(Path(str(native) + '.meta'))
        before, after = documents(raw), documents(native_raw)
        assert len(before) == len(after) == 1
        old, new = next(iter(before.values())), next(iter(after.values()))
        assert old['__class__'] == new['__class__'] == 43 and old['__id__'] == new['__id__'] == 4300000
        same_format(old['Mesh'], new['Mesh'])
        assert not re.search(rb'guid: [a-f0-9]{32}', native_raw), ('Unexpected Mesh dependency', path)
        candidates[guid(native_meta)] = dict(path=path, raw=native_raw, previous_sha256=sha(raw),
            meta_sha256=sha((ROOT / (path + '.meta')).read_bytes()), native=native, sources={})

    with CurrentNativeApk(cache, source.version) as apk:
        routes = {r['path']: r for r in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))}
        for ordinal, original in enumerate(historical['originals'], 1):
            skin = original['id']
            relative = f'Prefabs/Appearance/PlayerPart/{skin}/{skin}_Integrated.prefab'
            route = routes['Assets/' + relative]
            root = apk.asset(route['bundle'], route['path'])
            graph = documents(read(exported / relative))
            previous_path = DEST + relative
            previous_raw = (ROOT / previous_path).read_bytes()
            inputs[previous_path] = sha(previous_raw)
            previous_graph = documents(previous_raw)
            roots = [d for d in graph.values() if d['__class__'] == 4 and d['Transform']['m_Father']['fileID'] == 0]
            assert len(roots) == 1, skin

            def visit(native_go, export_go_id):
                native_value = native_go.read()
                exported_go = graph[export_go_id]['GameObject']
                assert native_value.m_Name == exported_go['m_Name'], skin
                assert len(native_value.m_Component) == len(exported_go['m_Component']), skin
                children = None
                for pointer, exported_pointer in zip(native_value.m_Component, exported_go['m_Component']):
                    component = pointer.component.deref()
                    exported_component = graph[exported_pointer['component']['fileID']]
                    assert int(component.type) == exported_component['__class__'], (skin, component.type)
                    kind = component.type.name
                    fields = exported_component[kind]
                    if kind == 'Transform':
                        children = (component.read().m_Children, fields['m_Children'])
                    if kind not in ('MeshFilter', 'ParticleSystemRenderer'):
                        continue
                    native_fields = component.read_typetree(check_read=True)
                    for name in ('m_Mesh', 'm_Mesh1', 'm_Mesh2', 'm_Mesh3'):
                        ptr = fields.get(name, {})
                        selected = candidates.get(ptr.get('guid'))
                        if not ptr.get('fileID'):
                            continue
                        mesh = PPtr(**native_fields[name], assetsfile=component.assets_file).deref()
                        assert mesh.type.name == 'Mesh'
                        mesh_fields = mesh.read_typetree(check_read=True)
                        if selected is None:
                            old_component = previous_graph.get(exported_pointer['component']['fileID'], {}).get(kind, {})
                            old_mesh = existing.get(old_component.get(name, {}).get('guid'))
                            if old_mesh is None:
                                continue  # A genuinely new dependency belongs with its prefab update.
                            # Match the current exported GUID, not a historical
                            # dependency ordinal or an exporter filename suffix.
                            stem = re.sub(r'[^a-z0-9]', '', mesh_fields['m_Name'].lower())
                            matches = []
                            for relative_asset in verified:
                                if not relative_asset.endswith('.asset.meta'):
                                    continue
                                asset = Path(relative_asset[:-5])
                                if not re.sub(r'[^a-z0-9]', '', asset.stem.lower()).startswith(stem):
                                    continue
                                path = cache / 'native-export' / asset
                                if guid(read(Path(str(path) + '.meta'))) == ptr.get('guid'):
                                    matches.append(path)
                            assert len(matches) == 1, (skin, name, mesh_fields['m_Name'], matches)
                            native = matches[0]
                            native_raw = read(native)
                            converted = next(iter(documents(native_raw).values()))
                            before = next(iter(documents(old_mesh['raw']).values()))
                            assert converted['__class__'] == before['__class__'] == 43
                            assert converted['__id__'] == before['__id__'] == 4300000
                            same_format(before['Mesh'], converted['Mesh'])
                            assert not re.search(rb'guid: [a-f0-9]{32}', native_raw)
                            selected = dict(path=old_mesh['path'], raw=native_raw, previous_sha256=sha(old_mesh['raw']),
                                meta_sha256=sha((ROOT / (old_mesh['path'] + '.meta')).read_bytes()), native=native, sources={})
                            candidates[ptr['guid']] = selected
                        converted = next(iter(documents(selected['raw']).values()))['Mesh']
                        assert mesh_fields['m_Name'] == converted['m_Name'], (skin, name)
                        same_native_fields(mesh_fields, converted)
                        key = (mesh.assets_file.name, str(mesh.path_id))
                        selected['sources'][key] = dict(source=apk.provenance(mesh),
                            object_sha256=sha(mesh.get_raw_data()), consumer=skin, field=name)
                assert children is not None and len(children[0]) == len(children[1]), skin
                for native_child, exported_child in zip(*children):
                    visit(native_child.read().m_GameObject.deref(), graph[exported_child['fileID']]['Transform']['m_GameObject']['fileID'])

            visit(root, roots[0]['Transform']['m_GameObject']['fileID'])
            if ordinal % 50 == 0:
                print('Bound current weapon Mesh consumers:', ordinal, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for row in candidates.values():
        if not row['sources']:
            pending.append(dict(path=row['path'], reason='No current native consumer binding in the existing prefab scope'))
            continue
        path = row['path']
        target = work / 'mesh-staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(row['raw'])
        outputs.append(dict(path=path, previous_sha256=row['previous_sha256'], sha256=sha(row['raw']),
            meta_sha256=row['meta_sha256'], sources=list(row['sources'].values()),
            export=row['native'].relative_to(ROOT).as_posix(), format='Unity Mesh class 43, local fileID 4300000; unchanged serialized field schema'))
    grouped = {}
    for row in outputs:
        grouped.setdefault(row['path'], []).append(row)
    outputs = []
    for path, rows in grouped.items():
        if len({r['sha256'] for r in rows}) != 1:
            pending.append(dict(path=path, reason='Current consumers split the formerly shared Mesh into distinct payloads; migrate their prefab bindings together'))
            continue
        row = rows[0]
        row['sources'] = [source for r in rows for source in r['sources']]
        outputs.append(row)
    installed = {r['path'] for r in outputs}
    pending = [r for r in pending if r['path'] not in installed]
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        managed_code=dict(current_sha256=current_code_sha, exporter_sha256=proof['code_manifest_sha256'],
            applicability='No managed fields or scripts are converted. Every selected Mesh field is independently compared to the current native object, including complete binary buffers and float32 values.'),
        generator=dict(path='scripts/refresh_current_weapon_meshes.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=[dict(path=p, sha256=s) for p, s in inputs.items()], outputs=outputs, pending=pending,
        scope='Existing standalone weapon Mesh assets only, bound through current native prefab component pointers and their corresponding verified exporter GUIDs. Preserve existing paths and meta files. Same serialized format: no runtime validation required. The global exporter receipt remains incomplete; only the selected hash-verified outputs are consumed. No unused Mesh assets are added.')
    (work / 'mesh-plan.json').write_bytes(encode(plan))
    print('Staged current weapon Mesh assets:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    target = ROOT / RECEIPT
    assert not target.exists(), target
    plan = json.loads((work / 'mesh-plan.json').read_bytes())
    for row in plan['inputs'] + [plan['generator']]:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
        assert sha((work / 'mesh-staged' / row['path']).read_bytes()) == row['sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((work / 'mesh-staged' / row['path']).read_bytes())
    target.write_bytes(encode(plan))
    print('Installed current weapon Mesh assets:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work)
