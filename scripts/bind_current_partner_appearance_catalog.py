"""Bind existing partner appearance selections to current prefab components and resources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes import PPtr
from bind_current_existing_font_copies import native_match, pointer as at
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_weapon_meshes import same_native_fields

HISTORY = 'assets/reference/battle-animation/native-partner-appearance-source-manifest.json'
CATALOG = 'unity/Assets/Official/Combat/NativePartnerAppearance/Resources/Combat/NativePartnerAppearance/catalog.asset'
RECEIPT = 'assets/reference/battle-animation/current-partner-appearance-catalog-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, native_sources, bindings = {}, {}, {}, {}, []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in inputs or inputs[name] == sha(raw)
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            value = json.loads(read(name))
            owners[name] = value, set(records(value))
        return owners[name]

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    extra = 'assets/reference/current-weapon-resource-catalogs-source-manifest.json'
    extra_document, extra_records = owner(extra)
    assert extra_document['manifest'] == source.version
    for name, digest, version, location, meta in extra_records:
        if version == source.version:
            covered.setdefault(name, []).append(dict(receipt=extra, pointer=location, manifest=version, sha256=digest, meta_sha256=meta))
    history, historical_records = owner(HISTORY)
    original = history['source_extraction']
    raw, meta = read(CATALOG), read(CATALOG + '.meta')
    assert history['manifest'] == '884_156692'
    assert any(p == CATALOG and v == history['manifest'] and h in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        for p, h, v, _, _ in historical_records)

    def body(name):
        docs = documents(read(name).decode('utf-8-sig').replace('\r\n', '\n'))
        assert list(docs) == [11400000]
        return docs[11400000]['MonoBehaviour']

    catalog = body(CATALOG)
    script, = lookup[catalog['m_Script']['guid']]
    assert script == 'unity/Assets/Game/Runtime/Offline/ProfessionUI/PartnerNativeBattleAppearanceCatalog.cs'
    read(script)
    read(script + '.meta')
    same_native_fields(catalog['bindings'], [m['binding'] for m in original['models']])
    code, _ = owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    routes = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage'))}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            native_sources[key] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=obj.type.name)
            return key

        def deref(value, parent):
            if not value['m_PathID']:
                return None
            obj = PPtr(**value, assetsfile=parent.assets_file).deref()
            record(obj)
            return obj

        def path(go):
            record(go)
            value = go.read()
            transform, = [part.component.deref() for part in value.m_Component if part.component.deref().type.name == 'Transform']
            record(transform)
            transform_fields = transform.read()
            return (path(transform_fields.m_Father.read().m_GameObject.deref()) + '/' if transform_fields.m_Father.path_id else '') + value.m_Name

        def dependency(ref, native=None):
            name, = lookup[ref['guid']]
            payload, metadata = read(name), read(name + '.meta')
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', payload)
            selected = None
            for proof in covered.get(name, []):
                if proof['manifest'] != source.version or proof['sha256'] not in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                    continue
                document, rows = owner(proof['receipt'])
                assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in rows
                if proof.get('meta_sha256'):
                    assert sha(metadata) == proof['meta_sha256']
                values = [at(document, proof['pointer'])]
                values.extend(r for r in document.get('sources', []) if isinstance(r, dict) and r.get('path') == name)
                if native is None or any(native_match(value, native, apk) for value in values):
                    selected = proof
                    break
            assert selected, ('No complete current bound resource', name)
            dependencies[name] = dict(path=name, sha256=sha(payload), meta_sha256=sha(metadata), proof=selected)
            if native:
                dependencies[name].update(source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
            return name

        config_path = 'Assets/ScriptableConfig/Modules/Appearance/AppearanceConfig.asset'
        config_obj = apk.asset(routes[config_path]['bundle'], config_path)
        record(config_obj)
        config_fields = schemas.read(config_obj)
        configured_paths = {r['SkeletonName']: r['Path'] for r in config_fields['mAppearanceSkeletonPaths']}
        for local, previous in zip(catalog['bindings'], original['models']):
            assert local['NpcId'] == previous['npcId'] and local['EntityId'] == previous['entityId']
            bundle = 'defaultpackage_assets_prefabs_ecentity_fight_fightnpc_' + str(local['EntityId']) + '.bundle'
            components = {}
            for obj in apk.objects(bundle):
                if obj.type.name == 'MonoBehaviour':
                    components.setdefault(obj.read(check_read=False).m_Script.read().m_ClassName, []).append(obj)
            property_obj, = components['MeshMaterialProperty']
            prop = schemas.read(property_obj)
            same_native_fields(prop, previous['property'])
            same_native_fields(previous['property'], prop)
            record(property_obj)
            assert not prop['MeshRenderer']['m_PathID'] and not prop['mAppearanceRenderer']['m_PathID']
            property_path = path(property_obj.read(check_read=False).m_GameObject.deref())
            assert property_path == str(local['EntityId']) and local['PropertyPath'] == ''
            assert local['PropertyEnabled'] == bool(prop['m_Enabled'])
            target = deref(prop['mAppearanceRendererLite'], property_obj)
            target_path = path(target.read(check_read=False).m_GameObject.deref()).split('/', 1)[1]
            assert target_path == local['AppearanceTargetPath']
            assert len(local['Renderers']) == len(previous['parts']) == len(components['AppearanceRendererLite'])
            parts = []
            for renderer_local, old in zip(local['Renderers'], previous['parts']):
                appearance_obj, = [obj for obj in components['AppearanceRendererLite']
                    if schemas.read(obj)['m_GameObject'] == old['appearance']['m_GameObject']]
                appearance = schemas.read(appearance_obj)
                same_native_fields(appearance, old['appearance'])
                same_native_fields(old['appearance'], appearance)
                record(appearance_obj)
                assert appearance['LevelOfResolution'] == renderer_local['LevelOfResolution'] == 1
                assert not appearance['RenderExistingMeshes']
                assert renderer_local['Enabled'] == bool(appearance['m_Enabled'])
                renderer_path = path(appearance_obj.read(check_read=False).m_GameObject.deref())
                assert renderer_path == str(local['EntityId']) + '/' + renderer_local['Path']
                renderer = deref(appearance['SkeletonRenderer'], appearance_obj)
                renderer_fields = schemas.read(renderer)
                data_obj = deref(renderer_fields['skeletonDataAsset'], renderer)
                assert data_obj.peek_name() == renderer_local['SkeletonDataName']
                skeleton_name = data_obj.peek_name().removesuffix('_SkeletonData')
                data = schemas.read(data_obj)
                assert len(data['atlasAssets']) == 1
                atlas = deref(data['atlasAssets'][0], data_obj)
                atlas_fields = schemas.read(atlas)
                same_native_fields(atlas_fields, old['atlas'])
                texture_path = dependency(renderer_local['Textures'])
                textures = body(texture_path)
                loader_path = configured_paths[skeleton_name] + '/' + skeleton_name + '_TextureLoader_Low.asset'
                assert textures['loaderPath'] == loader_path
                loader = apk.asset(routes[loader_path]['bundle'], loader_path)
                record(loader)
                loader_fields = schemas.read(loader)
                same_native_fields(loader_fields, old['loader'])
                assert deref(loader_fields['atlasAsset'], loader).path_id == atlas.path_id
                dependency(textures['loader'])
                dependency(textures['atlas'])
                dependency(textures['managerConfig'])
                assert len(renderer_local['Materials']) == len(atlas_fields['materials']) == len(old['materials'])
                for material, native_pointer, original_material in zip(renderer_local['Materials'], atlas_fields['materials'], old['materials']):
                    material_obj = deref(native_pointer, atlas)
                    assert record(material_obj) == original_material['source_key']
                    dependency(material, material_obj)
                parts.append(dict(path=renderer_path, appearance=appearance, skeleton=record(data_obj), atlas=record(atlas)))
            bindings.append(dict(historical_adapter_npc_id=local['NpcId'], entity_id=local['EntityId'],
                property_path=property_path, appearance_target_path=target_path, material_property=prop, parts=parts))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, dependencies=list(dependencies.values()),
        native_sources=native_sources, outputs=[dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta), bindings=bindings)],
        format_changed=False,
        operation='Bind only the existing partner appearance directory. Preserve historical adapter NPC/entity IDs and resolve the actual current entity prefabs. Compare complete strict current material-property and appearance-renderer fields, root and part paths, enabled states, selected target, skeleton/atlas references and official loader configuration. Require complete current output proofs for retained texture catalogs, loaders, atlases, manager config and actual native materials. Preserve every existing renderer part, directory bytes, order, GUID and Low-resolution selection; no additional partners, conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound complete current partner appearance selections:', len(bindings), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
