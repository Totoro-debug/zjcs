"""Convert the verified current route skeleton for the existing local UI actor."""
import argparse
import json
from pathlib import Path
import re
import uuid
import yaml

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory
from prepare_current_partner_native import documents
from prepare_native_character_geometry import atlas_regions
from prepare_partner_native_battle import package
from convert_official_skeletons import reader_type, WHEEL_SHA256


def stage(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-route'
    source = OfficialSource()
    resources_path = folder / 'resources-source-manifest.json'
    animations_path = folder / 'animations-source-manifest.json'
    resources = json.loads(resources_path.read_bytes())
    animations = json.loads(animations_path.read_bytes())
    for proof in (resources, animations):
        if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
            raise ValueError('Use the verified current route inputs')
        verify_recorded_source(proof['generator'])
    def checked(row):
        path = ROOT / row['path']
        if identity(path) != row:
            raise ValueError('Current actor input changed: ' + str(path))
        return path
    outputs = {r['output']['path']: r for r in resources['outputs']}
    def resource(suffix):
        row, = [r for p, r in outputs.items() if p.endswith(suffix)]
        return checked(row['output'])
    skeleton_path = resource('/npc_middle_model.skel.bytes')
    atlas_path = resource('/npc_middle_model.atlas.txt')
    metadata_path = resource('/npc_middle_model_SkeletonData.asset')
    metadata = next(iter(documents(metadata_path.read_text('utf-8-sig')).values()))['MonoBehaviour']
    reader_class, binary_input = reader_type()
    reader = reader_class()
    raw = skeleton_path.read_bytes()
    data = reader.convert(raw)
    if reader.inp.index != len(raw):
        raise ValueError('Unconsumed current base skeleton bytes')
    base_names = list(data['animations'])
    for index, row in enumerate(animations['outputs']):
        raw = checked(row['payload']).read_bytes()
        reader.inp = binary_input(raw)
        reader.inp.strings = animations['string_pool']
        if reader.inp.read_string() != row['name']:
            raise ValueError('Original current split animation name changed')
        if row['name'] in data['animations']:
            raise ValueError('Duplicate current animation membership')
        data['animations'][row['name']] = reader._read_animation()
        if reader.inp.index != len(raw):
            raise ValueError('Unconsumed current split animation bytes: ' + row['name'])
        if (index + 1) % 100 == 0:
            print('Converted original current actor clips:', index + 1, flush=True)
    regions = atlas_regions(atlas_path.read_text('utf-8-sig'))
    by_original = resources['dependencies']
    pages = {}
    for material in resources['high_atlas']['materials']:
        placeholder = by_original[material['placeholder']]
        path = folder / 'resources-staged' / placeholder['output']
        row = outputs[path.relative_to(ROOT).as_posix()]
        body = next(iter(documents(checked(row['output']).read_text('utf-8-sig')).values()))['Texture2D']
        name = body['m_Name'].removesuffix('_placeholder')
        assignment, = [r for r in material['assignments'] if r['property'] == '_MainTex']
        if name in pages:
            raise ValueError('Duplicate current atlas page')
        pages[name] = assignment['pointer']
    names = list(dict.fromkeys(r['page'] for r in regions))
    if set(names) != pages.keys():
        raise ValueError('Complete the original atlas page membership')
    destination = folder / 'actor-staged'
    destination.mkdir(exist_ok=True)
    skeleton_json = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    regions_json = json.dumps(regions, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    payload = destination / 'npc_middle_model.bytes'
    payload.write_bytes(b'ZJCSPNUI' + package(0, metadata['scale'], skeleton_json, regions_json)[8:])
    def guid(name):
        return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-dungeon-route-actor:' + name).hex
    payload_guid = guid('payload')
    Path(str(payload) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + payload_guid + '\nTextScriptImporter:\n  externalObjects: {}\n', encoding='utf-8')
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/PartnersUI/PartnerNativeUiSkeletonAsset.cs'
    script_meta = Path(str(script) + '.meta')
    script_guid, = re.findall(r'^guid: ([a-f0-9]{32})$', script_meta.read_text(), re.M)
    asset = destination / 'npc_middle_model.asset'
    body = dict(MonoBehaviour=dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=script_guid, type=3), m_Name='npc_middle_model_SkeletonData', m_EditorClassIdentifier='',
        payload=dict(fileID=4900000, guid=payload_guid, type=3), npcId=0, combineSkins=[], defaultMix=metadata['defaultMix'],
        pages=[dict(Name=name, Placeholder=pages[name]) for name in names], splitAnimationNames=[r['name'] for r in animations['outputs']]))
    asset.write_bytes(('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' + yaml.safe_dump(body, sort_keys=False)).replace('\n', '\r\n').encode())
    Path(str(asset) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + guid('asset') + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n', encoding='utf-8')
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, resources=identity(resources_path), animations=identity(animations_path),
        generator=identity(Path(__file__).resolve()), decoder_wheel_sha256=WHEEL_SHA256,
        runtime_asset_script=identity(script), runtime_asset_meta=identity(script_meta),
        converters=[identity(ROOT / 'scripts' / name) for name in ('convert_official_skeletons.py', 'prepare_partner_native_battle.py', 'prepare_native_character_geometry.py')],
        outputs=[identity(p) for p in sorted(destination.iterdir()) if p.is_file()], base_animations=base_names,
        counts=dict(bones=len(data['bones']), skins=len(data['skins']), animations=len(data['animations']), atlas_pages=len(names)),
        scope='Exact current source converted for the existing local UI actor; original SDK pose comparison, rendering, prefab binding and installation remain pending.')
    original_code = source.prepared_path / 'official-code/client-source/AppearanceCombineSkin.cs'
    source.verify_code_files([original_code])
    proof['original_skin_code'] = identity(original_code)
    (folder / 'actor-source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Converted current route actor:', proof['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
