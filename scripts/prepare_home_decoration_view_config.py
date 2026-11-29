"""Bind the original decoration camera config after checking every source field."""
import hashlib
import json
from pathlib import Path
import re
import struct

from current_component_records import ComponentRecords
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_home_auto_increase_runtime import metadata, sha


def equivalent(original, native):
    if isinstance(original, dict):
        return isinstance(native, dict) and original.keys() == native.keys() and all(equivalent(value, native[key]) for key, value in original.items())
    if isinstance(original, list):
        return isinstance(native, list) and len(original) == len(native) and all(equivalent(a, b) for a, b in zip(original, native))
    if isinstance(original, float):
        return isinstance(native, (int, float)) and struct.pack('<f', original) == struct.pack('<f', native)
    return original == native


def build():
    source = OfficialSource()
    inputs = source.verify_code_files([source.prepared_path / 'official-code/client-source/HomeViewControlConfig.cs'])
    cache = source.prepared_path / 'native-conversion'
    index = cache / 'component-fields-all/source-manifest.json'
    records = ComponentRecords(index)
    rows = list(records.selected(lambda name: name == 'HomeViewControlConfig'))
    if len(rows) != 1 or records.metadata['manifest'] != source.version:
        raise ValueError('Select one complete current decoration view config')
    row, = rows
    bundle = 'defaultpackage_assets_scriptableconfig_modules_home.bundle'
    address = 'Assets/ScriptableConfig/Modules/Home/HomeViewControlConfig.asset'
    if row['bundle'] != bundle or row['source_manifest'] != source.version or row['managed_references']:
        raise ValueError('Decoration view config field identity changed')
    fields_path = cache / 'component-fields-all' / row['fields']
    if sha(fields_path) != row['sha256']:
        raise ValueError('Decoration view config fields changed')
    fields = json.loads(fields_path.read_bytes())
    with Apk.current() as apk:
        if apk.version != source.version:
            raise ValueError('Decoration view config APK differs from the selected source')
        objects = [pointer.deref() for name, pointer in apk.container(bundle) if name == address]
        obj, = objects
        if str(obj.path_id) != row['path_id'] or hashlib.sha256(obj.get_raw_data()).hexdigest() != row['raw_sha256']:
            raise ValueError('Decoration view config is not the original serialized object')
    relative = 'ExportedProject/' + address
    native = cache / 'native-export' / relative
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint = json.loads(checkpoint_path.read_bytes())
    expected, = [item['sha256'] for item in checkpoint['outputs'] if item['path'] == relative]
    if checkpoint['manifest'] != source.version or sha(native) != expected:
        raise ValueError('Original decoration view config export changed')
    text = native.read_text('utf-8-sig').replace('\r\n', '\n')
    document, = documents(text).values()
    native_fields = document['MonoBehaviour']
    metadata_fields = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
                       'm_EditorHideFlags', 'm_EditorClassIdentifier'}
    if native_fields.keys() - fields.keys() - metadata_fields:
        raise ValueError('Exported decoration view config has unverified fields')
    for key, value in fields.items():
        if key not in ('m_GameObject', 'm_Script') and not equivalent(value, native_fields[key]):
            raise ValueError('Exported decoration view config field differs from original: ' + key)
    pointers = re.findall(r'\{fileID: ([^}]+)\}', text)
    if len([pointer for pointer in pointers if ',' in pointer]) != 1:
        raise ValueError('Review decoration view config external dependencies')
    for pointer in pointers:
        if ',' not in pointer and int(pointer) != 0:
            raise ValueError('Review decoration view config object dependency')
    script = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecorationUI/HomeViewControlConfig.cs'
    script_meta = Path(str(script) + '.meta')
    guid, = re.findall(r'^guid: ([0-9a-f]{32})$', script_meta.read_text('utf8'), re.M)
    text, count = re.subn(r'  m_Script: \{[^\n]+\}',
                         '  m_Script: {fileID: 11500000, guid: ' + guid + ', type: 3}', text)
    if count != 1:
        raise ValueError('Review decoration view config script binding')
    destination = ROOT / 'unity/Assets/Game/Resources/Home/Decoration/HomeViewControlConfig.asset'
    receipt = ROOT / 'assets/reference/home-decoration-view-config-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    raw = text.encode('utf8')
    if destination.exists() and destination.read_bytes() != raw and previous.get('outputs', {}).get(destination.relative_to(ROOT).as_posix()) != sha(destination):
        raise ValueError('Preserve changed local decoration view config')
    for path in (Path(__file__), ROOT / 'scripts/current_component_records.py',
                 ROOT / 'scripts/prepare_current_partner_native.py', ROOT / 'scripts/prepare_home_auto_increase_runtime.py',
                 index, fields_path, checkpoint_path, native, script, script_meta):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    destination.parent.mkdir(exist_ok=True)
    folder_meta = metadata(destination.parent, folder=True)
    destination.write_bytes(raw)
    target_meta = Path(str(destination) + '.meta')
    if not target_meta.exists():
        key = hashlib.md5(b'zjcs:current-home-decoration-view-config').hexdigest()
        target_meta.write_text('fileFormatVersion: 2\nguid: ' + key +
            '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n', 'utf8', newline='\n')
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        original_object=dict(bundle=bundle, address=address, cab=row['cab'], path_id=row['path_id'], raw_sha256=row['raw_sha256']),
        outputs={path.relative_to(ROOT).as_posix(): sha(path) for path in (destination, target_meta, folder_meta)},
        adaptation='Every original field and dictionary entry checked, including float32 round trips; only the local script reference is rebound.',
        scope='Original decoration camera config; host panel integration and rendered flow pending.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_VIEW_CONFIG_BOUND: all original config fields verified', flush=True)


if __name__ == '__main__':
    build()
