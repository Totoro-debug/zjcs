"""Refresh only installed detail skeleton/atlas bindings from current native objects."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes import PPtr

from bind_current_monster_skeleton_packets import unpack
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-detail-wrappers-source-manifest.json'
BASE = 'unity/Assets/Official/Partners/'
PACKETS = BASE + 'UI/DetailActors/ActorData/'
PROOFS = ('skeleton', 'additional-skeleton', 'split-skeleton', 'updated', 'selected', 'format-changes')


class RequiredDependency(Exception):
    pass


def refresh(work, *, selection=None, dependency_receipt=None, destination=RECEIPT, loader_paths=None):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert (ROOT / destination).resolve().is_relative_to((ROOT / 'assets/reference').resolve())
    assert not (ROOT / destination).exists()
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources, pending, payloads = {}, [], {}, [], {}

    def read(path):
        assert path == Path(__file__).relative_to(ROOT).as_posix() or path not in dirty, ('Concurrent detail binding edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    selected = set(json.loads(read(selection))) if selection else (set() if loader_paths else None)
    packet_proofs = {}
    for name in PROOFS:
        suffix = name + '-packets' if name != 'format-changes' else name
        path = 'assets/reference/current-partner-detail-' + suffix + '-source-manifest.json'
        proof = json.loads(read(path))
        assert proof['manifest'] == current_version()
        for row in proof['outputs']:
            candidate = ROOT / row['path']
            if candidate.is_file() and sha(candidate.read_bytes()) == row['sha256']:
                packet_proofs.setdefault(row['path'], []).append(dict(receipt=path, sha256=row['sha256']))
    guid_index = {}
    for meta in (ROOT / BASE).rglob('*.meta'):
        if not meta.with_suffix('').is_file():
            continue
        value = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta.read_bytes())[1].decode()
        assert value not in guid_index, value
        guid_index[value] = meta.with_suffix('').relative_to(ROOT).as_posix()
    isolated = history['isolated_serialization_guids']
    sharing = json.loads(read('assets/reference/shared-textures-source-manifest.json'))
    aliases = {r['source']['guid']: r['canonical'] for r in sharing['textures']}
    for row in aliases.values():
        meta = ROOT / (row['path'] + '.meta')
        if meta.is_file():
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta.read_bytes())[1].decode() == row['guid']
            guid_index[row['guid']] = row['path']

    def local(pointer):
        result = dict(pointer)
        result['guid'] = isolated.get(result['guid'], result['guid'])
        assert result['guid'] in guid_index, ('Installed binding no longer present', pointer)
        return result, guid_index[result['guid']]

    object_bindings = {}
    for key, row in history['objects'].items():
        if row.get('type') not in ('Material', 'Texture2D'):
            continue
        original = row['source']
        identity = original['bundle'], original['path_id']
        target_guid = isolated.get(row['guid'], row['guid'])
        target_guid = aliases.get(target_guid, {}).get('guid', target_guid)
        pointer = dict(fileID=2100000 if row['type'] == 'Material' else 2800000, guid=target_guid, type=2)
        assert identity not in object_bindings or object_bindings[identity] == pointer
        object_bindings[identity] = pointer
    if dependency_receipt:
        extra = json.loads(read(dependency_receipt))
        assert extra['manifest'] == current_version()
        for row in extra['outputs']:
            assert sha(read(row['path'])) == row['sha256']
            assert sha(read(row['path'] + '.meta')) == row['meta_sha256']
            origin, reference = row['source'], row['pointer']
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (row['path'] + '.meta')).read_bytes())[1].decode() == reference['guid']
            object_bindings[(origin['bundle'], origin['path_id'])] = reference
            guid_index[reference['guid']] = row['path']

    source, schemas = OfficialSource(), CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        bundles = {}

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            row = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            assert key not in sources or sources[key] == row
            sources[key] = row
            return key

        def original(key):
            row = history['actor_data']['sources'][key]['source']
            bundle = row['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = bundles[bundle][row['path_id']]
            record(obj)
            return obj

        def pointer(owner, value):
            obj = PPtr(**value, assetsfile=owner.assets_file).deref()
            record(obj)
            return obj

        def installed_pointer(obj):
            origin = apk.provenance(obj)
            key = origin['bundle'], origin['path_id']
            if key not in object_bindings:
                raise RequiredDependency(('Required current dependency needs installation', key))
            reference = object_bindings[key]
            if reference['guid'] not in guid_index:
                raise RequiredDependency(('Current dependency GUID missing', key, reference))
            # Only the reference is projected here; the dependency's contents
            # retain their independent current migration receipts.
            read(guid_index[reference['guid']] + '.meta')
            return reference

        def stage(path, before, body, origin, scope):
            old = documents(before.decode().replace('\r\n', '\n'))
            assert set(old) == {11400000} and set(old[11400000]) == {'MonoBehaviour'}
            previous = old[11400000]['MonoBehaviour']
            assert set(previous) == set(body), ('Review changed local binding format', path)
            raw = before if previous == body else ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
                + yaml.safe_dump(dict(MonoBehaviour=body), sort_keys=False, allow_unicode=True, width=1000000)).encode()
            metadata = read(path + '.meta')
            payloads[path] = raw
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(before), meta_sha256=sha(metadata),
                native=origin, scope=scope,
                format='Existing complete serialized binding layout and local GUID; current native values/references, source-path/GUID lookup aliases retained'))

        skeleton_script = 'unity/Assets/Game/Runtime/Offline/PartnersUI/PartnerNativeUiSkeletonAsset.cs'
        atlas_script = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeTextureAtlas.cs'
        for path in (skeleton_script, atlas_script):
            read(path)
            read(path + '.meta')

        def base(name, script):
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (script + '.meta')).read_bytes())[1].decode()
            return dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
                m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
                m_Script=dict(fileID=11500000, guid=guid, type=3), m_Name=name, m_EditorClassIdentifier='')

        done_atlases = set()
        def actor_bindings(actor):
            key = actor['source']
            _, path = local(history['native_actor_assets'][key])
            packet_path = PACKETS + Path(path).stem + '.bytes'
            assert packet_path in packet_proofs, ('Complete current packet is not proven', packet_path)
            packet, packet_meta = read(packet_path), read(packet_path + '.meta')
            _, npc, scale, blocks = unpack(packet, b'ZJCSPNUI')
            assert npc == actor['npcId']
            obj = original(key)
            fields = schemas.read(obj)
            assert fields['scale'] == scale and len(fields['atlasAssets']) == 1
            atlas = pointer(obj, fields['atlasAssets'][0])
            atlas_fields = schemas.read(atlas)
            materials = [pointer(atlas, v) for v in atlas_fields['materials']]
            page_textures = {}
            for material in materials:
                for property_name, texture in material.read().m_SavedProperties.m_TexEnvs:
                    if property_name == '_MainTex' and texture.m_Texture.path_id:
                        image = texture.m_Texture.deref()
                        record(image)
                        name = image.read().m_Name
                        assert name not in page_textures
                        page_textures[name] = image
            pages = []
            for name in dict.fromkeys(r['page'] for r in blocks[1]):
                matches = [page_textures[k] for k in (name, name + '_placeholder') if k in page_textures]
                assert len(matches) == 1, (path, name)
                pages.append(dict(Name=name, Placeholder=installed_pointer(matches[0])))
            split_names = []
            if actor['splitSource']:
                split = original(actor['splitSource'])
                split_fields = schemas.read(split)
                split_names = [r['ContentName'] for r in split_fields['ListAnimationContent']
                    if r['ContentName'] in blocks[0]['animations']]
            expected = base(fields['m_Name'], skeleton_script)
            expected.update(payload=dict(fileID=4900000,
                guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', packet_meta)[1].decode(), type=3),
                npcId=npc, combineSkins=[], defaultMix=fields['defaultMix'], pages=pages, splitAnimationNames=split_names)
            stage(path, read(path), expected, dict(identity=record(obj), fields=fields, packet_proofs=packet_proofs[packet_path]),
                'Complete installed UI skeleton binding; preserve local empty-combine-skin adapter and select only existing packet animations/atlas pages')

            # CAB names can change with a current bundle. The historical
            # actor-to-atlas pointer supplies the existing wrapper identity.
            candidates = [k for k in history['native_atlases'] if k.split(':')[-1] == str(atlas.path_id)]
            assert len(candidates) == 1, (key, candidates)
            _, atlas_path = local(history['native_atlases'][candidates[0]])
            if atlas_path in done_atlases:
                return
            done_atlases.add(atlas_path)
            raw = read(atlas_path)
            prior = documents(raw.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            assert Path(prior['sourcePath']).stem == atlas_fields['m_Name']
            expected = base(atlas_fields['m_Name'], atlas_script)
            expected.update(sourcePath=prior['sourcePath'], sourceGuid=prior['sourceGuid'], originalMetadata=dict(fileID=0),
                materials=[installed_pointer(m) for m in materials])
            stage(atlas_path, raw, expected, dict(identity=record(atlas), fields=atlas_fields),
                'Complete installed atlas binding and ordered actual current native material references; retain native-export path/GUID lookup aliases')
            print('Prepared detail bindings:', actor['npcId'], flush=True)

        for actor in history['actor_data']['actors']:
            if selected is not None and actor['source'] not in selected:
                continue
            try:
                actor_bindings(actor)
            except RequiredDependency as error:
                pending.append(dict(actor=actor['source'], npc_id=actor['npcId'], reason=str(error)))
                print('Current dependency required:', actor['npcId'], str(error), flush=True)

        if loader_paths:
            script = 'unity/Assets/Game/Runtime/Official/ProfessionUI/YooAssetTextureLoader.cs'
            read(script)
            read(script + '.meta')
            locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
            for address in loader_paths:
                row, = [r for r in history['dynamic_assets'] if r['path'] == address]
                _, path = local(row['asset'])
                location = locations[address]
                obj = apk.asset(location['bundle'], address)
                native_script = obj.read(check_read=False).m_Script.read()
                assert native_script.m_ClassName == 'YooAssetTextureLoader'
                fields = schemas.read(obj)

                def project(value):
                    if isinstance(value, dict):
                        if set(value) == {'m_FileID', 'm_PathID'}:
                            if not value['m_PathID']:
                                return dict(fileID=0)
                            target = pointer(obj, value)
                            if target.type.name == 'Texture2D':
                                return installed_pointer(target)
                            target_script = target.read(check_read=False).m_Script.read()
                            assert target_script.m_ClassName == 'SpineAtlasAsset', target_script.m_ClassName
                            key, = [k for k in history['native_atlases'] if k.split(':')[-1] == str(target.path_id)]
                            reference, _ = local(history['native_atlases'][key])
                            return reference
                        return {k: project(v) for k, v in value.items()}
                    if isinstance(value, (list, tuple)):
                        return [project(v) for v in value]
                    return int(value) if isinstance(value, bool) else value

                expected = base(fields['m_Name'], script)
                expected.update({k: project(v) for k, v in fields.items() if k != 'm_Script'})
                stage(path, read(path), expected, dict(identity=record(obj), fields=fields, address=address),
                    'Complete existing on-demand high-texture loader. Refresh current native fields and references; retain lazy GUID requests without converting unused runtime images')

    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('refresh_current_partner_detail_wrappers.py', 'current_component_schemas.py', 'official_unity_schema.py',
            'current_native_apk.py', 'bind_current_monster_skeleton_packets.py', 'prepare_current_partner_native.py', 'official_manifest.py'):
        read('scripts/' + name)
    for row in outputs:
        inputs.pop(row['path'], None)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
        target = work / 'staged' / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payloads[row['path']])
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, native_objects=sources, schemas=schemas.records, pending=pending,
        operation='Refresh complete existing UI skeleton and atlas binding assets only, from current native SkeletonDataAsset, split configuration, atlas/material/placeholder references and already proven complete current packets. Preserve the fixed local adapter schema and lookup aliases, paths, local IDs, scripts and GUIDs. Select only pages and animations in each installed packet. Referenced texture/material/payload contents retain their separate proofs. No unused actor conversion. Unchanged serialized binding format requires no runtime verification.')
    (work / 'current-partner-detail-wrappers-plan.json').write_bytes(encode(result))
    changed = [r for r in outputs if r['sha256'] != r['previous_sha256']]
    backup = work / 'preimages'
    for row in changed:
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / row['path']).read_bytes())
        assert sha(target.read_bytes()) == row['previous_sha256']
    backup.mkdir(parents=True, exist_ok=True)
    (backup / 'completed.json').write_bytes(encode(dict(outputs=changed)))
    for row in changed:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes(payloads[row['path']])
    (ROOT / destination).write_bytes(encode(result))
    print('Current detail bindings:', len(outputs), 'changed:', len(changed), 'required dependencies:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', help='Repository-relative JSON array of existing actor source identities')
    parser.add_argument('--dependencies', help='Current installed dependency receipt')
    parser.add_argument('--destination', default=RECEIPT)
    parser.add_argument('--loader-path', action='append')
    args = parser.parse_args()
    refresh(args.work, selection=args.selection, dependency_receipt=args.dependencies, destination=args.destination,
        loader_paths=args.loader_path)
