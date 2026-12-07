"""Bind the installed home cloud subtree to its current native graph."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_map14_environment_prefabs import hierarchy, pointers
from compare_native_pointer_indices import compare
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader

HISTORY = 'assets/reference/home-backdrop-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/BackdropNative/BackCloud.prefab'


def restore_managed(previous, current, schemas, old_external, new_external):
    fields = schemas.read(current)
    script = current.read(check_read=False).m_Script.read()
    name = (script.m_Namespace + '.' if script.m_Namespace else '') + script.m_ClassName
    tree = schemas.tree(script.m_AssemblyName, name)
    assert not any(node['type'] == 'ReferencedObject' for node in schemas.cache[script.m_AssemblyName + ':' + name])
    expected = deepcopy(fields)
    replacements, changes = {}, []
    for field, pointer in pointers(expected):
        new_id, path_id = pointer['m_FileID'], pointer['m_PathID']
        if not new_id:
            continue
        cab = new_external[new_id - 1]
        old_ids = [i + 1 for i, old_cab in enumerate(old_external) if old_cab.lower() == cab.lower()]
        old_id, = old_ids
        pointer['m_FileID'] = old_id
        if old_id == new_id:
            continue
        after, before = struct.pack('<iq', new_id, path_id), struct.pack('<iq', old_id, path_id)
        assert after not in replacements or replacements[after] == before
        replacements[after] = before
        changes.append(dict(field=field, historical_file_id=old_id, current_file_id=new_id,
                            path_id=str(path_id), cab=cab))
    current_raw = current.get_raw_data()
    restored = re.sub(b'|'.join(re.escape(key) for key in replacements),
                      lambda match: replacements[match[0]], current_raw) if replacements else current_raw
    assert restored == previous.get_raw_data(), 'Managed bytes differ beyond typed reference indices'
    decoded = TypeTreeHelper.read_typetree(tree, EndianBinaryReader(restored, endian=current.reader.endian),
                                          as_dict=True, assetsfile=current.assets_file,
                                          byte_size=len(restored), check_read=True)
    assert decoded == expected, 'Reference normalization changed managed fields'
    return fields, decoded, dict(historical_sha256=sha(restored), current_sha256=sha(current_raw), changes=changes,
                                 assembly=script.m_AssemblyName, type=name)


def generate(old_bundle):
    assert old_bundle.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    selection, = [r for r in history['recovery']['prefabs'] if r['name'] == 'Back_Cloud']
    original_source = selection['originalSource']
    assert original_source['manifest'] == history['manifest'] and not selection['pendingBindings']
    old_raw = old_bundle.read_bytes()
    assert sha(old_raw) == original_source['raw_sha256'] and len(old_raw) == original_source['raw_size']
    assert hashlib.md5(old_raw).hexdigest() == original_source['bundle_hash']
    old_env = UnityPy.load(Apk.decode(old_raw))
    old_root, = [o for o in old_env.objects if str(o.path_id) == original_source['path_id']]
    assert selection['originalRoot'].lower() == old_root.assets_file.name.lower() + ':' + str(old_root.path_id)
    payload, meta = read(TARGET), read(TARGET + '.meta')
    for path, raw in ((TARGET, payload), (TARGET + '.meta', meta)):
        assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current, = [o for o in apk.objects(original_source['bundle']) if str(o.path_id) == original_source['path_id']]
        assert old_root.assets_file.name.lower() == current.assets_file.name.lower()
        old, new = hierarchy(old_root), hierarchy(current)
        assert old.keys() == new.keys() and len(old) == selection['mapped_objects']
        old_external = [x.path for x in old_root.assets_file.externals]
        new_external = [x.path for x in current.assets_file.externals]
        objects, references = {}, []
        for pid, obj in new.items():
            previous = old[pid]
            assert previous.type == obj.type
            normalization = None
            if obj.type.name == 'MonoBehaviour':
                fields, prior_fields, normalization = restore_managed(previous, obj, schemas, old_external, new_external)
            else:
                if previous.get_raw_data() != obj.get_raw_data():
                    normalization = compare(previous, obj)
                fields = obj.read_typetree(check_read=True)
                prior_fields = previous.read_typetree(check_read=True)
            prior_refs, current_refs = dict(pointers(prior_fields)), dict(pointers(fields))
            assert prior_refs.keys() == current_refs.keys()
            for field, pointer in current_refs.items():
                prior = prior_refs[field]
                assert prior['m_PathID'] == pointer['m_PathID'] and bool(prior['m_FileID']) == bool(pointer['m_FileID'])
                if pointer['m_FileID']:
                    cab = new_external[pointer['m_FileID'] - 1]
                    assert old_external[prior['m_FileID'] - 1].lower() == cab.lower(), (pid, field)
                else:
                    cab = current.assets_file.name
                references.append(dict(owner=pid, field=field, historical_pointer=prior, pointer=pointer, cab=cab))
            objects[pid] = dict(type=obj.type.name, sha256=sha(obj.get_raw_data()), normalization=normalization)
        output = dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                      source=apk.provenance(current), historical_source=original_source,
                      historical_url='https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + original_source['bundle_hash'] + '.bundle',
                      historical_raw_sha256=sha(old_raw), objects=objects, references=references,
                      historical_external_table=old_external, current_external_table=new_external, format_change=False)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/bind_current_map14_environment_prefabs.py', 'scripts/compare_native_pointer_indices.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    return dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=[output],
                generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                operation='Bind the existing cloud subtree to current native objects after restoring typed external pointer indices and checking every actual reference. Preserve the installed prefab and GUID; external resources retain separate source records.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--historical-bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert args.output.resolve().is_relative_to((ROOT / 'output/validation').resolve()) and not args.output.exists()
    args.output.write_bytes(encode(generate(args.historical_bundle)))
    print('Bound installed home cloud prefab:', args.output)
