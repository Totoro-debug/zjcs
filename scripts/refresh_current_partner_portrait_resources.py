"""Refresh only installed partner portrait packages and their current native bindings."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from UnityPy.classes.PPtr import PPtr

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from bind_current_minimap_prefab_graphs import sha
from refresh_current_weapon_meshes import documents, guid, same_format


HISTORY = 'assets/reference/partner-portrait-assets-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-portrait-resources-source-manifest.json'
RULES = 'unity/Assets/Official/Partners/partner-rules.json'


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def unpack(raw):
    assert raw[:8] == b'ZJCSPNPC' and struct.unpack_from('<I', raw, 8)[0] == 1
    length = struct.unpack_from('<I', raw, 12)[0]
    version = raw[16:16 + length].decode()
    npc, scale = struct.unpack_from('<if', raw, 16 + length)
    offset = 24 + length
    blocks, values = [], []
    for _ in range(2):
        size = struct.unpack_from('<I', raw, offset)[0]
        digest = raw[offset + 4:offset + 36]
        compressed = struct.unpack_from('<I', raw, offset + 36)[0]
        block = raw[offset:offset + 40 + compressed]
        value = gzip.decompress(block[40:])
        assert len(value) == size and hashlib.sha256(value).digest() == digest
        blocks.append(block)
        values.append(value)
        offset += 40 + compressed
    assert offset == len(raw)
    return version, npc, scale, blocks, values


def pack_block(raw):
    compressed = gzip.compress(raw, mtime=0)
    return struct.pack('<I', len(raw)) + hashlib.sha256(raw).digest() + struct.pack('<I', len(compressed)) + compressed


def stage(work):
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, adapters, native, portraits = {}, [], [], {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def output(path, raw, previous, **proof):
        metadata = read(path + '.meta')
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw), meta_sha256=sha(metadata), **proof))
        inputs.pop(path, None)

    assert json.loads(read('official-source.json'))['active'] == source.version == '911_156995'
    history = json.loads(read(HISTORY))
    rule_proof = json.loads(read('assets/reference/partner-rules-source-manifest.json'))
    assert rule_proof['manifest'] == source.version and rule_proof['output']['path'] == RULES
    rules_raw = read(RULES)
    assert sha(rules_raw) == rule_proof['output']['sha256']
    rules = {r['Id']: r for r in json.loads(rules_raw)['tables']['npc']}
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    reader_class, _ = reader_type()
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    selected = {r['npcId']: r for r in history['portraits']}
    assert len(selected) == len(history['portrait_source']['portraits']) == 54
    texture_guids = {}
    for path in history['outputs']:
        if '/Portraits/Textures/' in path and path.endswith('.asset'):
            texture_guids[guid(read(path + '.meta'))] = path
    native_hashes = history['portrait_source']['objects']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def record(obj, role):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            digest = sha(obj.get_raw_data())
            old = native_hashes.get(key)
            native[key] = dict(source=apk.provenance(obj), object_sha256=digest, type=obj.type.name,
                historical_object_sha256=old['payload_sha256'] if old else None, role=role)
            return key

        def same_input(obj, role):
            key = record(obj, role)
            assert native[key]['object_sha256'] == native[key]['historical_object_sha256'], ('Regenerate changed native portrait input explicitly', role, obj.peek_name())
            return key

        def pointer(value, owner):
            return PPtr(**value, assetsfile=owner.assets_file).deref()

        def text(obj):
            raw = obj.read().m_Script
            return raw if isinstance(raw, bytes) else raw.encode('utf8', 'surrogateescape')

        for original in history['portrait_source']['portraits']:
            npc = original['npcId']
            row, installed = rules[npc], selected[npc]
            address = 'Assets/AppearanceAssets/NpcPortrait/' + row['FullBodyLiveImage']
            assert address == original['address']
            assert row['LiveOffset'] == original['liveOffset'] and row['LiveScale'] == original['liveScale']
            bundle = 'defaultpackage_assets_appearanceassets_npcportrait_' + row['FullBodyLiveImage'].split('/', 1)[0].lower() + '.bundle'
            asset = apk.asset(bundle, address)
            assert same_input(asset, 'SkeletonDataAsset') == original['original']
            fields = schemas.read(asset)
            assert fields == original['fields']
            binary = pointer(fields['skeletonJSON'], asset)
            assert same_input(binary, 'Skeleton binary') == original['binary']['original']
            binary_raw = text(binary)
            assert sha(binary_raw) == original['binary']['sha256']
            base = 'unity/Assets/Official/Partners/Portraits/' + str(npc) + '/'
            config_path = base + 'original-configuration.json'
            config_raw = read(config_path)
            assert sha(config_raw) == history['outputs'][config_path]
            configuration = json.loads(config_raw)
            assert configuration['portrait'] == original
            current_config = deepcopy(configuration)
            assert len(fields['atlasAssets']) == len(configuration['atlases']) == len(installed['pages']) == 1
            material_changes = []
            for index, ref in enumerate(fields['atlasAssets']):
                atlas = pointer(ref, asset)
                atlas_config = current_config['atlases'][index]
                assert same_input(atlas, 'SpineAtlasAsset') == atlas_config['original']
                atlas_fields = schemas.read(atlas)
                assert atlas_fields == atlas_config['fields']
                atlas_file = pointer(atlas_fields['atlasFile'], atlas)
                assert same_input(atlas_file, 'Atlas text') == atlas_config['text']['original']
                assert sha(text(atlas_file)) == atlas_config['text']['sha256']
                assert len(atlas_fields['materials']) == len(atlas_config['materials']) == 1
                for ref, material_config in zip(atlas_fields['materials'], atlas_config['materials']):
                    material = pointer(ref, atlas)
                    assert record(material, 'Material') == material_config['original']
                    material_fields = json.loads(encode(material.read_typetree(check_read=True)))
                    same_format(material_config['fields'], material_fields)
                    if material_config['fields'] != material_fields:
                        material_changes.append(dict(original=material_config['original'], previous_fields=material_config['fields'], current_fields=material_fields))
                    material_config['fields'] = material_fields
                    shader = pointer(material_fields['m_Shader'], material)
                    shader_key = record(shader, 'Native shader descriptor; Android compiled payload is not installed by this projection')
                    shader_name = shader.read().m_ParsedForm.m_Name
                    material_config['shader'] = dict(original=shader_key, name=shader_name)
                    textures = [(name, pointer(env['m_Texture'], material)) for name, env in material_fields['m_SavedProperties']['m_TexEnvs'] if env['m_Texture']['m_PathID']]
                    assert len(textures) == len(material_config['textures']) == 1
                    property_name, texture = textures[0]
                    texture_config, = material_config['textures']
                    assert property_name == texture_config['property'] == '_MainTex'
                    assert same_input(texture, 'Texture2D') == texture_config['original']
                    page, = installed['pages']
                    assert page['Name'] == texture_config['name'] == texture.peek_name()
                    texture_path = texture_guids[page['Texture']['guid']]
                    texture_raw = read(texture_path)
                    assert sha(texture_raw) == history['outputs'][texture_path]
                    output(texture_path, texture_raw, texture_raw, npc_id=npc, current_native=texture_config['original'],
                        format='Existing full Windows Texture2D fields/mip pixels and local page GUID retained; actual current material texture pointer has the identical full native payload')
            package_path = installed['binary']
            package_raw = read(package_path)
            assert sha(package_raw) == history['outputs'][package_path]
            old_manifest, original_npc, scale, blocks, values = unpack(package_raw)
            assert old_manifest == history['manifest'] == '884_156692' and original_npc == npc
            assert struct.pack('<f', scale) == struct.pack('<f', fields['scale'])
            assert sha(values[0]) == history['portrait_source']['outputs'][original['skeleton']]
            assert sha(values[1]) == history['portrait_source']['outputs'][original['atlasRegions']]
            reader = reader_class()
            skeleton = reader.convert(binary_raw)
            assert reader.inp.index == len(binary_raw)
            old_skeleton = json.loads(values[0])
            assert skeleton['skeleton']['spine'] == old_skeleton['skeleton']['spine'] == '4.2.28'
            assert skeleton.keys() == old_skeleton.keys()
            skeleton_raw = encode(skeleton)
            if skeleton_raw != values[0]:
                blocks[0] = pack_block(skeleton_raw)
            version = source.version.encode()
            package = b'ZJCSPNPC' + struct.pack('<II', 1, len(version)) + version + struct.pack('<if', npc, scale) + b''.join(blocks)
            output(package_path, package, package_raw, npc_id=npc, current_native=original['binary']['original'],
                skeleton_sha256=sha(skeleton_raw), atlas_regions_sha256=sha(values[1]), previous_skeleton_sha256=sha(values[0]),
                format='Existing ZJCSPNPC version 1 envelope, scale, gzip/hash blocks and Spine 4.2.28 JSON schema retained; current lossless decoder and source version applied')
            counts = dict(**{name: len(skeleton.get(name, [])) for name in ('bones', 'slots', 'skins', 'animations', 'ik', 'transform', 'path', 'physics')},
                attachments=dict(Counter(attachment.get('type', 'region') for skin in skeleton['skins'] for values in skin.get('attachments', {}).values() for attachment in values.values())))
            assert counts == original['counts']
            config_payload = config_raw if current_config == configuration else encode(current_config) + b'\n'
            output(config_path, config_payload, config_raw, npc_id=npc, material_changes=material_changes,
                format='Existing native configuration JSON fields and Material serializedVersion retained; actual current shader identities and full saved property arrays synchronized')
            resource = 'unity/Assets/Game/Resources/Partners/Portraits/Npc' + str(npc) + '.asset'
            resource_raw = read(resource)
            assert history['outputs'][resource] in (sha(resource_raw), sha(resource_raw.replace(b'\r\n', b'\n')))
            resource_fields = documents(resource_raw)[11400000]['MonoBehaviour']
            assert resource_fields['pages'] == [dict(Name=page['Name'], Texture=dict(page['Texture'], type='2'))]
            assert resource_fields['data']['guid'] == guid(read(package_path + '.meta'))
            assert resource_fields['originalConfiguration']['guid'] == guid(read(config_path + '.meta'))
            updated, count = re.subn(rb"(?m)^(  manifest: )'?884_156692'?", rb"\g<1>'911_156995'", resource_raw)
            assert count == 1
            output(resource, updated, resource_raw, npc_id=npc,
                format='Existing ScriptableObject schema, page order, texture/package/config GUIDs and lazy resource lifetime retained; source identity synchronized')
            portraits.append(dict(npc_id=npc, address=address, root=original['original'], counts=counts,
                package=package_path, configuration=config_path, resource=resource, material_changes=len(material_changes),
                decoder_projection_changed=skeleton_raw != values[0]))
            print('Staged current partner portrait:', npc, 'material changes:', len(material_changes), 'decoder changes:', skeleton_raw != values[0], flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('unity/Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerPortraitAsset.cs',
                 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.PartnerPortrait.cs'):
        raw = read(path)
        assert raw.count(b'"884_156692"') == 1
        payload = raw.replace(b'"884_156692"', b'"911_156995"')
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        adapters.append(dict(installed_path=path, previous_sha256=sha(raw), installed_sha256=sha(payload),
            meta_sha256=sha(read(path + '.meta')), scope='Only the source identity literal paired with the installed portrait assets/packages; format version and identity/scale/integrity checks remain in force'))
        inputs.pop(path)
    for name in ('refresh_current_partner_portrait_resources.py', 'convert_official_skeletons.py', 'current_component_schemas.py',
                 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py', 'refresh_current_weapon_meshes.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    assert len(outputs) == 216 and len({r['path'] for r in outputs}) == len(outputs)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        runtime_adapters=adapters, portraits=portraits, native_objects=native, schemas=schemas.records,
        decoder=dict(name='SkelToJson', version='1.0.1', wheel_sha256=WHEEL_SHA256, float_rounding=False),
        operation='Refresh only the existing 54 partner portrait selections. Follow actual current data/atlas/material/texture pointers, preserve source skin/timeline data, existing package version 1, Spine 4.2.28 schema, Windows texture payloads, paths and GUIDs. Native material saved-property values and shader descriptors are synchronized without installing Android compiled shader payloads. Source identity is paired across the data envelope and lazy loader. Same formats require no runtime validation. No unused portrait, skin, texture or animation is converted; historical receipts remain unchanged.')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + adapters:
        path = row.get('path', row.get('installed_path'))
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
    (work / 'partner-portrait-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged partner portrait closure:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), flush=True)


def install(work):
    assert not (ROOT / RECEIPT).exists()
    raw = (work / 'partner-portrait-plan.json').read_bytes()
    plan = json.loads(raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs'] + plan['runtime_adapters']:
        path = row.get('path', row.get('installed_path'))
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row.get('sha256', row.get('installed_sha256')), path
    for row in plan['outputs'] + plan['runtime_adapters']:
        path = row.get('path', row.get('installed_path'))
        if row.get('sha256', row.get('installed_sha256')) != row['previous_sha256']:
            (ROOT / path).write_bytes((work / 'staged' / path).read_bytes())
    (ROOT / RECEIPT).write_bytes(raw)
    print('Installed existing partner portrait resources:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work)
