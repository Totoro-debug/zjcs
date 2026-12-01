"""Stage current native weapon prefabs through the existing source recovery tools."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import re

import yaml
from UnityPy.classes import PPtr

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, documents, identity
from prepare_unity_profession_reward_sprites import Dumper
from replace_current_shader_supplements import encode


PREFIX = 'unity/Assets/Official/Combat/WeaponPrefabs/Resources/Combat/WeaponPrefabs/'
SCRIPT_ROOT = 'unity/Assets/Game/Runtime/'
SCRIPTS = {
    'AppearanceSkeletonPart': 'Official/ProfessionUI/AppearanceSkeletonPart.cs',
    'SkeletonRendererFollower': 'Official/ProfessionUI/SkeletonRendererFollower.cs',
    'AppearanceSystem.AppearanceRendererLite': 'Official/ProfessionUI/AppearanceRendererLite.cs',
    'AppearanceSystem.SkeletonBoneController': 'Official/ProfessionUI/SkeletonBoneController.cs',
    'AppearanceSystem.SkeletonBoneRotOverride': 'Official/ProfessionUI/SkeletonBoneRotOverride.cs',
    'TransformEulerZLocker': 'Official/ProfessionUI/TransformEulerZLocker.cs',
    'SkeletonRendererHighTexturePreview': 'Official/ProfessionUI/SkeletonRendererHighTexturePreview.cs',
    'Spine.Unity.SkeletonAnimation': 'Offline/ProfessionUI/ProfessionNativeSceneWeaponRenderer.cs',
}
HEADERS = ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
           'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Script', 'm_Name', 'm_EditorClassIdentifier')


def guid(path):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1].decode()


def stage(work, skins=None):
    selected = OfficialSource()
    cache = selected.prepared_path / 'native-conversion'
    inputs, library, pending, outputs, roots = {}, {}, [], [], []

    def receipt(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return json.loads(raw)

    def add(source, original_sha, path, file_id, priority=0, expected_sha=None, expected_meta=None):
        key = source['bundle'], str(source['path_id']), original_sha
        library.setdefault(key, []).append(dict(path=path, fileID=file_id, priority=priority,
            expected_sha256=expected_sha, expected_meta_sha256=expected_meta))

    primary = receipt('assets/reference/current-weapon-materials-source-manifest.json')
    for row in primary['outputs']:
        add(row['source'], row['object_sha256'], row['path'], 2100000,
            0 if '/Combat/WeaponTextures/' in row['path'] else 1, row['sha256'], row['meta_sha256'])
    for row in receipt('assets/reference/current-weapon-effect-materials-source-manifest.json')['outputs']:
        for source in row['sources']:
            add(source['source'], source['object_sha256'], row['path'], 2100000,
                expected_sha=row['sha256'], expected_meta=row['meta_sha256'])
    for row in receipt('assets/reference/current-weapon-meshes-source-manifest.json')['outputs']:
        for source in row['sources']:
            add(source['source'], source['object_sha256'], row['path'], 4300000,
                expected_sha=row['sha256'], expected_meta=row['meta_sha256'])
    sprites = receipt('assets/reference/current-weapon-sprites-source-manifest.json')
    for row in sprites['sprites']:
        add(row['source'], row['object_sha256'], row['path'], 21300000,
            expected_sha=row['sha256'], expected_meta=row['meta_sha256'])
    home = receipt('assets/reference/home-weapon-parts-source-manifest.json')
    assert home['manifest'] == selected.version
    for row in home['resources'].values():
        if row['type'] not in ('Material', 'Texture2D', 'Mesh', 'Sprite', 'Shader') or not row.get('output'):
            continue
        path = 'unity/Assets/Official/Home/WeaponParts/' + row['output']
        if path not in home['outputs']:
            continue
        file_id = dict(Material=2100000, Texture2D=2800000, Mesh=4300000, Sprite=21300000, Shader=4800000)[row['type']]
        add(row['source'], row['original_sha256'], path, file_id, 10, home['outputs'][path], home['outputs'][path + '.meta'])
    history = receipt('assets/reference/battle-animation/weapon-prefab-assets-source-manifest.json')
    expected = {r['path']: r['sha256'] for r in history['outputs']}
    with CurrentNativeApk(cache, selected.version) as apk:
        table = {r['path']: r for r in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))}
        existing = [r['id'] for r in history['originals'] if skins is None or r['id'] in skins]
        assert len(existing) == (390 if skins is None else len(skins))
        first = table[f'Assets/Prefabs/Appearance/PlayerPart/{existing[0]}/{existing[0]}_Integrated.prefab']
        recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=first['bundle'])
        recovery.apk.close()
        recovery.apk = apk
        recovery.objects = apk.objects(first['bundle'])
        inputs[recovery.proof['component_cache']['path']] = recovery.proof['component_cache']['sha256']
        script_pointers = {}
        for name, relative in SCRIPTS.items():
            path = SCRIPT_ROOT + relative
            script_pointers[name] = dict(fileID=11500000, guid=guid(path), type=3)
            inputs[path] = sha((ROOT / path).read_bytes())
            inputs[path + '.meta'] = sha((ROOT / (path + '.meta')).read_bytes())
        mesh_script = SCRIPT_ROOT + 'Offline/ProfessionUI/ProfessionNativeSceneMeshPart.cs'
        inputs[mesh_script] = sha((ROOT / mesh_script).read_bytes())
        inputs[mesh_script + '.meta'] = sha((ROOT / (mesh_script + '.meta')).read_bytes())
        bound = {}

        def external(obj, owner, field):
            source = apk.provenance(obj)
            key = source['bundle'], str(obj.path_id), sha(obj.get_raw_data())
            candidates = library.get(key, [])
            if not candidates:
                entry = dict(type=obj.type.name, source=source, object_sha256=key[2],
                    owner=identity(owner), field=field, name=getattr(obj.read(check_read=False), 'm_Name', ''))
                pending.append(entry)
                return dict(originalCAB=obj.assets_file.name, originalPathID=obj.path_id)
            entry = min(candidates, key=lambda r: (r['priority'], r['path']))
            path = entry['path']
            if path not in bound:
                raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
                assert sha(raw) == entry['expected_sha256'] and sha(meta) == entry['expected_meta_sha256'], path
                # Installed dependency receipts, not the exporter GUID token,
                # identify the native object and its local Unity asset.
                owner_receipt_hash = home['outputs'].get(path)
                if owner_receipt_hash is not None:
                    assert sha(raw) == owner_receipt_hash and sha(meta) == home['outputs'][path + '.meta'], path
                inputs[path] = sha(raw)
                inputs[path + '.meta'] = sha(meta)
                bound[path] = dict(fileID=entry['fileID'], guid=guid(path), type=2)
            return deepcopy(bound[path])

        for ordinal, skin in enumerate(existing, 1):
            relative = f'Prefabs/Appearance/PlayerPart/{skin}/{skin}_Integrated.prefab'
            route = table['Assets/' + relative]
            root = apk.asset(route['bundle'], route['path'])
            native_path = recovery.native / relative
            original_docs = documents(native_path.read_text(encoding='utf-8-sig'))
            root_id, = [i for i, d in original_docs.items() if d.get('GameObject', {}).get('m_Name') == root.read().m_Name]
            with redirect_stdout(io.StringIO()):
                recovery.recover(root.read().m_Name, work / 'prefab-recovered', bundle=route['bundle'],
                    native_relative=relative, source_root=root, native_root_id=root_id)
            _, _, panel, record = recovery.outputs[-1]
            mapping = panel['objectMap']
            source_nodes, source_objects = [], {}

            def collect(go, parent):
                value = go.read()
                go_fields = recovery.fields(go)
                node = dict(name=value.m_Name, parent=parent,
                    game_object=dict(fields=go_fields, source=apk.provenance(go), payload_sha256=sha(go.get_raw_data())), components=[])
                source_objects[identity(go)] = go
                children = []
                for pair in value.m_Component:
                    component = pair.component.deref()
                    source_objects[identity(component)] = component
                    kind = component.type.name
                    if kind == 'MonoBehaviour':
                        script = component.read(check_read=False).m_Script.read()
                        kind = '.'.join(filter(None, [script.m_Namespace, script.m_ClassName]))
                    fields = recovery.fields(component)
                    node['components'].append(dict(type=kind, fields=fields, runtime_fields=fields,
                        source=apk.provenance(component), payload_sha256=sha(component.get_raw_data())))
                    if component.type.name == 'Transform':
                        children = component.read().m_Children
                source_nodes.append(node)
                for child in children:
                    collect(child.read().m_GameObject.deref(), str(go.path_id))

            collect(root, None)
            omitted_player_defaults = {}

            def project(value, template, owner, field):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    target = PPtr(**value, assetsfile=owner.assets_file).deref()
                    key = identity(target)
                    if key in mapping:
                        return dict(fileID=mapping[key])
                    return external(target, owner, field)
                if isinstance(value, dict):
                    assert isinstance(template, dict), (skin, field, 'map layout')
                    result = deepcopy(template)
                    for key, child in value.items():
                        if key == 'm_Tag' and owner.type.name == 'GameObject':
                            assert child == 0 and result.get('m_TagString') == 'Untagged', (skin, field, 'non-default native tag')
                        elif key not in result and owner.type.name in ('MeshRenderer', 'ParticleSystemRenderer', 'SpriteRenderer') and key in (
                                'm_LightmapIndex', 'm_LightmapIndexDynamic', 'm_LightmapTilingOffset',
                                'm_LightmapTilingOffsetDynamic', 'm_EnlightenVertexStream'):
                            expected_default = (65535 if key in ('m_LightmapIndex', 'm_LightmapIndexDynamic') else
                                dict(m_FileID=0, m_PathID=0) if key == 'm_EnlightenVertexStream' else
                                dict(x=1.0, y=1.0, z=0.0, w=0.0))
                            assert child == expected_default, (skin, field, key, 'non-default player-only renderer binding')
                            omitted_player_defaults[key] = omitted_player_defaults.get(key, 0) + 1
                        elif key == 'm_DataSize' and isinstance(child, (bytes, bytearray)):
                            assert '_typelessdata' in result
                            result[key], result['_typelessdata'] = len(child), bytes(child).hex()
                        else:
                            assert key in result, (skin, field, key, 'field absent from native layout')
                            result[key] = project(child, result[key], owner, field + '/' + key)
                    return result
                if isinstance(value, (list, tuple)):
                    if isinstance(template, list):
                        assert len(value) == len(template), (skin, field, 'array layout')
                        return [project(v, t, owner, field + '/' + str(i)) for i, (v, t) in enumerate(zip(value, template))]
                    if not value and template in (None, ''):
                        return ''
                    if isinstance(template, str) and all(isinstance(v, int) and 0 <= v <= 255 for v in value):
                        return bytes(value).hex()
                    raise ValueError((skin, field, 'unsupported native array layout', type(template).__name__))
                if isinstance(value, (bytes, bytearray)):
                    return bytes(value).hex()
                return int(value) if isinstance(value, bool) else value

            docs = deepcopy(panel['documents'])
            skeleton_ids = []
            for key, local_id in mapping.items():
                obj = source_objects[key]
                kind = obj.type.name
                native = docs[local_id][kind]
                fields = recovery.fields(obj)
                if kind == 'MonoBehaviour':
                    script = obj.read(check_read=False).m_Script.read()
                    full_name = '.'.join(filter(None, [script.m_Namespace, script.m_ClassName]))
                    assert full_name in script_pointers, (skin, full_name)
                    if full_name == 'Spine.Unity.SkeletonAnimation':
                        native = {k: native[k] for k in HEADERS}
                        fields = {k: v for k, v in fields.items() if k in HEADERS}
                        skeleton_ids.append(local_id)
                    fields = {k: v for k, v in fields.items() if k != 'm_Script'}
                    native = project(fields, native, obj, kind)
                    native['m_Script'] = script_pointers[full_name]
                    native['m_EditorClassIdentifier'] = ''
                else:
                    native = project(fields, native, obj, kind)
                docs[local_id][kind] = native
            assert len(skeleton_ids) == 1
            new_id = 114999999999999999
            assert new_id not in docs
            owner_id = docs[skeleton_ids[0]]['MonoBehaviour']['m_GameObject']['fileID']
            docs[owner_id]['GameObject']['m_Component'].append(dict(component=dict(fileID=new_id)))
            docs[new_id] = dict(MonoBehaviour=dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
                m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=owner_id),
                m_Enabled=1, m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=guid(mesh_script), type=3),
                m_Name='', m_EditorClassIdentifier=''))
            class_ids = {mapping[k]: int(source_objects[k].type) for k in mapping}
            class_ids[new_id] = 114
            text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
            for local_id, document in docs.items():
                text += f'--- !u!{class_ids[local_id]} &{local_id}\n' + yaml.dump(document,
                    Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
            path = PREFIX + relative
            previous = (ROOT / path).read_bytes()
            assert sha(previous) == expected[path], path
            payload = text.encode()
            if b'\r\n' in previous:
                payload = payload.replace(b'\n', b'\r\n')
            target = work / 'prefab-staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(payload),
                meta_sha256=sha((ROOT / (path + '.meta')).read_bytes()), root_file_id=panel['root']))
            source_path = f'unity/Assets/Official/Combat/WeaponPrefabs/Sources/{skin}.json'
            previous_source = (ROOT / source_path).read_bytes()
            source_data = encode(dict(path=route['path'], guid=route['guid'], nodes=source_nodes))
            target = work / 'prefab-staged' / source_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source_data)
            outputs.append(dict(path=source_path, previous_sha256=sha(previous_source), sha256=sha(source_data),
                meta_sha256=sha((ROOT / (source_path + '.meta')).read_bytes())))
            roots.append(dict(skin=skin, source=apk.provenance(root), objects=len(mapping), recovery=record,
                required_nonpersistent_player_defaults=omitted_player_defaults))
            recovery.outputs.clear()
            recovery.proof['prefabs'].clear()
            if ordinal % 25 == 0 or ordinal == len(existing):
                print('Staged current weapon prefabs:', ordinal, '/', len(existing), 'pending dependencies:', len(pending), flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    proof = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in inputs.items()], outputs=outputs, roots=roots,
        pending_dependencies=pending, generator=dict(path='scripts/refresh_current_weapon_prefabs.py', sha256=sha(Path(__file__).read_bytes())),
        scope='Only the 390 existing integrated weapon prefabs and their source hierarchy records. Reuse existing native hierarchy recovery and current strict original component decoding. Rebuild persistent fields and pointers from current native objects; require explicit built-in defaults for nonpersistent player renderer bindings. Retain exporter-supplied editor/serialization layout. Resolve dependencies through hash-matched already installed current assets. Keep the existing independent renderer and mesh endpoint adapters; preserve complete SDK fields in source JSON. Pending references block installation.')
    (work / 'prefab-plan.json').write_bytes(encode(proof))
    print('Staged prefab files:', len(outputs), 'pending dependencies:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--skins', nargs='+')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    stage(work, set(args.skins) if args.skins else None)
