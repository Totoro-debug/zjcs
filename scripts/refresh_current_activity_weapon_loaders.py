"""Refresh only the installed 884 Activity/Rank primary weapon atlas and loader copies."""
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
from refresh_current_profession_weapon_loaders import ATLAS, METADATA, LOADER, RECEIPT as PROFESSION
from replace_current_native_images import serialization_format

RECEIPT = 'assets/reference/daily-challenges/current-weapon-loaders-source-manifest.json'


def mapping_key(row):
    return tuple(row[key]['AssetReference']['mAssetGuid'] for key in ('targetTextureReference', 'dyeTextureReference'))


def refresh(work, selection_work):
    assert work.parent == ROOT / 'output/validation' and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies = {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in inputs or inputs[name] == sha(raw), ('Changed during staging', name)
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            document = json.loads(read(name))
            owners[name] = document, set(records(document))
        return owners[name]

    selection = json.loads((selection_work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    baseline, baseline_records = owner(PROFESSION)
    assert baseline['manifest'] == source.version and baseline['apk_sha256'] == source.apk_sha256
    for name, digest, version, location, meta in baseline_records:
        if name.endswith('.meta'):
            continue
        assert version == source.version
        covered.setdefault(name, []).append(dict(receipt=PROFESSION, pointer=location,
            manifest=version, sha256=digest, meta_sha256=meta))
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
        assert not lookup.get(guid) or lookup[guid] == [name]
        lookup[guid] = [name]
    for row in baseline['outputs']:
        assert sha(read(row['path'])) == row['sha256']
        assert sha(read(row['path'] + '.meta')) == row['meta_sha256']
    baseline_atlas = documents(read(ATLAS).decode('utf-8-sig'))[11400000]['MonoBehaviour']
    baseline_loader = documents(read(LOADER).decode('utf-8-sig'))[11400000]['MonoBehaviour']
    original = json.loads(read(METADATA))
    code, _ = owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    payloads, outputs, counts = {}, [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        sources = {row['path']: row for row in baseline['outputs']}
        native_objects = {str(obj.path_id): obj for obj in apk.objects(sources[ATLAS]['source']['bundle'])}
        native_atlas = native_objects[str(sources[ATLAS]['source']['path_id'])]
        native_loader = native_objects[str(sources[LOADER]['source']['path_id'])]
        atlas_fields, loader_fields = schemas.read(native_atlas), schemas.read(native_loader)
        assert atlas_fields == original
        assert loader_fields['atlasAsset'] == dict(m_FileID=0, m_PathID=native_atlas.path_id)
        for name, native in [(ATLAS, native_atlas), (LOADER, native_loader)]:
            assert sha(native.get_raw_data()) == sources[name]['object_sha256']
        assert len(atlas_fields['materials']) == len(loader_fields['placeholderMap']) == len(baseline_atlas['materials']) == len(baseline_loader['placeholderMap'])

        def dependency(local, value, parent, kind):
            native = PPtr(**value, assetsfile=parent.assets_file).deref()
            assert native.type.name == kind
            name, = lookup[local['guid']]
            if name in dependencies:
                assert dependencies[name]['object_sha256'] == sha(native.get_raw_data())
                return
            raw, meta = read(name), read(name + '.meta')
            assert local == pointer(name, 2100000 if kind == 'Material' else 2800000)
            selected = None
            for proof in covered.get(name, []):
                if proof['manifest'] != source.version or proof['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                    continue
                document, rows = owner(proof['receipt'])
                assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in rows
                if proof.get('meta_sha256'):
                    assert sha(meta) == proof['meta_sha256']
                candidates = [at(document, proof['pointer'])]
                candidates.extend(row for row in document.get('sources', []) if isinstance(row, dict) and row.get('path') == name)
                if any(native_match(candidate, native, apk) for candidate in candidates):
                    selected = proof
                    break
            assert selected, ('No complete current dependency proof', name, apk.provenance(native))
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), pointer=local, proof=selected,
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))

        for group, history_name in [('Activity', 'activity-page-native-source-manifest.json'), ('Rank', 'activity-rank-native-source-manifest.json')]:
            history_path = 'assets/reference/daily-challenges/' + history_name
            history, historical_records = owner(history_path)
            assert history['manifest'] == '884_156692'
            root = 'unity/Assets/Official/DailyChallenges/UI/' + group + '/'
            loader_path = root + 'AppearanceAssets/Character/pWeapon/primaryWeapon_TextureLoader_High.asset'
            loader_doc = documents(read(loader_path).decode('utf-8-sig'))
            local_loader = loader_doc[11400000]['MonoBehaviour']
            atlas_path, = lookup[local_loader['atlasAsset']['guid']]
            assert atlas_path.startswith(root + 'ActorData/')
            atlas_doc = documents(read(atlas_path).decode('utf-8-sig'))
            local_atlas = atlas_doc[11400000]['MonoBehaviour']
            assert local_atlas['sourcePath'] == baseline_atlas['sourcePath'].removeprefix('Assets/')
            assert local_atlas['originalMetadata'] == dict(fileID=0)
            # sourceGuid here is the historical local extraction alias, used by
            # the activity binder; it is not the official manifest GUID.
            assert len(local_atlas['materials']) == len(local_loader['placeholderMap'])
            previous = {mapping_key(row): (material, row) for material, row in zip(local_atlas['materials'], local_loader['placeholderMap'])}
            assert len(previous) == len(local_loader['placeholderMap'])
            counts[group] = dict(previous=len(previous), current=len(loader_fields['placeholderMap']))
            materials, mappings, seen = [], [], set()
            for index, current_mapping in enumerate(loader_fields['placeholderMap']):
                key = mapping_key(current_mapping)
                assert key not in seen
                seen.add(key)
                material, row = previous.get(key, (baseline_atlas['materials'][index], baseline_loader['placeholderMap'][index]))
                material, placeholder = deepcopy(material), deepcopy(row['placeholderTexture'])
                dependency(material, atlas_fields['materials'][index], native_atlas, 'Material')
                dependency(placeholder, current_mapping['placeholderTexture'], native_loader, 'Texture2D')
                material_path, = lookup[material['guid']]
                material_fields = documents(read(material_path).decode('utf-8-sig'))[2100000]['Material']
                envs = material_fields['m_SavedProperties']['m_TexEnvs']
                main = envs['_MainTex']['m_Texture'] if isinstance(envs, dict) else next(v['_MainTex']['m_Texture'] for v in envs if '_MainTex' in v)
                assert main == placeholder, ('Material and loader have different placeholder instances', material_path)
                materials.append(material)
                mappings.append(dict(deepcopy(current_mapping), placeholderTexture=placeholder))
            assert previous.keys() <= seen, ('Old installed mapping removed; review separately', group)
            local_atlas['materials'] = materials
            for key, value in loader_fields.items():
                if key in {'m_GameObject', 'm_Script', 'atlasAsset'}:
                    continue
                assert key in local_loader
                local_loader[key] = mappings if key == 'placeholderMap' else dict(fileID=0) if key == 'skeletonDataAsset' else deepcopy(value)
            for name, document, native in [(atlas_path, atlas_doc, native_atlas), (loader_path, loader_doc, native_loader)]:
                raw, meta = read(name), read(name + '.meta')
                assert any(p == name and version == '884_156692' and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                    for p, digest, version, _, _ in historical_records)
                updated = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                    yaml.dump(document[11400000], Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                assert serialization_format(raw) == serialization_format(updated), ('Changed format', name)
                if b'\r\n' in raw:
                    updated = updated.replace(b'\n', b'\r\n')
                payloads[name] = updated
                outputs.append(dict(path=name, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta),
                    source=apk.provenance(native), object_sha256=sha(native.get_raw_data()), historical_receipt=history_path))
    snapshot = work / 'activity-weapon-loaders-installed-preimage.zip'
    assert not snapshot.exists()
    with zipfile.ZipFile(snapshot, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in payloads:
            archive.writestr(name, read(name))
            archive.writestr(name + '.meta', read(name + '.meta'))
    with zipfile.ZipFile(snapshot) as archive:
        assert archive.testzip() is None
        for row in outputs:
            assert sha(archive.read(row['path'])) == row['previous_sha256']
            assert sha(archive.read(row['path'] + '.meta')) == row['meta_sha256']
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during staging', name)
    for name, updated in payloads.items():
        (ROOT / name).write_bytes(updated)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), counts=counts, format_changed=False,
        operation='Refresh existing 884 Activity and Rank primary weapon atlas and High loader copies from strict current fields. Match retained mappings by native target/dye GUID pair and verify every local material/placeholder against its actual current native object and complete installed output proof. Preserve extraction aliases, null metadata, script carriers, GUIDs and existing private material/placeholder instances. Additional current mappings reuse existing current assets; no new high payloads, conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated Activity/Rank weapon atlas and loader copies:', counts, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work.resolve(), args.selection_work.resolve())
