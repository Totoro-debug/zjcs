"""Retain existing minimap ground/region prefabs from identical current native inputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/official-map/current-identical-minimap-region-prefabs-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, bundles, pending = {}, [], {}, []

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (11, 12, 13, 14, 16):
            history_path = f'assets/reference/official-map/map{map_id}-current-minimap-regions-source-manifest.json'
            history = json.loads(read(history_path))
            prefix = f'unity/Assets/Official/World/Map/{map_id}/NativeMiniMapCurrent/'
            selection = [(prefix + f'Resources/Map{map_id}/Native/mini-map-ground.prefab', history['root_source'])]
            selection.extend((prefix + 'Regions/' + row['name'] + '.prefab', row) for row in history['original_region_sources'])
            for path, record in selection:
                previous = record['originalSource']
                name = previous['bundle']
                if apk.index.get(name) != previous['bundle_hash']:
                    pending.append(dict(path=path, reason='Complete native input changed; migrate current hierarchy separately'))
                    continue
                if name not in bundles:
                    verified = apk.reader.read('DefaultPackage', name)
                    assert sha(verified.data) == previous.get('bundle_sha256', previous.get('raw_sha256'))
                    assert len(verified.data) == previous.get('bundle_size', previous.get('raw_size'))
                    assert hashlib.md5(verified.data).hexdigest() == previous['bundle_hash']
                    bundles[name] = dict(bundle=name, hash=previous['bundle_hash'], raw_sha256=sha(verified.data),
                        bytes=len(verified.data), source=dict(verified.provenance))
                else:
                    assert bundles[name]['raw_sha256'] == previous.get('bundle_sha256', previous.get('raw_sha256'))
                native, = [obj for obj in apk.objects(name) if str(obj.path_id) == previous['path_id']]
                assert native.type.name == 'GameObject' and native.peek_name() == record['name']
                assert native.assets_file.name.lower() + ':' + str(native.path_id) == record['originalRoot']
                objects = hierarchy(native)
                assert len(objects) == record['mapped_objects'], path
                managed = []
                for pid, obj in objects.items():
                    if obj.type.name == 'MonoBehaviour':
                        fields = schemas.read(obj)
                        managed.append(dict(path_id=pid, object_sha256=sha(obj.get_raw_data()),
                            fields_sha256=sha(encode(fields)), fields=list(fields)))
                    else:
                        obj.read_typetree(check_read=True)
                raw, meta = read(path), read(path + '.meta')
                assert history['outputs'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
                assert history['outputs'][path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                    map_class_id=map_id, source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                    objects={pid: dict(type=obj.type.name, sha256=sha(obj.get_raw_data())) for pid, obj in objects.items()},
                    current_managed_fields=managed, historical=dict(receipt=history_path,
                        source_pointer='/root_source' if record is history['root_source'] else '/original_region_sources/' + str(history['original_region_sources'].index(record))),
                    format='Identical complete official input bundle, native hierarchy and serialized field bytes; existing detached-root adaptation, GUIDs, local IDs and prefab bytes retained'))
                inputs.pop(path)
            print('Bound identical minimap prefab input:', map_id, 'selected:', len(selection), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_minimap_region_prefabs.py', 'scripts/bind_current_map14_environment_prefabs.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/official_bundle_reader.py'):
        read(path)
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    assert outputs
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending, bundles=bundles, schemas=schemas.records,
        operation='Bind only existing minimap ground/region prefabs selected by their historical actual native root identities. Authenticate complete current bundle bytes against historical MD5/SHA256/size, every current hierarchy object/count and current complete builtin/managed field decoding, then authenticate installed prefab/meta hashes. Identical resource inputs retain existing prefab bytes, local GUIDs/IDs and root-detachment adaptations. Native dependency contents and runtime helper code retain their own migration scopes. Same contents/format require no runtime validation; no unused region prefabs or resources are converted.')))
    print('Bound existing current identical minimap prefabs:', len(outputs), 'pending:', len(pending),
        'maps:', dict(Counter(row['map_class_id'] for row in outputs)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
