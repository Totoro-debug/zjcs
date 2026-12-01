"""Resolve existing weapon effect materials through their current native consumers."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes import PPtr

from bind_current_material_fields import compare
from bind_current_materials import sha
from bind_current_weapon_materials import material as parse_material
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents
from replace_current_shader_supplements import encode


HISTORICAL = 'assets/reference/battle-animation/weapon-prefab-assets-source-manifest.json'
DEST = 'unity/Assets/Official/Combat/WeaponPrefabs/Resources/Combat/WeaponPrefabs/'
RECEIPT = 'assets/reference/current-weapon-effect-materials-source-manifest.json'


def material(raw):
    # AssetRipper writes Float32 negative zero as -0. Generic YAML integer
    # inference loses its sign; compare it as the original typed float value.
    normalized = re.sub(rb'(?m)(:[ \t]*)-0(?=[ \t]*(?:[,}\r\n]|$))', lambda m: m[1] + b'-0.0', raw)
    return parse_material(normalized)


def bind(work):
    assert not (ROOT / RECEIPT).exists()
    selected = OfficialSource()
    cache = selected.prepared_path / 'native-conversion'
    inputs = {}

    def receipt(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return json.loads(raw)

    historical = receipt(HISTORICAL)
    expected = {r['path']: r['sha256'] for r in historical['outputs']}
    guids, targets = {}, {}
    for row in receipt('assets/reference/current-weapon-materials-source-manifest.json')['outputs']:
        for reference in row['references']:
            guid, source = reference['pointer']['guid'], reference['source']
            if guid in guids:
                assert (guids[guid]['source']['bundle'], guids[guid]['source']['path_id']) == (source['bundle'], source['path_id'])
            guids[guid] = dict(source=source)
    for row in receipt('assets/reference/current-weapon-prefab-textures-source-manifest.json')['outputs']:
        path = row['path'] + '.meta'
        raw = (ROOT / path).read_bytes()
        assert sha(raw) == row['meta_sha256'], path
        inputs[path] = sha(raw)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()
        source = row['source']
        guids[guid] = dict(source=dict(bundle=Path(source['input']).name, path_id=str(source['path_id'])))
    shaders = [r for r in historical['outputs'] if r['path'].endswith('.shader')]
    assert len(shaders) == len(historical['shaders']) == 1
    shader_meta = shaders[0]['path'] + '.meta'
    raw = (ROOT / shader_meta).read_bytes()
    assert sha(raw) == expected[shader_meta]
    inputs[shader_meta] = sha(raw)
    guids[re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()] = dict(source=historical['shaders'][0]['source'])
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for row in historical['outputs']:
        path = row['path']
        if not path.endswith('.mat'):
            continue
        assert path not in dirty and path + '.meta' not in dirty, path
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        assert sha(raw) == row['sha256'] and sha(meta) == expected[path + '.meta'], path
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        targets[guid] = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), data=material(raw), candidates={})
    assert len(targets) == 424
    with CurrentNativeApk(cache, selected.version) as apk:
        routes = {r['path']: r for r in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))}
        for ordinal, original in enumerate(historical['originals'], 1):
            skin = original['id']
            relative = f'Prefabs/Appearance/PlayerPart/{skin}/{skin}_Integrated.prefab'
            route = routes['Assets/' + relative]
            root = apk.asset(route['bundle'], route['path'])
            old_path = DEST + relative
            old_raw = (ROOT / old_path).read_bytes()
            assert sha(old_raw) == expected[old_path], old_path
            inputs[old_path] = sha(old_raw)
            old_graph = documents(old_raw)
            source_path = f'unity/Assets/Official/Combat/WeaponPrefabs/Sources/{skin}.json'
            source_raw = (ROOT / source_path).read_bytes()
            inputs[source_path] = sha(source_raw)
            nodes = json.loads(source_raw)['nodes']
            source_children = defaultdict(list)
            for node in nodes:
                source_children[node['parent']].append(node)
            old_native_bindings = {}

            def old_walk(node, transform_id):
                transform = old_graph[transform_id]['Transform']
                go = old_graph[transform['m_GameObject']['fileID']]['GameObject']
                assert node['name'] == go['m_Name'], (skin, node['name'], go['m_Name'])
                for kind, class_id in [('MeshRenderer', 23), ('ParticleSystemRenderer', 199), ('SpriteRenderer', 212)]:
                    original_components = [r for r in node['components'] if r['type'] == kind]
                    local_components = [old_graph[c['component']['fileID']][kind] for c in go['m_Component']
                        if old_graph[c['component']['fileID']]['__class__'] == class_id]
                    assert len(original_components) == len(local_components), (skin, node['name'], kind)
                    for original_component, local_component in zip(original_components, local_components):
                        old_native_bindings[original_component['source']['path_id']] = dict(kind=kind,
                            original=original_component['fields'].get('m_Materials', []),
                            installed=local_component.get('m_Materials', []))
                children = source_children[str(node['game_object']['source']['path_id'])]
                assert len(children) == len(transform['m_Children']), (skin, node['name'])
                for child, local_child in zip(children, transform['m_Children']):
                    old_walk(child, local_child['fileID'])

            old_roots = [d['__id__'] for d in old_graph.values() if d['__class__'] == 4 and d['Transform']['m_Father']['fileID'] == 0]
            assert len(old_roots) == 1
            assert len(source_children[None]) == 1
            old_walk(source_children[None][0], old_roots[0])

            def visit(go, path):
                value = go.read()
                owner_path = path + '/' + value.m_Name
                children = None
                for pointer in value.m_Component:
                    component = pointer.component.deref()
                    kind = component.type.name
                    if kind == 'Transform':
                        children = component.read().m_Children
                    if kind not in ('MeshRenderer', 'ParticleSystemRenderer', 'SpriteRenderer'):
                        continue
                    previous = old_native_bindings.get(str(component.path_id))
                    if previous is None:
                        continue
                    assert previous['kind'] == kind
                    before, native_before = previous['installed'], previous['original']
                    current = component.read_typetree(check_read=True).get('m_Materials', [])
                    for index, pointer in enumerate(current):
                        if index >= len(before) or index >= len(native_before):
                            continue
                        if pointer['m_PathID'] != native_before[index]['m_PathID'] or not pointer['m_PathID']:
                            continue
                        target = targets.get(before[index].get('guid'))
                        if target is None:
                            continue
                        obj = PPtr(**pointer, assetsfile=component.assets_file).deref()
                        assert obj.type.name == 'Material'
                        key = obj.assets_file.name, str(obj.path_id)
                        entry = target['candidates'].setdefault(key, dict(obj=obj, consumers=[]))
                        entry['consumers'].append(dict(prefab=skin, node=owner_path, component_path_id=str(component.path_id), material_index=index))
                assert children is not None
                for index, child in enumerate(children):
                    visit(child.read().m_GameObject.deref(), owner_path + f'/{index}')

            visit(root, '')
            if ordinal % 50 == 0:
                print('Resolved effect-material consumers:', ordinal, flush=True)
        outputs, pending = [], []
        lookup_proof = None
        lookup_root = cache / 'native-export'
        for target in targets.values():
            if not target['candidates']:
                # Some existing materials have lost their scene consumer in the
                # current hierarchy. Export metadata is a search hint only; the
                # actual current object and all of its fields are checked below.
                meta_path = lookup_root / 'ExportedProject/Assets' / (target['path'].removeprefix(DEST) + '.meta')
                if meta_path.exists():
                    if lookup_proof is None:
                        lookup_proof = receipt((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix())
                        assert lookup_proof['manifest'] == selected.version
                        lookup_hashes = {r['path']: r['sha256'] for r in lookup_proof['outputs']}
                    meta_raw = meta_path.read_bytes()
                    assert sha(meta_raw) == lookup_hashes[meta_path.relative_to(lookup_root).as_posix()]
                    inputs[meta_path.relative_to(ROOT).as_posix()] = sha(meta_raw)
                    match = re.search(rb'(?m)^  assetBundleName: ([^\r\n]+)', meta_raw)
                    if match:
                        bundle = match[1].decode().strip() + '.bundle'
                        if bundle in apk.index:
                            objects = [o for o in apk.objects(bundle) if o.type.name == 'Material'
                                and o.read().m_Name == target['data']['m_Name']]
                            if len(objects) == 1:
                                obj = objects[0]
                                target['candidates'][(obj.assets_file.name, str(obj.path_id))] = dict(obj=obj, consumers=[],
                                    lookup=dict(path=meta_path.relative_to(ROOT).as_posix(), sha256=sha(meta_raw),
                                        verification='Existing canonical path metadata is only a bundle hint. Unique current native Material type/name and every material field and resolved dependency are independently compared.'))
            if not target['candidates']:
                pending.append(dict(path=target['path'], reason='Current native consumer binding requires recovery'))
                continue
            matches, errors = [], []
            for entry in target['candidates'].values():
                obj = entry['obj']
                try:
                    references = []
                    compare(obj.read_typetree(check_read=True), target['data'], obj, apk, guids, references, 'Material')
                    matches.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                        references=references, consumers=entry['consumers'], **({'lookup': entry['lookup']} if 'lookup' in entry else {})))
                except (ValueError, AssertionError, KeyError) as error:
                    errors.append(dict(source=apk.provenance(obj), reason=str(error), consumers=entry['consumers'],
                        **({'lookup': entry['lookup']} if 'lookup' in entry else {})))
            if errors:
                pending.append(dict(path=target['path'], reason='Current material fields or dependencies changed; migrate with its consumers', candidates=errors, matching_sources=matches))
            else:
                outputs.append(dict(path=target['path'], sha256=target['sha256'], meta_sha256=target['meta_sha256'], sources=matches))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for path in ['scripts/bind_current_weapon_effect_materials.py', 'scripts/bind_current_weapon_materials.py',
                 'scripts/bind_current_material_fields.py', 'scripts/refresh_current_weapon_meshes.py', 'scripts/current_native_apk.py']:
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    proof = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs, pending=pending,
        scope='Existing weapon prefab effect materials only. Recover the old local material binding by matching the complete historical source hierarchy, renderer classes and component order to the retained old prefab. Follow the same native renderer object and material pointer ID in the current official prefab, allowing child ordering or parent changes. Existing materials without a current scene consumer may use canonical-path metadata as a bundle search hint; the unique actual current native object, all fields and resolved dependency identities are independently checked. No managed-code or global exporter completion is assumed. Changed or unresolved bindings remain pending with their prefabs. No unused materials are converted and no same-format runtime validation is required.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound current effect materials:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    bind(work)
