"""Refresh only the already installed raw partner texture-loader JSON records."""
import json
import subprocess
from pathlib import Path

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/partner-native-battle-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-loader-records-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NativePartners/'


def refresh():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent partner loader record edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    historical = json.loads(read(HISTORY))
    assert historical['manifest'] == '884_156692'
    installed = {row['path']: row for row in historical['installed']}
    selected = {part['textureLoader']['fields']: part['textureLoader']['path']
        for fighter in historical['fighters'] for part in (fighter, *fighter['parts'])}
    schemas = CurrentSchemas()
    pending = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        locations = {row['path']: row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        for relative, original in sorted(selected.items()):
            path = PREFIX + relative
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == installed[path]['sha256'] or sha(raw.replace(b'\r\n', b'\n')) == installed[path]['sha256'], path
            location = locations[original]
            obj = apk.asset(location['bundle'], original)
            assert obj.read(check_read=False).m_Script.read().m_ClassName == 'YooAssetTextureLoader'
            current = schemas.read(obj)
            before = json.loads(raw)
            if set(before) != set(current):
                pending.append(dict(path=path, original=original, previous_fields=sorted(before), current_fields=sorted(current)))
                continue
            payload = raw if before == current else json.dumps(current, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
            key = obj.assets_file.name + ':' + str(obj.path_id)
            sources[key] = dict(source=apk.provenance(obj), original_path=original, object_sha256=sha(obj.get_raw_data()), fields=current)
            outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta), source_key=key,
                format='Existing raw YooAssetTextureLoader JSON field layout; existing metadata and resource selection retained', payload=payload))
        assert not pending, ('Review changed native loader field layout before installation', pending)
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('refresh_current_partner_loader_records.py', 'current_component_schemas.py', 'official_unity_schema.py', 'current_native_apk.py'):
        read('scripts/' + name)
    for row in outputs:
        inputs.pop(row['path'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    changed = 0
    for row in outputs:
        target = ROOT / row['path']
        assert sha(target.read_bytes()) == row['previous_sha256'], row['path']
        payload = row.pop('payload')
        if row['previous_sha256'] != row['sha256']:
            target.write_bytes(payload)
            changed += 1
        assert sha(target.read_bytes()) == row['sha256']
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, native_objects=sources, schemas=schemas.records,
        operation='Refresh only the installed raw partner texture-loader JSON selected by the historical fighter receipt. Read the complete current native fields; retain identical JSON bytes and preserve existing paths/GUIDs. Same field layout, no runtime validation. Wrapper assets, textures, atlas, skeleton and controller records retain their separate sources.')))
    print('Current partner loader records:', len(outputs), 'changed:', changed, flush=True)


if __name__ == '__main__':
    refresh()
