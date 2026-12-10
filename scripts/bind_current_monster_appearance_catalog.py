"""Bind existing monster appearance selections to current prefab components and resources."""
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

HISTORY = 'assets/reference/battle-animation/native-monster-appearance-source-manifest.json'
CATALOG = 'unity/Assets/Official/Combat/NativeMonsterAppearance/Resources/Combat/NativeMonsterAppearance/catalog.asset'
RECEIPT = 'assets/reference/battle-animation/current-monster-appearance-catalog-source-manifest.json'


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
    assert script == 'unity/Assets/Game/Runtime/Offline/ProfessionUI/BattleNativeMonsterAppearanceCatalog.cs'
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
            appearance_id = previous['material_property']['mAppearanceRendererLite']['m_PathID']
            source_row, = [r for k, r in original['sources'].items() if k.endswith(':' + str(appearance_id))]
            objects = apk.objects(source_row['source']['bundle'])
            appearance_obj, = [o for o in objects if o.path_id == appearance_id]
            property_obj, = [o for o in objects if o.type.name == 'MonoBehaviour' and
                o.read(check_read=False).m_Script.read().m_ClassName == 'MeshMaterialProperty']
            appearance, prop = schemas.read(appearance_obj), schemas.read(property_obj)
            same_native_fields(appearance, previous['appearance'])
            same_native_fields(previous['appearance'], appearance)
            same_native_fields(prop, previous['material_property'])
            same_native_fields(previous['material_property'], prop)
            record(appearance_obj)
            record(property_obj)
            assert deref(prop['mAppearanceRendererLite'], property_obj).path_id == appearance_obj.path_id
            assert not prop['mAppearanceRenderer']['m_PathID']
            renderer_path = path(appearance_obj.read(check_read=False).m_GameObject.deref())
            property_path = path(property_obj.read(check_read=False).m_GameObject.deref())
            assert property_path == str(local['EntityId'])
            assert renderer_path == property_path + '/' + local['RendererPath']
            assert local['MaterialPropertyPath'] == ''
            assert local['AppearanceEnabled'] == appearance['m_Enabled']
            assert local['MaterialPropertyEnabled'] == prop['m_Enabled']
            mesh = deref(prop['MeshRenderer'], property_obj)
            assert bool(mesh) == bool(local['MaterialPropertyHasMeshRenderer'])
            assert local.get('LevelOfResolution', 1) == appearance['LevelOfResolution']
            renderer = deref(appearance['SkeletonRenderer'], appearance_obj)
            renderer_fields = schemas.read(renderer)
            data_obj = deref(renderer_fields['skeletonDataAsset'], renderer)
            assert data_obj.peek_name() == local['SkeletonName'] + '_SkeletonData'
            data = schemas.read(data_obj)
            atlas = deref(data['atlasAssets'][0], data_obj)
            atlas_fields = schemas.read(atlas)
            same_native_fields(atlas_fields, previous['atlas'])
            material_objects = [deref(value, atlas) for value in atlas_fields['materials']]
            if appearance['LevelOfResolution'] == 0:
                assert local['Textures'] == dict(fileID=0) and local['EntityId'] == 3803
                copies = [deref(value, appearance_obj) for value in appearance['RenderExistingMeshes']]
                copy_fields = [schemas.read(obj) for obj in copies]
                same_native_fields(copy_fields, previous['mesh_copies'])
                assert [path(obj.read(check_read=False).m_GameObject.deref()).split('/', 1)[1] for obj in copies] == local['RenderExistingMeshPaths']
                for obj, fields in zip(copies, copy_fields):
                    assert deref(fields['ReferenceRenderer'], obj).path_id == mesh.path_id
                    for pair in fields['ReplacementMaterialDict']['mSerializeBuffer']:
                        material_objects.extend(deref(pair[key], obj) for key in ('Key', 'Value'))
            else:
                assert appearance['LevelOfResolution'] == 1 and not appearance['RenderExistingMeshes']
                texture_path = dependency(local['Textures'])
                textures = body(texture_path)
                loader_path = configured_paths[local['SkeletonName']] + '/' + local['SkeletonName'] + '_TextureLoader_Low.asset'
                assert textures['loaderPath'] == loader_path
                loader = apk.asset(routes[loader_path]['bundle'], loader_path)
                record(loader)
                loader_fields = schemas.read(loader)
                same_native_fields(loader_fields, previous['loader'])
                assert deref(loader_fields['atlasAsset'], loader).path_id == atlas.path_id
                dependency(textures['loader'])
                dependency(textures['atlas'])
                dependency(textures['managerConfig'])
            actual_materials = {record(obj): obj for obj in material_objects}
            assert set(actual_materials) == {r['source_key'] for r in previous['materials']}
            assert len(local['Materials']) == len(previous['materials'])
            for material, old in zip(local['Materials'], previous['materials']):
                dependency(material, actual_materials[old['source_key']])
            bindings.append(dict(entity_id=local['EntityId'], renderer_path=renderer_path, property_path=property_path,
                appearance=appearance, material_property=prop, skeleton=record(data_obj), atlas=record(atlas)))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, dependencies=list(dependencies.values()),
        native_sources=native_sources, outputs=[dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta), bindings=bindings)],
        format_changed=False,
        operation='Bind only the existing monster appearance directory. Compare complete strict current AppearanceRendererLite/MeshMaterialProperty fields and actual hierarchy paths, enabled states, skeleton/atlas references and current loader configuration for each retained entity. Check direct mesh copies and their replacement materials separately. Require complete current proofs for all retained texture catalogs, loaders, atlases, manager config and materials, matching actual native material identities. Preserve the existing data, resource identifiers, ordering and Low-resolution default; no additional monsters, conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound complete current monster appearance selections:', len(bindings), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
