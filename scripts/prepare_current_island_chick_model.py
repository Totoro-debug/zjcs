"""Bind the current embedded chick display model to both island consumers."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from prepare_current_partner_native import documents

BASE = 'unity/Assets/Official/World/Map/10/'
NATIVE = BASE + 'NativeChickViewsCurrent/'
RESOURCE = 'Map10/Native/Chick/8417-model'
OUTPUT = NATIVE + 'Resources/' + RESOURCE + '.asset'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-chick-model-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(write=False):
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def guid(path):
        return re.search(rb'(?m)^guid: ([a-f0-9]{32})$', read(path + '.meta'))[1].decode()

    source_receipt = 'assets/reference/official-map/current-island-chick-views-source-manifest.json'
    proof = json.loads(read(source_receipt))
    if proof['manifest'] != current_version():
        raise ValueError('Use the selected current chick root')
    prefab = NATIVE + 'Resources/Map10/Native/Chick/8417-root.prefab'
    appearance = NATIVE + 'ChickAppearanceCatalog.asset'
    for path in (prefab, prefab + '.meta', appearance, appearance + '.meta'):
        if sha(read(path)) != proof['outputs'][path]:
            raise ValueError('Changed native chick model input: ' + path)
    docs = documents(read(prefab).decode('utf8'))
    # The current root embeds this display; the typed reference preserves its
    # real child identity instead of creating a second independently owned view.
    display, = [key for key, doc in docs.items() if doc.get('GameObject', {}).get('m_Name') == '8417_view']
    script = 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpinePrefabAssets.cs'
    read(script)
    payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
        '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
        '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
        '  m_Script: {fileID: 11500000, guid: ' + guid(script) + ', type: 3}\n'
        '  m_Name: 8417-model\n  m_EditorClassIdentifier:\n'
        '  Prefab: {fileID: ' + str(display) + ', guid: ' + guid(prefab) + ', type: 3}\n'
        '  Appearance: {fileID: 11400000, guid: ' + guid(appearance) + ', type: 2}\n').encode()
    token = hashlib.md5(('zjcs-official:' + OUTPUT.removeprefix('unity/')).encode()).hexdigest()
    metadata = ('fileFormatVersion: 2\nguid: ' + token + '\nNativeFormatImporter:\n  externalObjects: {}\n'
        '  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    generated = {OUTPUT: payload, OUTPUT + '.meta': metadata}
    consumers, original = [], {}
    for suffix in ('map10-entities.json', 'Resources/Map10/Entities/catalog.json'):
        path = BASE + suffix
        original[path] = (ROOT / path).read_bytes()
        data = json.loads(original[path])
        model, = [row for row in data['models'] if row['modelPath'] == 'Map/Common/EntityDisplaysWorldNPC/WorldNPC_11/8417_view']
        model['nativeModelResource'] = RESOURCE
        raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf8')
        if b'\r\n' in original[path]:
            raw = raw.replace(b'\n', b'\r\n')
        generated[path] = raw
        consumers.append(dict(path=path, model_path=model['modelPath'], fields=dict(nativeModelResource=RESOURCE)))
    read('scripts/prepare_current_island_chick_model.py')
    read('unity/Assets/Game/Runtime/Presentation/World/OfficialNativeMapNpcModel.cs')
    read('unity/Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs')
    plan = dict(manifest=current_version(), inputs=inputs, outputs={path: sha(raw) for path, raw in generated.items() if path not in original},
        partial_consumers=consumers,
        scope='Mount the current root-owned authored Model subtree with shared native Spine/appearance controllers. '
        'Full root/service lifecycle, movement node and rescue graph completion remain separate integration.')
    if write:
        for path, digest in inputs.items():
            if sha((ROOT / path).read_bytes()) != digest:
                raise ValueError('Chick model input changed: ' + path)
        for path, raw in original.items():
            if (ROOT / path).read_bytes() != raw:
                raise ValueError('Preserve concurrent island catalog changes: ' + path)
        for path, raw in generated.items():
            (ROOT / path).write_bytes(raw)
        RECEIPT.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf8')
    else:
        if json.loads(RECEIPT.read_bytes()) != plan:
            raise ValueError('Native chick model binding proof differs')
        for path, raw in generated.items():
            if (ROOT / path).read_bytes() != raw:
                raise ValueError('Native chick model binding differs: ' + path)
    print('Current embedded chick native model binding verified', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    prepare(parser.parse_args().write)
