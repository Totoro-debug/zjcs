"""Refresh existing NPC assistance rows from the selected current official tables."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors

CATALOG = 'unity/Assets/Game/Resources/DailyChallenges/npc-assistance-rules.json'
MANIFEST = 'unity/Assets/Game/Resources/DailyChallenges/npc-assistance-rules-source-manifest.json'
RECEIPT = 'assets/reference/current-npc-assistance-rules-source-manifest.json'
DATA = '.tools/source-packages/current/official-data/tables.json'
KEYS = {'conditions': ('ClassId',), 'npc': ('Id',), 'npc_level_detail': ('ClassId', 'Rank', 'MinLevel'),
        'npc_profession_detail': ('ClassId',), 'player_robot_invite': ('PlayType',), 'skill': ('ClassId',)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def same_format(old, new):
    if isinstance(old, dict):
        return isinstance(new, dict) and old.keys() == new.keys() and all(same_format(old[k], new[k]) for k in old)
    if isinstance(old, list):
        return isinstance(new, list) and all(same_format(a, b) for a, b in zip(old, new))
    if isinstance(old, bool) or isinstance(new, bool):
        return type(old) is type(new)
    return type(old) is type(new) or (isinstance(old, (int, float)) and isinstance(new, (int, float)))


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-npc-assistance-rules-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    raw, manifest_raw = read(CATALOG), read(MANIFEST)
    for path in (CATALOG, MANIFEST):
        read(path + '.meta')
    old, manifest = json.loads(raw), json.loads(manifest_raw)
    assert old['manifest'] == manifest['manifest'] == '871_156598'
    assert manifest['output_sha256'] == sha(raw.replace(b'\r\n', b'\n'))
    assert set(old) == {'manifest', *KEYS}
    source = OfficialSource()
    assert source.version == '911_156995'
    cached = json.loads(read(DATA))
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    table_sources, tables = {}, {}
    with Apk.current() as apk:
        for name in KEYS:
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            path = '.tools/source-packages/current/official-data/' + name + '.g.bytes'
            assert read(path) == data
            decoded = json.loads(json.dumps(constructors.table(data, mapping[name]), ensure_ascii=False))
            assert decoded == cached[name], ('Current cached table differs from native decoding', name)
            tables[name] = decoded
            table_sources[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                                       payload_sha256=sha(data), constructor=mapping[name])
    for name, value in constructors.sources.items():
        if not value:
            continue
        paths = [(source.prepared_path / 'official-code' / directory / (name + '.cs')).relative_to(ROOT).as_posix()
                 for directory in ('common-source/Common', 'common-source/Common.LubanGen')]
        found = [path for path in paths if (ROOT / path).is_file()]
        assert found
        for path in found:
            read(path)
    for path in ('official-source.json', (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix(),
                 'scripts/refresh_current_npc_assistance_rules.py', 'scripts/official_apk.py', 'scripts/official_tables.py'):
        read(path)
    updated, changes = {'manifest': source.version}, {}
    for name, keys in KEYS.items():
        current = {tuple(row[key] for key in keys): row for row in tables[name]}
        assert len(current) == len(tables[name])
        identities = [tuple(row[key] for key in keys) for row in old[name]]
        assert len(identities) == len(set(identities))
        selected = [current[identity] for identity in identities]
        assert all(same_format(before, after) for before, after in zip(old[name], selected)), name
        changes[name] = [list(identity) for identity, before, after in zip(identities, old[name], selected) if before != after]
        updated[name] = selected
    payload = (json.dumps(updated, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    manifest.update(manifest=source.version, output_sha256=sha(payload))
    manifest_payload = (json.dumps(manifest, separators=(',', ':')) + '\n').encode()
    outputs = []
    for path, before, after in ((CATALOG, raw, payload), (MANIFEST, manifest_raw, manifest_payload)):
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(after)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=inputs[path + '.meta']))
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        tables=table_sources, outputs=outputs, changed_identities=changes, format_changed=False,
        operation='Replace only existing NPC assistance table identities with current official rows. Preserve row order, JSON field structure and Unity metadata; synchronize the runtime source version and hash.')
    (folder / 'plan.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged current NPC assistance changes:', {key: len(value) for key, value in changes.items()})


def install(work):
    folder = work.resolve() / 'current-npc-assistance-rules-stage'
    proof = json.loads((folder / 'plan.json').read_bytes())
    assert proof['manifest'] == '911_156995' and not proof['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((folder / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed current existing NPC assistance rules')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
