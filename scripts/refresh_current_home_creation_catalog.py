"""Replace the existing Home creator tables; stop before installing a changed schema."""
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import Apk
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from prepare_home_entity_creation import TABLES


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def schema(value):
    if isinstance(value, dict):
        return ('object', tuple((key, schema(child)) for key, child in sorted(value.items())))
    if isinstance(value, list):
        return ('array', frozenset(schema(child) for child in value))
    return type(value).__name__


def refresh():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    target = 'unity/Assets/Game/Resources/Home/EntityCreation/catalog.json'
    receipt = 'assets/reference/home-entity-creation-catalog-source-manifest.json'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    old = read(target)
    metadata = read(target + '.meta')
    read('official-source.json')
    read(Path(__file__).relative_to(ROOT).as_posix())
    read('scripts/prepare_home_entity_creation.py')
    payload, tables = {}, []
    with Apk.current() as apk:
        for name, (constructor, field) in TABLES.items():
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            payload[field] = constructors.table(raw, constructor)
            tables.append(dict(table=name, constructor=constructor, source=apk.provenance(obj),
                payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data())))
    paths = []
    for name, body in constructors.sources.items():
        if not body:
            continue
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.exists():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        paths.append(path)
    inputs.update(source.verify_code_files(paths))
    assert schema(json.loads(old)) == schema(payload), 'Creator table schema changed; import/runtime validation required before installation'
    raw = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    if raw != old:
        (ROOT / target).unlink()
        (ROOT / target).write_bytes(raw)
    inputs.pop(target)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, tables=tables,
        format_changed=False, outputs=[dict(path=target, sha256=sha(raw), meta_sha256=sha(metadata))],
        operation='Replace only the three already installed Home creator tables. Preserve JSON field schema, Unity metadata and loading identity. Creator implementation and native prefabs have separate source provenance.')
    (ROOT / receipt).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Updated existing Home creator catalog; changed:', raw != old, flush=True)


if __name__ == '__main__':
    refresh()
