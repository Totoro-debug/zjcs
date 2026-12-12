"""Bind the current authored first-battle NPC model to the map entity catalog."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents


PREFIX = 'unity/Assets/Official/World/Map/10/'
NATIVE = PREFIX + 'NativeNpcViewsCurrent/'
RESOURCE = 'Map10/Native/Npcs/8402-model'
OUTPUT = NATIVE + 'Resources/' + RESOURCE + '.asset'
RECEIPT = 'assets/reference/official-map/current-island-npc-model-source-manifest.json'
MODEL = 'Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/8402_view'


def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def prepare(write=False):
    source = OfficialSource()
    assert source.version == current_version()
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes(); inputs[path] = sha(raw); return raw

    def guid(path):
        return re.search(rb'^guid: ([0-9a-f]{32})$', read(path + '.meta'), re.M)[1].decode()

    native_receipt_path = 'assets/reference/official-map/current-island-npc-views-source-manifest.json'
    native_receipt = json.loads(read(native_receipt_path))
    assert native_receipt['manifest'] == source.version
    prefab = NATIVE + 'Resources/Map10/Native/Npcs/8402-view.prefab'
    appearance = NATIVE + 'IslandNpcAppearanceCatalog.asset'
    for path in (prefab, prefab + '.meta', appearance, appearance + '.meta'):
        assert sha(read(path)) == native_receipt['outputs'][path], path
    docs = documents(read(prefab).decode())
    root, = [key for key, doc in docs.items() if doc.get('GameObject', {}).get('m_Name') == '8402_view']
    model, = [doc['GameObject'] for doc in docs.values() if doc.get('GameObject', {}).get('m_Name') == 'Model']
    assert model['m_IsActive'] == 1
    script = 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpinePrefabAssets.cs'
    read(script)
    payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
        '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
        '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
        '  m_Script: {fileID: 11500000, guid: ' + guid(script) + ', type: 3}\n'
        '  m_Name: 8402-model\n  m_EditorClassIdentifier:\n'
        '  Prefab: {fileID: ' + str(root) + ', guid: ' + guid(prefab) + ', type: 3}\n'
        '  Appearance: {fileID: 11400000, guid: ' + guid(appearance) + ', type: 2}\n').encode()
    token = hashlib.md5(('zjcs-official:' + OUTPUT.removeprefix('unity/')).encode()).hexdigest()
    meta = ('fileFormatVersion: 2\nguid: ' + token + '\nNativeFormatImporter:\n  externalObjects: {}\n'
            '  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    generated = {OUTPUT: payload, OUTPUT + '.meta': meta}
    originals = {}
    consumers = []
    for suffix in ('map10-entities.json', 'Resources/Map10/Entities/catalog.json'):
        path = PREFIX + suffix; originals[path] = (ROOT / path).read_bytes()
        catalog = json.loads(originals[path]); row, = [row for row in catalog['models'] if row['modelPath'] == MODEL]
        row['nativeModelResource'] = RESOURCE
        raw = encoded(catalog)
        if b'\r\n' in originals[path]: raw = raw.replace(b'\n', b'\r\n')
        generated[path] = raw
        consumers.append(dict(path=path, model_path=MODEL, fields=dict(nativeModelResource=RESOURCE)))
        read(path + '.meta')
    read('scripts/prepare_current_island_npc_model.py')
    read('unity/Assets/Game/Runtime/Presentation/World/OfficialNativeMapNpcModel.cs')
    read('unity/Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs')
    read('unity/Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs.meta')
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={path: sha(raw) for path, raw in generated.items() if path not in originals},
        partial_consumers=consumers,
        operation='Reference the complete current native view and appearance catalog. Mount its authored Model subtree '
                  'with the shared original Spine/appearance controllers, retaining the independent shadow. '
                  'The model binding replaces both legacy static preview geometry and legacy baked Spine frames; '
                  'full entity root, view-driver and story graph lifecycle remain separate integration work.')
    if write:
        for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest, path
        for path, raw in originals.items(): assert (ROOT / path).read_bytes() == raw, path
        for path, raw in generated.items(): (ROOT / path).write_bytes(raw)
        (ROOT / RECEIPT).write_bytes(encoded(plan))
    else:
        assert json.loads((ROOT / RECEIPT).read_bytes()) == plan
        for path, raw in generated.items(): assert (ROOT / path).read_bytes() == raw, path
    print('Current original first-battle NPC model binding verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--write', action='store_true')
    prepare(parser.parse_args().write)
