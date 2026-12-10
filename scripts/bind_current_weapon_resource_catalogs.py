"""Bind retained weapon resource directories, including their dynamic texture paths."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes import PPtr
from bind_current_existing_font_copies import native_match, pointer as at
from bind_current_pointer_adapter_catalogs import SYSTEM_FIELDS
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/current-weapon-resource-catalogs-source-manifest.json'
CONFIG = 'unity/Assets/Official/ProfessionUI/WeaponTextureLoader/appearance-asset-manager-config.asset'
CATALOGS = (
    'unity/Assets/Game/Resources/ProfessionUI/weapon-texture-resources.asset',
    'unity/Assets/Official/Combat/WeaponTextures/Resources/Combat/Weapons/texture-resources.asset',
    'unity/Assets/Official/Combat/WeaponLowTextures/Resources/Combat/Weapons/full-texture-resources.asset',
)


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, outputs, configurations = {}, {}, {}, [], {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in inputs or inputs[name] == sha(raw), ('Input changed', name)
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            document = json.loads(read(name))
            owners[name] = document, set(records(document))
        return owners[name]

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    remaining = {r['path']: r for r in selection['remaining']}
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    resource_paths = {}
    for name in covered:
        if '/Resources/' in name:
            address = name.split('/Resources/', 1)[1].rsplit('.', 1)[0]
            resource_paths.setdefault(address, []).append(name)

    def installed(name):
        raw, meta = read(name), read(name + '.meta')
        history = remaining[name]['historical']
        assert any(row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))} for row in history)
        for row in history:
            _, rows = owner(row['receipt'])
            assert (name, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in rows
        return dict(path=name, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta), historical=history)

    def body(name):
        docs = documents(read(name).decode('utf-8-sig').replace('\r\n', '\n'))
        assert list(docs) == [11400000]
        return docs[11400000]['MonoBehaviour']

    def dependency(ref, native=None):
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
        name, = lookup[ref['guid']]
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        proof = None
        for row in covered.get(name, []):
            if row['manifest'] != source.version or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            document, rows = owner(row['receipt'])
            assert (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in rows
            if row.get('meta_sha256'):
                assert sha(meta) == row['meta_sha256']
            candidates = [at(document, row['pointer'])]
            candidates.extend(r for r in document.get('sources', []) if isinstance(r, dict) and r.get('path') == name)
            if row['receipt'] == 'assets/reference/current-weapon-loader-assets-source-manifest.json':
                if name in document['loaders']:
                    candidates.append(document['loaders'][name])
                elif name == 'unity/Assets/Official/Combat/WeaponTextures/Bindings/atlas.asset':
                    candidates.append(document['atlas'])
            if native is None or any(native_match(candidate, native, apk) for candidate in candidates):
                proof = row
                break
        assert proof, ('No complete current output for the actual native resource', name, native.path_id if native else None)
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        else:
            assert name.endswith('.shader') and ref['fileID'] == 4800000
        row = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), pointer=ref, proof=proof)
        if native:
            row.update(source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
        dependencies[name] = row
        return name

    code, _ = owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    manifest = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    routes = {row['path']: row for row in manifest}
    by_guid = {row['guid']: row for row in manifest if row['guid']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        config_path = 'Assets/ScriptableConfig/Modules/Appearance/AppearanceAssetManagerConfig.asset'
        config_native = apk.asset(routes[config_path]['bundle'], config_path)
        config_fields = schemas.read(config_native)
        assert set(config_fields) == {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'UIDyeShader', 'DefaultSkeletonMaterial'}
        assert config_native.read(check_read=False).m_Script.read().m_ClassName == 'AppearanceAssetManagerConfig'

        def config(name):
            if name in configurations:
                return
            fields = body(name)
            assert set(fields) - SYSTEM_FIELDS == {'UIDyeShader', 'DefaultSkeletonMaterial'}
            assert fields['m_Name'] == config_fields['m_Name'] and fields['m_Enabled'] == config_fields['m_Enabled']
            script, = lookup[fields['m_Script']['guid']]
            assert script == 'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceAssetManagerConfig.cs'
            read(script)
            read(script + '.meta')
            bindings = {}
            for key in ('UIDyeShader', 'DefaultSkeletonMaterial'):
                native = PPtr(**config_fields[key], assetsfile=config_native.assets_file).deref()
                bindings[key] = dependency(fields[key], native)
            configurations[name] = dict(source=apk.provenance(config_native), object_sha256=sha(config_native.get_raw_data()), bindings=bindings)

        config(CONFIG)
        output = installed(CONFIG)
        output.update(configurations[CONFIG])
        outputs.append(output)
        for name in CATALOGS:
            fields, output = body(name), installed(name)
            assert set(fields) - SYSTEM_FIELDS in ({'loaderPath', 'loaderGuid', 'loader', 'atlas', 'managerConfig', 'textures'},
                {'loaderPath', 'loaderGuid', 'loader', 'atlas', 'managerConfig', 'textures', 'additionalLoaders'})
            location = routes[fields['loaderPath']]
            assert fields['loaderGuid'] == location['guid']
            loader = apk.asset(location['bundle'], location['path'])
            loader_fields = schemas.read(loader)
            dependency(fields['loader'], loader)
            atlas = PPtr(**loader_fields['atlasAsset'], assetsfile=loader.assets_file).deref()
            dependency(fields['atlas'], atlas)
            manager_name, = lookup[fields['managerConfig']['guid']]
            config(manager_name)
            if manager_name != CONFIG:
                dependency(fields['managerConfig'])
            loaders = [loader_fields]
            for row in fields.get('additionalLoaders', []):
                assert set(row) == {'Path', 'Guid', 'Loader'}
                location = routes[row['Path']]
                assert row['Guid'] == location['guid']
                additional = apk.asset(location['bundle'], location['path'])
                dependency(row['Loader'], additional)
                loaders.append(schemas.read(additional))
            target_guids = {entry[key]['AssetReference']['mAssetGuid'] for data in loaders for entry in data['placeholderMap']
                for key in ('targetTextureReference', 'dyeTextureReference')} - {''}
            bound_guids, textures = set(), []
            for row in fields['textures']:
                assert set(row) in ({'Guid', 'Texture'}, {'Guid', 'Resource'})
                assert row['Guid'] not in bound_guids and row['Guid'] in target_guids
                bound_guids.add(row['Guid'])
                location = by_guid[row['Guid']]
                native = apk.asset(location['bundle'], location['path'])
                assert native.type.name == 'Texture2D'
                if 'Texture' in row:
                    texture_path = dependency(row['Texture'], native)
                else:
                    texture_path, = resource_paths[row['Resource']]
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(texture_path + '.meta'))[1].decode()
                    dependency(dict(fileID=2800000, guid=guid, type=2), native)
                textures.append(dict(guid=row['Guid'], address=location['path'], path=texture_path,
                    resource=row.get('Resource'), source=apk.provenance(native), object_sha256=sha(native.get_raw_data())))
            output.update(loader_path=fields['loaderPath'], loader_guid=fields['loaderGuid'], textures=textures,
                retained_unbound_guids=sorted(target_guids - bound_guids))
            outputs.append(output)
            print('Bound existing weapon resource directory:', name, len(textures), flush=True)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), configurations=configurations, format_changed=False,
        operation='Bind the existing profession appearance-manager config and three High/Low weapon resource directories. Compare strict current manager fields, actual shader/material references, native loader/atlas identities, official loader/texture GUIDs and all installed texture references or dynamic Resources paths with complete current output proofs. Preserve directory contents, order, GUIDs, loading scope and unbound target GUIDs. No new textures, conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current weapon resource catalogs and manager configuration:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
