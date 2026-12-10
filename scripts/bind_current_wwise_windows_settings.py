"""Bind the existing Windows-only Wwise settings projection to current Launch assets."""
import argparse
import json
from pathlib import Path

from UnityPy.classes import PPtr
from bind_current_pointer_adapter_catalogs import SYSTEM_FIELDS
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_manifest import read_manifest
from official_source import OfficialSource
from refresh_current_weapon_meshes import same_native_fields

BASE = 'unity/Assets/Official/Combat/NativeSound/Resources/Combat/Wwise/'
HISTORY = 'assets/reference/battle-animation/windows-sound-runtime-source-manifest.json'
SDK = 'assets/reference/battle-animation/wwise-windows-integration-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-wwise-windows-settings-source-manifest.json'
CORE = {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'}


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(work, source)
    sdk, _ = installed.owner(SDK)
    dlls, _ = installed.owner('assets/reference/battle-animation/current-wwise-windows-sdk-source-manifest.json')
    assert dlls['manifest'] == source.version and dlls['apk_sha256'] == source.apk_sha256
    assert dlls['sdk_version'] == sdk['sdk_version']
    code, _ = installed.owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    aot, _ = installed.owner((source.prepared_path / 'official-code/aot-metadata/source-manifest.json').relative_to(ROOT).as_posix())
    assert aot['manifest'] == source.version and aot['apk_sha256'] == source.apk_sha256
    assert aot['metadata']['sha256'] == code['metadata_sha256']
    assert sha(installed.read(aot['metadata']['path'])) == aot['metadata']['sha256']
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    descriptor = managed / 'AK.Wwise.Unity.API.dll'
    descriptor_row, = [row for row in aot['outputs'] if row['path'].endswith('/DummyDll/' + descriptor.name)]
    assert sha(installed.read(descriptor_row['path'])) == descriptor_row['sha256']
    assert sha(installed.read(descriptor.relative_to(ROOT).as_posix())) == descriptor_row['sha256']
    schemas = CurrentSchemas(managed)
    locations = read_manifest(source.manifest_bytes('Launch'))['bundles']
    location, = [row for row in locations if row['name'] == 'launch_assets_launch_prefabs_wwiseglobal.bundle']
    names = ('AkWwiseInitializationSettings', 'Windows')
    outputs = [installed.historical(BASE + name + '.asset', HISTORY) for name in names]
    sdk_files = {row['path']: row for row in sdk['files']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        verified = apk.reader.read('Launch', location['name'])
        bundle = apk.env.load_file(apk.decode(verified.data), name=location['name'])
        native = {}
        for asset in bundle.files.values():
            if not hasattr(asset, 'objects'):
                continue
            apk.cabs[asset.name.lower()] = dict(bundle=location['name'], hash=location['hash'], **verified.provenance)
            for obj in asset.objects.values():
                if obj.type.name == 'MonoBehaviour' and obj.peek_name() in names:
                    assert obj.peek_name() not in native
                    native[obj.peek_name()] = obj
        assert set(native) == set(names)
        fields = {name: schemas.read(obj) for name, obj in native.items()}
        global_fields = fields['AkWwiseInitializationSettings']
        platforms = global_fields['PlatformSettingsNameList']
        assert platforms.count('Windows') == 1 and len(platforms) == len(global_fields['PlatformSettingsList'])
        selected = PPtr(**global_fields['PlatformSettingsList'][platforms.index('Windows')],
            assetsfile=native['AkWwiseInitializationSettings'].assets_file).deref()
        assert selected.path_id == native['Windows'].path_id and selected.assets_file == native['Windows'].assets_file

        def compare(value, local, path=()):
            if isinstance(value, dict):
                assert isinstance(local, dict) and set(value) == set(local), path
                for key, child in value.items():
                    compare(child, local[key], path + (key,))
            elif isinstance(value, list):
                assert isinstance(local, list) and len(value) == len(local), path
                for index, child in enumerate(value):
                    compare(child, local[index], path + (index,))
            elif isinstance(value, str) and value == '' and local is None:
                return  # Unity's historical empty YAML scalar represents an empty string.
            else:
                same_native_fields(value, local, path)

        for row, name in zip(outputs, names):
            obj, values = native[name], fields[name]
            body = installed.body(row['path'])
            script_name = 'AkWwiseInitializationSettings' if name == names[0] else 'AkWindowsSettings'
            script = obj.read(check_read=False).m_Script.read()
            assert script.m_ClassName == script_name and script.m_AssemblyName == 'AK.Wwise.Unity.API'
            relative = 'Handwritten/' + ('Common/' if name == names[0] else 'Windows/') + script_name + '.cs'
            script_path = 'unity/Assets/Game/Runtime/Official/Wwise/API/Runtime/' + relative
            sdk_path = '.tools/wwise/UnityIntegration-2022.1.18.8567.3199/Wwise/API/Runtime/' + relative
            assert sha(installed.read(sdk_path)) == sdk_files[sdk_path]['sha256']
            assert installed.read(script_path) == installed.read(sdk_path)
            assert body['m_Script'] == installed.reference(script_path, 11500000, 3)
            assert body['m_GameObject'] == dict(fileID=0) and not values['m_GameObject']['m_PathID']
            assert body['m_Enabled'] == values['m_Enabled'] and body['m_Name'] == values['m_Name']
            assert set(body) - SYSTEM_FIELDS == set(values) - CORE
            expected = {key: value for key, value in values.items() if key not in CORE}
            if name == names[0]:
                expected['PlatformSettingsNameList'] = ['Windows']
                expected['PlatformSettingsList'] = [installed.reference(BASE + 'Windows.asset', 11400000)]
            compare(expected, {key: body[key] for key in expected})
            row.update(source=dict(apk.provenance(obj), package='Launch'), object_sha256=sha(obj.get_raw_data()),
                complete_native_fields=values, native_type=script_name, preserved_windows_only_projection=name == names[0],
                runtime_script=dict(path=script_path, sha256=installed.inputs[script_path], sdk_input=sdk_path))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_installed_output_proofs.py', 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        sdk_version=sdk['sdk_version'], format_changed=False,
        operation='Bind only the installed global and Windows Wwise settings. Read the fixed current Launch WwiseGlobal bundle and decode every field with APK-metadata-authenticated AOT type descriptors; those descriptors are serialization inputs only. Resolve its actual Windows platform pointer. Compare all settings, nested arrays, names and float32 values with the existing projection, preserving the Windows-only platform list and existing SDK script GUIDs. Empty YAML scalars represent native empty strings. Retain identical bytes, importer metadata, user/advanced/comms defaults and publisher SDK scripts. No extra platform assets, conversion or same-format runtime validation; runtime routing and saved user volume settings remain separate.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound complete current Launch Wwise Windows settings:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
