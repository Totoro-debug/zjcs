"""Install current island Wwise packages for the shared Windows engine."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import Apk, ROOT
from official_tables import Constructors
from map14_audio_source import AudioSource, sha
from convert_wwise_android_package import convert_android_package_to_windows
from prepare_battle_native_sound_dependencies import closure, media_receipts, global_settings, MINIMUM
from prepare_battle_native_sound_sources import values

CATALOG = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/Audio/native-sound.json'
PACKAGES = ROOT / 'unity/Assets/Official/Combat/NativeSound/Packages'
RECEIPT = ROOT / 'assets/reference/official-map/map10-native-audio-source-manifest.json'
PRE_ISLAND = {'FirstStory', 'RepaireFurniture2', 'InitialWeapon', 'FirstWearEquip', 'FirstEquipSkill', 'FirstEnterMap'}


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))


def build(work):
    if work.resolve().parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source_path = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
    source_receipt = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
    proof = json.loads(source_receipt.read_bytes())
    if proof['manifest'] != current_version() or proof['output'] != identity(source_path):
        raise ValueError('Current island story source changed')
    story = json.loads(source_path.read_bytes())
    voice_keys = {row['VoiceEventKey'] for row in story['dialogues']
        if row['StoryName'] not in PRE_ISLAND and row['DialogType'] == 1 and row['VoiceEventKey']}
    legacy_mapping = ROOT / 'unity/Assets/StreamingAssets/Map10Audio/map10-audio.json'
    mapping = json.loads(legacy_mapping.read_bytes())
    effect_keys = {sound['eventKey'] for playable in mapping['playables'] for sound in playable['sounds']}
    tables, inputs = {}, []
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        constructors = Constructors(code)
        for name, constructor, bundle in (
            ('bgm_event_key', 'TbBgmEventKeyInfo', 'config_luban'),
            ('map', 'TbMapInfo', 'config_luban_map'),
            ('map_area_bgm', 'TbMapAreaBgmInfo', 'config_luban_map'),
            ('map_region_bgm', 'TbMapRegionBgmInfo', 'config_luban_map')):
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, constructor)
            inputs.append(dict(table=name, sha256=sha(raw), source=apk.provenance(obj)))
        map_info, = [row for row in tables['map'] if row['ClassId'] == 10]
        config, = [row for row in tables['bgm_event_key'] if row['BgmId'] == map_info['MapBgmId']
            and row['IsDefault'] and row['Region'] == 0 and row['ReleaseType'] == 2]
        for name in ('map_area_bgm', 'map_region_bgm'):
            if any(row.get('MapClassId', row.get('MapClass')) == 10 for row in tables[name]):
                raise ValueError('Bind original island region/area music overrides')
        code_paths = [code / 'client-source' / (name + '.cs') for name in ('MapBgmHandler', 'TalkDialog', 'OptionTalkDialogPanel')]
        code_paths += [code / 'common-source/Common' / (name + '.cs') for name in constructors.sources]
        code_proofs = apk.source.verify_code_files(code_paths)
    music = {action + 'EventKey': config['Bgm' + action + 'EventKey'] for action in ('Play', 'Stop', 'Pause', 'Resume')}
    keys = voice_keys | effect_keys | set(music.values()) | {'Voice_StopAll'}
    events, actions, banks = [], {}, set()
    staged = {}
    with AudioSource(expected_version=current_version(), work_directory=work) as audio:
        for key in sorted(keys):
            identifier, names = audio.load_event(key)
            if not names:
                raise ValueError('Unbound current island sound event: ' + key)
            banks.update(names)
            ordered = values(audio.by_id[identifier][1], 'ulActionID')
            events.append(dict(name=key, id=identifier, banks=names, actions=ordered))
            for action in ordered:
                actions[action] = dict(id=action, fields=audio.by_id[action][1])
        audio.objects(MINIMUM)
        if (PACKAGES / 'Minimum.pck').read_bytes() != convert_android_package_to_windows(audio.package(MINIMUM)):
            raise ValueError('The shared native engine must use the selected current Minimum package')
        objects, edges, parameters = closure(audio, list(actions.values()))
        media = media_receipts(audio, {key for row in objects if row['type'] == 2 for key in values(row['fields'], 'sourceID')})
        chunks, defaults = global_settings(audio)
        catalog_packages, package_proofs = [], []
        base = json.loads((ROOT / 'unity/Assets/Official/Combat/NativeSound/Resources/Combat/Wwise/catalog.json').read_bytes())
        base_banks = {row['bank'] for row in base['packages']}
        for bank in sorted(banks):
            if bank in base_banks:
                raise ValueError('Bind already loaded shared bank identity before island conversion: ' + bank)
            suffix = '_' + bank.lower() + '_pck.rawfile'
            name, = [name for name in audio.packages if name.endswith(suffix)]
            raw = audio.package(name)
            filename = bank + '.pck'
            staged[PACKAGES / filename] = convert_android_package_to_windows(raw)
            catalog_packages.append(dict(file=filename, bank=bank, language='zh_CN' if '_zh_cn_' in name else ''))
            package_proofs.append(dict(bank=bank, original=name, source=audio.receipts()[name]))
        catalog = dict(manifest=current_version(), sdk_version='2022.1.18.8567', mapClassId=10, packages=catalog_packages,
            music=music, stopVoiceEvent='Voice_StopAll', voices=sorted(voice_keys), events=events)
        staged[CATALOG] = (json.dumps(catalog, ensure_ascii=False, indent=2) + '\n').encode('utf8')
        receipt = dict(manifest=current_version(), apk_sha256=audio.selected.apk_sha256,
            inputs=[identity(source_path), identity(source_receipt), identity(legacy_mapping), identity(PACKAGES / 'Minimum.pck')],
            tables=inputs, code=code_proofs, packages=package_proofs, routing_packages=audio.receipts(),
            events=events, actions=list(actions.values()), objects=objects, edges=edges, media=media,
            global_chunks=chunks, parameters=parameters, defaults=defaults,
            tools=[identity(Path(__file__).resolve()), identity(ROOT / 'scripts/convert_wwise_android_package.py')],
            operation='Current original whole banks and media use the shared Windows Wwise engine and original BGM stack. '
                'Only the verified AKPK platform header is converted. Original actions, fades, buses, DSP, RTPC and media remain in their native banks.')
    previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    known = {row['path']: row['sha256'] for row in previous.get('outputs', [])}
    for path, raw in staged.items():
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != known.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve changed native audio output: ' + str(path))
    outputs = []
    for path, raw in staged.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs.append(dict(identity(path), bytes=len(raw)))
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:map10-native-audio:' + path.name).hex + '\n').encode())
        outputs.append(identity(meta))
    receipt['outputs'] = outputs
    folder_meta = Path(str(CATALOG.parent) + '.meta')
    if not folder_meta.exists():
        folder_meta.write_bytes(('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:map10-native-audio:folder').hex
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode())
    outputs.append(identity(folder_meta))
    RECEIPT.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    print('Current native island audio:', len(events), 'events,', len(catalog_packages), 'whole packages', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    build(parser.parse_args().workspace.resolve())
