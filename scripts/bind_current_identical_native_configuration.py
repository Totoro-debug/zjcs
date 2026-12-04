"""Bind an existing manifest/configuration JSON to an identical current native object."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work, target, bundle, receipt, field='configuration', native_name=None):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert target.startswith('unity/Assets/') and target.endswith('.json') and '..' not in Path(target).parts
    assert receipt.startswith('assets/reference/') and receipt.endswith('.json') and '..' not in Path(receipt).parts
    assert not (ROOT / receipt).exists()
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert target in tracked and target + '.meta' in tracked
    assert target not in dirty and target + '.meta' not in dirty
    raw = (ROOT / target).read_bytes()
    old = json.loads(raw)
    source = OfficialSource()
    assert field.isidentifier() and field != 'manifest'
    assert set(old) == {'manifest', field} and old['manifest'] != source.version
    assert isinstance(old[field], dict) and old[field]
    object_name = native_name or old[field].get('m_Name')
    assert isinstance(object_name, str) and object_name
    if native_name is None:
        assert field == 'configuration', 'Selected native fields require an explicit object name'
    code_path = source.prepared_path / 'code-manifest.json'
    code = json.loads(code_path.read_bytes())
    assert code['manifest'] == source.version
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    inputs = {code_path.relative_to(ROOT).as_posix(): sha(code_path.read_bytes())}
    for name, row in code['assemblies'].items():
        path = managed / name
        assert sha(path.read_bytes()) == row['decoded_sha256'], name
        inputs[path.relative_to(ROOT).as_posix()] = row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        obj, = [obj for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour'
            and obj.read(check_read=False).m_Name == object_name]
        fields = schemas.read(obj)
        selected = {key: fields[key] for key in old[field]} if native_name is not None else fields
        canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
        if canonical(selected) != canonical(old[field]):
            (work / 'different-current-configuration.json').write_bytes((json.dumps(fields, ensure_ascii=False, indent=2) + '\n').encode())
            raise ValueError('Current native fields differ; migrate this configuration separately')
        native = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
            script=apk.provenance(obj.read(check_read=False).m_Script.deref()))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert raw.count(old['manifest'].encode()) == 1
    payload = raw.replace(old['manifest'].encode(), source.version.encode())
    assert json.loads(payload) == {'manifest': source.version, field: selected}
    meta = (ROOT / (target + '.meta')).read_bytes()
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / target).read_bytes() == raw
    backup = work / 'configuration-preimage.json'
    assert not backup.exists()
    backup.write_bytes(raw)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        native_configuration=native, schemas=schemas.records,
        selection=dict(json_field=field, native_name=object_name,
            native_fields=list(old[field]) if native_name is not None else 'Complete native object'),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        outputs=[dict(path=target, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta))],
        operation='Read the unique current native configuration with authenticated current managed field schemas, and require complete typed JSON value equality with the installed configuration. An explicit native object name can select only the fields already present in the installed configuration; no fields are added or dropped. Update only the source marker, preserving configuration bytes, formatting, selection, Unity GUID and importer. Different configurations are staged for separate migration. No unused resources or runtime code converted; identical format requires no runtime validation.')
    (ROOT / target).write_bytes(payload)
    (ROOT / receipt).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound complete identical current configuration:', target, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--path', required=True)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--field', default='configuration')
    parser.add_argument('--native-name')
    args = parser.parse_args()
    bind(args.work, args.path, args.bundle, args.receipt, args.field, args.native_name)
