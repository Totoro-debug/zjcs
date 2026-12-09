"""Bind existing native home camera resources after strict field/reference comparison."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from types import SimpleNamespace
import requests

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import identity, pointer

RECEIPT = 'assets/reference/current-home-camera-prefabs-source-manifest.json'
HISTORY = 'assets/reference/home-camera-native-source-manifest.json'
TARGETS = ('unity/Assets/Official/Home/CameraNative/Main/MainCamera.prefab',
           'unity/Assets/Official/Home/CameraNative/UI/UICamera.prefab',
           'unity/Assets/Official/Home/CameraNative/UI/profile.asset',
           'unity/Assets/Official/Home/CameraNative/UI/bloom.asset')


def hierarchy(obj):
    if obj.type.name != 'GameObject': obj = obj.read(check_read=False).m_GameObject.deref()
    names = [obj.peek_name()]
    transform = obj.read().m_Component[0].component.read()
    while transform.m_Father.path_id:
        transform = transform.m_Father.read();names.append(transform.m_GameObject.read().m_Name)
    return list(reversed(names))


def reference(value, owner):
    index = value['m_FileID']
    cab = owner.assets_file.externals[index-1].path.split('/')[-1] if index else owner.assets_file.name
    return cab.lower() + ':' + str(value['m_PathID'])


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent input', name)
        raw = (ROOT / name).read_bytes();inputs[name] = sha(raw);return raw
    source = OfficialSource()
    history = json.loads(read(HISTORY));assert history['manifest'] == '884_156692'
    outputs = []
    for name in TARGETS:
        raw, meta = read(name), read(name + '.meta')
        assert history['installed_output_sha256'][name] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        assert history['installed_output_sha256'][name + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
        outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta)))
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items(): assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    raw_folder = work / 'camera-raw-only';raw_folder.mkdir(exist_ok=True)
    bundles = {}
    def legacy(origin):
        if origin['bundle_hash'] not in bundles:
            path = work / (origin['bundle_hash'] + '.bundle')
            if not path.exists():
                url = origin.get('url') or 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + path.name
                response = requests.get(url, timeout=(15, 60));response.raise_for_status()
                assert sha(response.content) == origin['raw_sha256'];path.write_bytes(response.content)
            raw = path.read_bytes()
            assert sha(raw) == origin['raw_sha256'] and len(raw) == origin['raw_size']
            assert hashlib.md5(raw).hexdigest() == origin['bundle_hash']
            environment = UnityPy.load(Apk.decode(raw));environment.path = str(raw_folder)
            bundles[origin['bundle_hash']] = environment
        return bundles[origin['bundle_hash']]
    selected = [history['free_camera']['recovery'], history['main_camera']['recovery'], history['main_camera']['ui_camera']['recovery']]
    origin = selected[0]['originalSource'];old = legacy(origin)
    mapping, pending, contexts, references, objects, selections = {}, [], [], [], [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current = apk.objects(origin['bundle'])
        old_paths = Counter(tuple(hierarchy(obj)) for obj in old.objects if obj.type.name == 'GameObject')
        current_paths = Counter(tuple(hierarchy(obj)) for obj in current if obj.type.name == 'GameObject')
        def add(a, b):
            assert a.type == b.type
            if identity(a) in mapping:
                assert mapping[identity(a)] == identity(b);return
            mapping[identity(a)] = identity(b);pending.append((a, b))
        def pair(a, b):
            assert a.peek_name() == b.peek_name();add(a, b)
            for u, v in zip(a.read().m_Component, b.read().m_Component, strict=True): add(u.component.deref(), v.component.deref())
            for u, v in zip(a.read().m_Component[0].component.read().m_Children, b.read().m_Component[0].component.read().m_Children, strict=True):
                pair(u.read().m_GameObject.deref(), v.read().m_GameObject.deref())
        for row in selected:
            a, = [obj for obj in old.objects if identity(obj) == row['originalRoot'].lower()]
            b, = [obj for obj in current if obj.type.name == 'GameObject' and obj.peek_name() == row['name']]
            assert hierarchy(a) == hierarchy(b)
            before = len(pending);pair(a, b)
            assert len(pending) - before == row['mapped_objects']
            selections.append(dict(name=row['name'], previous=identity(a), current=identity(b), objects=row['mapped_objects'], source=apk.provenance(b)))
        # The UI Volume's real profile and Bloom are outputs in this batch.
        ui_assets = history['main_camera']['ui_camera']['source_assets']
        for name in ('profile', 'bloom'):
            row = ui_assets[name];environment = legacy(row['provenance'])
            a, = [obj for obj in environment.objects if identity(obj) == row['original'].lower()]
            b, = [obj for obj in apk.objects(row['provenance']['bundle']) if identity(obj) == row['original'].lower()]
            assert sha(a.get_raw_data()) == row['sha256'];add(a, b)
        def equal(a, b, u, v, path):
            if isinstance(a, dict) and 'm_FileID' in a and 'm_PathID' in a:
                assert isinstance(b, dict) and 'm_FileID' in b and 'm_PathID' in b, path
                if not a['m_PathID'] or not b['m_PathID']:
                    assert a['m_PathID'] == b['m_PathID'] == 0, path;return
                xref, yref = reference(a, u), reference(b, v)
                if xref == yref:
                    references.append(dict(owner=identity(v), field=path, previous=xref, current=yref));return
                if xref in mapping:
                    assert mapping[xref] == yref, (path, xref, yref)
                else:
                    x, y = pointer(a, u), pointer(b, v);assert x.type == y.type
                    if x.type.name in ('GameObject', 'Transform', 'RectTransform'):
                        old_path, new_path = tuple(hierarchy(x)), tuple(hierarchy(y))
                        assert old_path == new_path and old_paths[old_path] == current_paths[new_path] == 1
                        mapping[xref] = yref
                        contexts.append(dict(previous=xref, current=yref, hierarchy=list(old_path), type=x.type.name,
                            previous_sha256=sha(x.get_raw_data()), sha256=sha(y.get_raw_data())))
                    else: add(x, y)
                references.append(dict(owner=identity(v), field=path, previous=xref, current=yref))
            elif isinstance(a, dict):
                assert isinstance(b, dict) and a.keys() == b.keys(), path
                for key in a: equal(a[key], b[key], u, v, path + '/' + str(key))
            elif isinstance(a, (list, tuple)):
                assert isinstance(b, (list, tuple)) and len(a) == len(b), path
                for index, (x, y) in enumerate(zip(a, b)): equal(x, y, u, v, path + '/' + str(index))
            elif isinstance(a, float): assert struct.pack('<d', a) == struct.pack('<d', b), (path, a, b)
            else: assert a == b, (path, a, b)
        for a, b in pending:
            if b.type.name == 'MonoBehaviour':
                left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree));right = schemas.read(b)
            else: left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
            equal(left, right, a, b, '')
            objects.append(dict(previous=identity(a), current=identity(b), type=b.type.name,
                previous_sha256=sha(a.get_raw_data()), sha256=sha(b.get_raw_data()), source=apk.provenance(b)))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/prepare_current_partner_native.py'):
        read(name)
    for name, digest in inputs.items(): assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        historical_sources=[dict(bundle=key, objects=len(env.objects)) for key, env in bundles.items()], selections=selections,
        objects=objects, mapping=mapping, references=references, context_targets=contexts,
        operation='Compare complete native home camera hierarchies in authored component/child order, strict complete old/current field decoding, exact float bits, original MonoScript descriptors and all actual pointer targets. Pair external scene context only by its unique complete hierarchy path. Compare the original/current UI Volume profile and Bloom explicitly. Same content and format: retain the four authenticated installed payloads, metadata and existing local camera/audio/ancestor adaptations without runtime validation. HomeFreeCamera is inspected only to resolve shared camera bindings; its output is maintained by its own current receipt.')
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    print('Bound existing current home camera prefabs and UI Volume assets:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
