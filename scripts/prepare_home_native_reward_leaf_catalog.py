"""Bind the verified native leaf prefabs to their original GUIDs."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource

SOURCE = ROOT / 'assets/reference/home-random-reward-leaves-native-source-manifest.json'
OUTPUT = ROOT / 'unity/Assets/Game/Resources/Home/NativeRewardLeafPrefabs.asset'
RECEIPT = ROOT / 'assets/reference/home-random-reward-leaf-catalog-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    proof = json.loads(SOURCE.read_bytes())
    if source.version != current_version() or proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the verified selected native leaf closure')
    inputs = {SOURCE.relative_to(ROOT).as_posix(): sha(SOURCE.read_bytes())}
    routes = {row['location']: row for row in proof['routes']}
    entries = []
    for original in proof['configured_assets']:
        location = original['path'].removeprefix('Assets/Prefabs/').removesuffix('.prefab')
        route = routes[location]
        reference = ROOT / ('unity/Assets/Game/Resources/' + route['resource'] + '.asset')
        key = reference.relative_to(ROOT).as_posix()
        raw = reference.read_bytes()
        if sha(raw) != proof['outputs'][key]:
            raise ValueError('Native leaf reference changed: ' + key)
        pointer = route['pointer']
        expected = 'mPrefab: {fileID: %s, guid: %s, type: %s}' % (pointer['fileID'], pointer['guid'], pointer['type'])
        if ('mOriginalLocation: ' + location) not in raw.decode('utf8') or expected not in raw.decode('utf8'):
            raise ValueError('Native leaf reference identity differs: ' + key)
        inputs[key] = sha(raw)
        entries.append(dict(path=location, guid=original['guid'], pointer=pointer))
    if not entries or len({entry['guid'] for entry in entries}) != len(entries):
        raise ValueError('Original leaf GUIDs must be nonempty and unique')
    script_meta = Path(str(CATALOG) + '.meta')
    inputs[CATALOG.relative_to(ROOT).as_posix()] = sha(CATALOG.read_bytes())
    script_guid = re.search(r'^guid: ([0-9a-f]{32})$', script_meta.read_text('utf8'), re.M)[1]
    inputs[script_meta.relative_to(ROOT).as_posix()] = sha(script_meta.read_bytes())
    lines = ['%YAML 1.1', '%TAG !u! tag:unity3d.com,2011:', '--- !u!114 &11400000', 'MonoBehaviour:',
             '  m_ObjectHideFlags: 0', '  m_CorrespondingSourceObject: {fileID: 0}',
             '  m_PrefabInstance: {fileID: 0}', '  m_PrefabAsset: {fileID: 0}',
             '  m_GameObject: {fileID: 0}', '  m_Enabled: 1', '  m_EditorHideFlags: 0',
             '  m_Script: {fileID: 11500000, guid: ' + script_guid + ', type: 3}',
             '  m_Name: NativeRewardLeafPrefabs', "  m_EditorClassIdentifier: ''", '  Entries:']
    for entry in entries:
        pointer = entry['pointer']
        lines += ['  - Path: ' + entry['path'], '    AssetGuid: ' + entry['guid'],
                  '    Asset: {fileID: %s, guid: %s, type: %s}' % (pointer['fileID'], pointer['guid'], pointer['type'])]
    guid = hashlib.md5(b'zjcs:native-reward-leaf-catalog').hexdigest()
    outputs = {OUTPUT: ('\n'.join(lines) + '\n').encode(),
               Path(str(OUTPUT) + '.meta'): ('fileFormatVersion: 2\nguid: ' + guid +
                    '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()}
    prior = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != prior.get(key):
            raise ValueError('Preserve another catalog edit: ' + key)
    for path, raw in outputs.items():
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                   generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                   outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
                   bindings=entries,
                   scope='Original GUID lookup for the existing native leaf prefabs through the shared resource loader.')
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original native leaf GUID catalog:', len(entries), 'prefabs')


if __name__ == '__main__':
    prepare()
