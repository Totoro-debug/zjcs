"""Refresh the existing profession weapon atlas and High loader, reusing installed assets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import zipfile

import yaml
from UnityPy.classes import PPtr

from bind_current_existing_font_copies import native_match, pointer as at
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from refresh_current_weapon_loader_assets import pointer
from replace_current_native_images import serialization_format

BASE = 'unity/Assets/Official/ProfessionUI/WeaponTextureLoader/'
ATLAS = BASE + 'primary-weapon-atlas.asset'
METADATA = BASE + 'primary-weapon-atlas-original.json'
LOADER = BASE + 'primary-weapon-texture-loader-high.asset'
HISTORY = 'assets/reference/profession-ui/weapon-texture-loader-source-manifest.json'
CURRENT = 'assets/reference/current-weapon-loader-assets-source-manifest.json'
HOME = 'assets/reference/home-weapon-parts-source-manifest.json'
RECEIPT = 'assets/reference/profession-ui/current-weapon-loaders-source-manifest.json'


def refresh(work, selection_work):
    assert work.parent == ROOT / 'output/validation' and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies = {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            owners[name] = json.loads(read(name))
        return owners[name]

    selection = json.loads((selection_work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    history, current, home = owner(HISTORY), owner(CURRENT), owner(HOME)
    assert current['manifest'] == home['manifest'] == source.version
    historical = list(records(history))
    for name in (ATLAS, METADATA, LOADER):
        raw, meta = read(name), read(name + '.meta')
        assert any(p == name and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            and version == history['manifest'] and (not expected_meta or expected_meta == sha(meta))
            for p, digest, version, _, expected_meta in historical), ('Historical installed output changed', name)
    # New Home materials already exist in the project but have no old-version
    # inventory row. Add their real current output proofs, never an input hash.
    for name, digest, version, location, meta in records(home):
        if name.endswith('.meta'):
            continue
        assert version == source.version
        covered.setdefault(name, []).append(dict(receipt=HOME, pointer=location,
            manifest=version, sha256=digest, meta_sha256=meta))
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
        assert not lookup.get(guid) or lookup[guid] == [name], (guid, name)
        lookup[guid] = [name]

    preferred = {}
    for kind, rows, file_id in [('Material', history['materials'], 2100000), ('Texture2D', history['textures'], 2800000)]:
        for row in rows:
            name = row['output']['path']
            preferred[(row['source']['bundle'], str(row['source']['path_id']), kind)] = pointer(name, file_id)
    fallback = {(r['source']['bundle'], str(r['source']['path_id']), r['type']): r
        for r in current['dependencies']}
    code = owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    payloads, native_sources, counts = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def resolve(value, parent, kind):
            native = PPtr(**value, assetsfile=parent.assets_file).deref()
            assert native.type.name == kind
            identity = apk.provenance(native)['bundle'], str(native.path_id), kind
            result = deepcopy(preferred.get(identity, fallback[identity]['pointer']))
            name, = lookup[result['guid']]
            if name in dependencies:
                assert dependencies[name]['object_sha256'] == sha(native.get_raw_data())
                return result
            raw, meta = read(name), read(name + '.meta')
            assert pointer(name, 2100000 if kind == 'Material' else 2800000) == result
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(result['fileID']).encode() + rb'\r?$', raw)
            selected = None
            for proof in covered.get(name, []):
                if proof['manifest'] != source.version or proof['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                    continue
                document = owner(proof['receipt'])
                assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in set(records(document))
                if proof.get('meta_sha256'):
                    assert sha(meta) == proof['meta_sha256']
                candidates = [at(document, proof['pointer'])]
                if proof['receipt'] == HOME:
                    candidates.extend(row for row in home['resources'].values()
                        if 'unity/Assets/Official/Home/WeaponParts/' + row.get('output', '') == name)
                if any(native_match(candidate, native, apk) for candidate in candidates):
                    selected = proof
                    break
            assert selected, ('No complete current output for the actual native dependency', name, identity)
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected,
                pointer=result, source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
            return result

        bundle = current['atlas']['source']['bundle']
        objects = {str(obj.path_id): obj for obj in apk.objects(bundle)}
        atlas = objects[str(current['atlas']['source']['path_id'])]
        loader = objects[str(current['loaders']['unity/Assets/Official/Combat/WeaponTextures/Bindings/texture-loader-high.asset']['source']['path_id'])]
        atlas_fields, loader_fields = schemas.read(atlas), schemas.read(loader)
        assert atlas.read(check_read=False).m_Script.read().m_ClassName == 'SpineAtlasAsset'
        assert loader.read(check_read=False).m_Script.read().m_ClassName == 'YooAssetTextureLoader'
        assert loader_fields['atlasAsset'] == dict(m_FileID=0, m_PathID=atlas.path_id)
        assert not loader_fields['skeletonDataAsset']['m_PathID']
        assert not atlas_fields['onDemandTextureLoader']['m_PathID']
        assert atlas_fields['textureLoadingMode'] == 0
        atlas_doc = next(iter(documents(read(ATLAS).decode('utf-8-sig')).values()))
        loader_doc = next(iter(documents(read(LOADER).decode('utf-8-sig')).values()))
        target_atlas, target_loader = atlas_doc['MonoBehaviour'], loader_doc['MonoBehaviour']
        counts['previous_materials'] = len(target_atlas['materials'])
        counts['previous_placeholders'] = len(target_loader['placeholderMap'])
        assert target_atlas['sourcePath'] == 'Assets/AppearanceAssets/Character/pWeapon/primaryWeapon_Atlas.asset'
        assert target_atlas['m_Name'] == atlas_fields['m_Name']
        target_atlas['materials'] = [resolve(p, atlas, 'Material') for p in atlas_fields['materials']]
        assert target_atlas['originalMetadata'] == dict(pointer(METADATA, 4900000), type=3)
        for key, value in loader_fields.items():
            if key in {'m_GameObject', 'm_Script'}:
                continue
            assert key in target_loader, key
            if key == 'atlasAsset':
                target_loader[key] = pointer(ATLAS, 11400000)
            elif key == 'skeletonDataAsset':
                target_loader[key] = dict(fileID=0)
            elif key == 'placeholderMap':
                target_loader[key] = [dict(deepcopy(row), placeholderTexture=resolve(row['placeholderTexture'], loader, 'Texture2D')) for row in value]
            else:
                target_loader[key] = deepcopy(value)
        assert len(target_atlas['materials']) == len(target_loader['placeholderMap'])
        # The native material and loader must keep the same local placeholder
        # instance; swapping to an equivalent private texture breaks loading.
        for material, row in zip(target_atlas['materials'], target_loader['placeholderMap']):
            name, = lookup[material['guid']]
            data = next(iter(documents(read(name).decode('utf-8-sig')).values()))['Material']
            tex_envs = data['m_SavedProperties']['m_TexEnvs']
            main = tex_envs['_MainTex']['m_Texture'] if isinstance(tex_envs, dict) else next(
                entry['_MainTex']['m_Texture'] for entry in tex_envs if '_MainTex' in entry)
            assert main == row['placeholderTexture'], (name, main, row['placeholderTexture'])
        counts.update(materials=len(target_atlas['materials']), placeholders=len(target_loader['placeholderMap']))
        for name, document in [(ATLAS, atlas_doc), (LOADER, loader_doc)]:
            payloads[name] = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                yaml.dump(document, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
        payloads[METADATA] = (json.dumps(atlas_fields, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
        for name, obj in [(ATLAS, atlas), (METADATA, atlas), (LOADER, loader)]:
            native_sources[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
    outputs = []
    snapshot = work / 'profession-weapon-loaders-installed-preimage.zip'
    assert not snapshot.exists()
    with zipfile.ZipFile(snapshot, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in payloads.items():
            previous, meta = read(name), read(name + '.meta')
            if name.endswith('.asset'):
                assert serialization_format(previous) == serialization_format(raw), ('Changed format', name)
            else:
                assert set(json.loads(previous)) == set(json.loads(raw)), ('Metadata layout changed', name)
            if b'\r\n' in previous:
                raw = raw.replace(b'\n', b'\r\n')
            staged = work / 'profession-weapon-loaders-staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(raw)
            outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(previous), meta_sha256=sha(meta), **native_sources[name]))
            archive.writestr(name, previous)
            archive.writestr(name + '.meta', meta)
    with zipfile.ZipFile(snapshot) as archive:
        assert archive.testzip() is None
        for row in outputs:
            assert sha(archive.read(row['path'])) == row['previous_sha256']
            assert sha(archive.read(row['path'] + '.meta')) == row['meta_sha256']
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during staging', name)
    for row in outputs:
        (ROOT / row['path']).write_bytes((work / 'profession-weapon-loaders-staged' / row['path']).read_bytes())
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), counts=counts, format_changed=False,
        operation='Update the existing profession atlas, its complete original metadata and High texture loader from strict current native fields. Keep original GUIDs, script carriers and existing private material/placeholder references. Additional current mappings reuse already installed current assets. Preserve native ordering and actual material-to-placeholder identity. No high texture expansion, new conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated existing profession weapon atlas and High loader:', counts, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection-work', required=True, type=Path)
    args = parser.parse_args()
    refresh(args.work.resolve(), args.selection_work.resolve())
