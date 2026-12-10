"""Retain the publisher's installed Windows SDK matching the fixed APK's exact Wwise build."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import tarfile
import zipfile

import yaml

from current_installed_output_proofs import InstalledOutputs
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_source import OfficialSource

BASE = 'unity/Assets/Official/Combat/NativeSound/Plugins/Windows/x86_64/'
SDK_ROOT = '.tools/wwise/UnityIntegration-2022.1.18.8567.3199/'
SDK = 'assets/reference/battle-animation/wwise-windows-integration-source-manifest.json'
HISTORY = 'assets/reference/battle-animation/windows-sound-runtime-source-manifest.json'
EVIDENCE = 'assets/reference/battle-animation/native-sound-sources-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-wwise-windows-sdk-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(work, source)
    sdk, _ = installed.owner(SDK)
    evidence, _ = installed.owner(EVIDENCE)
    version = sdk['sdk_version']
    assert version == '2022.1.18.8567' and sdk['integration_build'] == 3199
    old_library = evidence['native_library']
    with zipfile.ZipFile(source.apk) as archive:
        library = archive.read(old_library['entry'])
    assert len(library) == old_library['bytes'] and sha(library) == old_library['sha256']
    # Reuse the complete standalone decoder without importing its unrelated
    # historical audio-package entry point or another chat's audio modules.
    decoder_path = 'scripts/prepare_battle_native_sound_sources.py'
    tree = ast.parse(installed.read(decoder_path).decode('utf-8-sig'))
    decoder, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'native_version']
    namespace = dict(LIBRARY=old_library['entry'], sha=sha, io=io, re=re)
    exec(compile(ast.Module(body=[decoder], type_ignores=[]), decoder_path, 'exec'), namespace)
    current_library = namespace['native_version'](library)
    assert current_library['version'] == version
    current_library['source'] = dict(origin='fixed_apk', apk_path=source.apk.relative_to(ROOT).as_posix(),
        apk_sha256=source.apk_sha256, manifest=source.version, entry=old_library['entry'])
    manifest = sdk['official_manifest']
    raw_manifest = installed.read(manifest['path'])
    assert sha(raw_manifest) == manifest['sha256'] and len(raw_manifest) == manifest['size']
    package, = [row for row in sdk['packages'] if row['name'] == 'Unity.Windows.tar.xz']
    package_path = SDK_ROOT + 'packages/' + package['name']
    package_raw = installed.read(package_path)
    assert len(package_raw) == package['size'] and sha(package_raw) == package['sha256']
    assert hashlib.sha1(package_raw).hexdigest() == package['sha1']
    assert package['sha1'].encode() in raw_manifest.lower()
    sdk_files = {row['path']: row for row in sdk['files']}
    targets = sorted(row['path'] for row in installed.selection['remaining']
        if row['path'].startswith(BASE) and row['path'].endswith('.dll'))
    assert len(targets) == 10 and {Path(name).name for name in targets} == {
        'AkConvolutionReverb.dll', 'AkMotion.dll', 'AkSoundSeedAir.dll', 'AkSoundSeedGrain.dll',
        'Auro.dll', 'MSSpatial.dll', 'McDSP.dll', 'iZotope.dll', 'AkSoundEngine.dll'}
    archived, required = {}, {}
    for name in targets:
        relative = name.removeprefix(BASE)
        input_path = SDK_ROOT + 'Wwise/API/Runtime/Plugins/Windows/x86_64/' + relative
        member_path = input_path.removeprefix(SDK_ROOT)
        required[member_path] = input_path
    with tarfile.open(ROOT / package_path, mode='r:xz') as archive:
        for member in archive:
            key = member.name.removeprefix('./')
            if key not in required:
                continue
            assert member.isfile() and key not in archived
            payload = archive.extractfile(member).read()
            path = required[key]
            row = sdk_files[path]
            assert len(payload) == row['size'] and sha(payload) == row['sha256']
            archived[key] = sha(payload)
    assert archived.keys() == required.keys()
    outputs = []
    for name in targets:
        relative = name.removeprefix(BASE)
        input_path = SDK_ROOT + 'Wwise/API/Runtime/Plugins/Windows/x86_64/' + relative
        raw, sdk_raw = installed.read(name), installed.read(input_path)
        assert raw == sdk_raw and sha(raw) == sdk_files[input_path]['sha256']
        assert archived[input_path.removeprefix(SDK_ROOT)] == sha(raw)
        assert raw[:2] == b'MZ'
        offset, = struct.unpack_from('<I', raw, 0x3c)
        assert raw[offset:offset + 4] == b'PE\0\0'
        machine, = struct.unpack_from('<H', raw, offset + 4)
        magic, = struct.unpack_from('<H', raw, offset + 24)
        assert machine == 0x8664 and magic == 0x20b
        metadata = yaml.safe_load(installed.read(name + '.meta'))['PluginImporter']
        platforms = {next(iter(row['first'])): row['second'] for row in metadata['platformData']}
        assert not platforms['Any']['enabled']
        assert platforms['Editor']['enabled'] == int(not relative.startswith('Release/'))
        assert platforms['Standalone']['enabled'] == int(not relative.startswith('Profile/'))
        assert platforms['Editor']['settings']['CPU'] == platforms['Standalone']['settings']['CPU'] == 'x86_64'
        assert platforms['Editor']['settings']['OS'] == 'Windows'
        row = installed.historical(name, HISTORY)
        row.update(origin='publisher_windows_sdk', sdk_version=version, integration_build=sdk['integration_build'],
            sdk_input=dict(path=input_path, sha256=sha(sdk_raw)), archive_member=input_path.removeprefix(SDK_ROOT),
            machine='AMD64', binary_format='PE32+', preserved_plugin_importer=True)
        outputs.append(row)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_installed_output_proofs.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        sdk_version=version, fixed_apk_library=current_library,
        publisher_package=dict(path=package_path, sha256=sha(package_raw), sha1=package['sha1'], members=archived),
        format_changed=False,
        operation='Retain only the ten installed publisher Windows AMD64 SDK/DSP binaries. The fixed latest APK has the exact same complete native Android sound-library bytes as the historical version evidence; decode its real ARM64 version getters again and match the exact publisher SDK build. Authenticate vendor manifest/package hashes and each required DLL within the original archive; compare installed bytes, PE architecture, historical output identity and existing Profile/Release/DSP Unity importer roles. These are separately sourced Windows platform dependencies, not DLLs extracted from the APK. Preserve all bytes/GUIDs and runtime ABI adapters; game settings, banks, media and routing retain their separate current source records. No unused extraction, binary replacement or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained exact current-compatible publisher Windows SDK binaries:', len(outputs), version, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
