"""Bind existing detail-actor prefabs whose complete current source input is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
RECEIPT = 'assets/reference/current-identical-partner-detail-prefabs-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, bundles, pending = {}, [], {}, []

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    guid_index = {}
    for path in (ROOT / 'unity/Assets/Official/Partners').rglob('*.prefab.meta'):
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', path.read_bytes())[1].decode()
        assert guid not in guid_index
        guid_index[guid] = path.with_suffix('').relative_to(ROOT).as_posix()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for index, template in enumerate(history['template_selection']):
            record = template['source']
            original = record['originalSource']
            name = original['bundle']
            guid = history['roots'][template['name']]['guid']
            guid = history['isolated_serialization_guids'].get(guid, guid)
            path = guid_index[guid]
            if apk.index.get(name) != original['bundle_hash']:
                pending.append(dict(path=path, original_root=record['originalRoot'], reason='Complete source bundle changed; compare current used hierarchy fields separately'))
                continue
            if name not in bundles:
                verified = apk.reader.read('DefaultPackage', name)
                assert sha(verified.data) == original.get('bundle_sha256', original.get('raw_sha256'))
                assert len(verified.data) == original.get('bundle_size', original.get('raw_size'))
                assert hashlib.md5(verified.data).hexdigest() == original['bundle_hash']
                bundles[name] = dict(bundle=name, hash=original['bundle_hash'], raw_sha256=sha(verified.data),
                    bytes=len(verified.data), source=dict(verified.provenance))
            native, = [obj for obj in apk.objects(name) if str(obj.path_id) == original['path_id']]
            assert native.type.name == 'GameObject' and native.peek_name() == record['name']
            assert native.assets_file.name.lower() + ':' + str(native.path_id) == record['originalRoot']
            objects = hierarchy(native)
            assert len(objects) == record['mapped_objects']
            raw, meta = read(path), read(path + '.meta')
            assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
            assert history['installed_output_sha256'][path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == guid
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                objects={pid: dict(type=obj.type.name, sha256=sha(obj.get_raw_data())) for pid, obj in objects.items()},
                historical=dict(receipt=HISTORY, template_pointer='/template_selection/' + str(index)),
                format='Complete official input/hierarchy unchanged; existing prefab projection, renderer bootstrap, local IDs/GUID and bytes retained'))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_partner_detail_prefabs.py', 'scripts/bind_current_map14_environment_prefabs.py',
            'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_bundle_reader.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert outputs
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending, bundles=bundles,
        operation='Bind only existing detail-actor prefabs with complete current official bundle MD5/SHA256/size identical to their historical conversion input. Check exact native root identities, full hierarchy object counts and installed prefab/meta hashes. Preserve original nodes/component projection, explicit renderer bootstrap, local IDs and GUIDs. Skeleton packets, textures, material contents and runtime code retain their own migration scopes. Changed source bundles are excluded. Same contents/format require no runtime validation; no unused actor prefabs are converted.')))
    print('Bound current identical existing partner detail prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
