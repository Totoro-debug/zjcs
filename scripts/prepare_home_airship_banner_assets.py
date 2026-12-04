"""Bind current original banner language images and texts to local runtime resources."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import yaml

from official_apk import Apk, ROOT
from prepare_map16_story_source import decode_localization
from validation_workspace import validation_directory


def read_source():
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = hashlib.sha256(raw).hexdigest()
        return raw

    config_proof = json.loads(read('assets/reference/home-airship-config-source-manifest.json'))
    native = json.loads(read('assets/reference/home-airship-activity-banner-native-source-manifest.json'))
    for path, expected in native['outputs'].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError('Changed installed native banner resource: ' + path)
    for path, expected in config_proof['outputs'].items():
        if hashlib.sha256(read(path)).hexdigest() != expected:
            raise ValueError('Changed installed Airship configuration: ' + path)
    config = json.loads(read('unity/Assets/Game/Resources/Home/Airship/airship-config.json'))
    locations = {row['location'] for row in native['prefabs']}
    with Apk.current() as apk:
        if native['manifest'] != apk.version or config_proof['official_manifest'] != apk.version:
            raise ValueError('Banner validation must use the selected official source')
        enum_path = apk.source.prepared_path / 'official-code/common-source/Common/ActivityEntryType.cs'
        enum = enum_path.read_text(encoding='utf-8-sig')
        inputs.update(apk.source.verify_code_files([enum_path]))
        fallback_path = apk.source.prepared_path / 'official-code/framework-firstpass-source/Framework/LocalizationTextService.cs'
        fallback = fallback_path.read_text(encoding='utf-8-sig')
        if not re.search(r'public static string GetMissingKeyText\(string key, bool isShowMissingKeyText\)\s*\{\s*return key;\s*\}', fallback):
            raise ValueError('Review the original missing-localization behavior')
        inputs.update(apk.source.verify_code_files([fallback_path,
            fallback_path.with_name('LocalizationBinaryTextService.cs')]))
        names = {int(number): name for name, number in re.findall(r'\b(\w+)\s*=\s*(\d+)', enum)}
        rows = []
        entries = {(row['ActivityType'], row['Id']): row for row in config['tables']['activity_entry']}
        for row in config['tables']['activity_airship_banner']:
            if row['PrefabPath'] not in locations:
                raise ValueError('Original banner has no installed native prefab')
            entry = entries.get((row['EntryType'], row['Id']))
            rows.append(dict(name=row['PrefabPath'].rsplit('/', 1)[-1], location=row['PrefabPath'],
                             entryType=row['EntryType'], id=row['Id'],
                             hasEntry=entry is not None and entry['IsShow'],
                             entryPrefabPath=entry['EntryPrefabPath'] if entry and entry['IsShow'] else None,
                             key=f"activity_entry_{names[row['EntryType']]}_{row['Id']}_mainTitle"))
        if len(rows) != len(locations):
            raise ValueError('Validate every recovered original banner')
        keys = {row['key'] for row in rows}
        # The selected current files omit this title. Preserve the verified SDK
        # result in the resource probe; this does not authorize an activity UI.
        known_missing = {'activity_entry_LinkageActivityPreview_202_mainTitle'}
        texts, language_sources = decode_localization(apk, keys, keys - known_missing)
        for row in rows:
            row['localized'] = row['key'] in texts
            row['text'] = texts.get(row['key'], row['key'])
        read('scripts/prepare_home_airship_banner_assets.py')
        result = dict(manifest=apk.version, rows=rows, inputs=inputs, localization_sources=language_sources,
                      missing_title_keys=sorted(keys - texts.keys()))
    return result, native


def install(data, native):
    code = 'unity/Assets/Game/Runtime/Offline/HomeAirship/OfflineHomeAirshipBannerAssets.cs'
    asset = 'unity/Assets/Game/Resources/Home/Airship/BannerAssets.asset'
    receipt_path = ROOT / 'assets/reference/home-airship-banner-assets-source-manifest.json'
    previous = json.loads(receipt_path.read_bytes())['outputs'] if receipt_path.exists() else {}
    outputs = {}

    def write(path, raw):
        target = ROOT / path
        if target.exists() and target.read_bytes() != raw and hashlib.sha256(target.read_bytes()).hexdigest() != previous.get(path):
            raise ValueError('Preserve edited banner resource: ' + path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != raw:
            target.write_bytes(raw)
        outputs[path] = hashlib.sha256(raw).hexdigest()

    def metadata(path, importer):
        guid = hashlib.md5(('zjcs:home-airship-banner-assets:' + path).encode()).hexdigest()
        write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + guid + '\n' + importer + ':\n  externalObjects: {}\n').encode())
        return guid

    script_guid = metadata(code, 'MonoImporter')
    images = []
    for row in native['resources'].values():
        if row['type'] != 'Sprite' or not row['output'].startswith('Image/Language/zh_CN/'):
            continue
        path = 'unity/Assets/Official/Home/Airship/Banner/' + row['output']
        raw = (ROOT / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != native['outputs'][path]:
            raise ValueError('Original Chinese image changed: ' + path)
        ids = re.findall(rb'(?m)^--- !u!213 &(-?\d+)', raw)
        if len(ids) != 1:
            raise ValueError('Resolve the original language sprite identity: ' + path)
        images.append(dict(Path=row['output'].removeprefix('Image/').removesuffix('.asset') + '.png',
                           Sprite=dict(fileID=int(ids[0]), guid=row['guid'], type=2)))
    if len(images) != 2:
        raise ValueError('Bind both original dynamic Chinese banner images')
    fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
                  m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
                  m_Script=dict(fileID=11500000, guid=script_guid, type=3), m_Name='Original Airship Banner Resources',
                  m_EditorClassIdentifier='', mImages=images,
                  mTitles=[dict(Key=row['key'], Text=row['text']) for row in data['rows'] if row['localized']],
                  mMissingTitleKeys=data['missing_title_keys'])
    write(asset, ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                  yaml.safe_dump(dict(MonoBehaviour=fields), allow_unicode=True, sort_keys=False, width=120)).encode())
    metadata(asset, 'NativeFormatImporter')
    inputs = {**data['inputs'], code: hashlib.sha256((ROOT / code).read_bytes()).hexdigest()}
    receipt = dict(manifest=data['manifest'], inputs=inputs, localization_sources=data['localization_sources'],
                   titles=data['rows'], images=images, missing_title_keys=data['missing_title_keys'], outputs=outputs,
                   scope='Original language image references and exact current title values. A missing title remains explicit. No activity availability or UI opening is provided.')
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed original banner images:', len(images), '; localized titles:', len(fields['mTitles']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--validation', action='store_true')
    args = parser.parse_args()
    data, native = read_source()
    if args.install:
        install(data, native)
    else:
        work = validation_directory()
        if work == ROOT / 'output/validation':
            raise ValueError('Use an owned validation workspace')
        (work / 'banner-probe-input.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
        print('Verified original Chinese banner titles:', sum(row['localized'] for row in data['rows']),
              '; SDK missing-key results:', len(data['missing_title_keys']))
