"""Install independently loadable routes without rewriting other Home modules."""
import hashlib
import re
from pathlib import Path

from official_apk import ROOT
from prepare_partner_card_native import guid, sha


def install_prefab_routes(prefabs, *, previous_outputs=None):
    destination = ROOT / 'unity/Assets/Game/Resources/Home/NativePrefabs'
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeNativeAssets/HomeNativePrefabReference.cs'
    script_guid = guid(Path(str(script) + '.meta'))
    previous = previous_outputs or {}
    outputs, routes, queued = {}, [], {}
    for row in prefabs:
        location, pointer = row['location'], row['pointer']
        if not re.fullmatch(r'[A-Za-z0-9_/]+', location) or any(r['location'] == location for r in routes):
            raise ValueError('Use unique original prefab addresses')
        token = sha(location.encode())
        target = destination / (token + '.asset')
        raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
            '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
            '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
            '  m_Script: {fileID: 11500000, guid: ' + script_guid + ', type: 3}\n'
            '  m_Name: ' + token + '\n  m_EditorClassIdentifier:\n  mOriginalLocation: ' + location + '\n'
            '  mPrefab: {fileID: ' + str(pointer['fileID']) + ', guid: ' + pointer['guid'] + ', type: 3}\n').encode()
        key = target.relative_to(ROOT).as_posix()
        meta = Path(str(target) + '.meta')
        identity = hashlib.md5(('zjcs:home-native-prefab-reference:' + key).encode()).hexdigest()
        metadata = ('fileFormatVersion: 2\nguid: ' + identity + '\nNativeFormatImporter:\n  externalObjects: {}\n').encode()
        for path, payload in ((target, raw), (meta, metadata)):
            relative = path.relative_to(ROOT).as_posix()
            if path.exists() and path.read_bytes() != payload and sha(path.read_bytes()) != previous.get(relative):
                raise ValueError('Preserve changed native route: ' + relative)
            queued[path] = payload
            outputs[relative] = sha(payload)
        routes.append(dict(location=location, resource='Home/NativePrefabs/' + token, pointer=pointer))
    # Preflight the complete set before creating any route.
    for path, payload in queued.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != payload:
            path.write_bytes(payload)
    return routes, outputs
