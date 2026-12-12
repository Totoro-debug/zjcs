"""Refresh only installed Home/Bag tip catalogs from current tables and graph proofs."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml
from official_apk import Apk
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from inventory_resource_source_versions import records


CATALOGS = {
    'HomeTipDots': 'assets/reference/home-tip-dot-catalog-source-manifest.json',
    'BagTipDots': 'assets/reference/bag-tip-dot-bindings-source-manifest.json',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    source = OfficialSource()
    inputs, plans = {}, []
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(name):
        assert name not in dirty, ('Concurrent modification', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    read('official-source.json')
    read(Path(__file__).relative_to(ROOT).as_posix())
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    tables, configuration = {}, {}
    with Apk.current() as apk:
        for name in ('tip_dot', 'game_settings'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            configuration[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=mapping[name])
    code = source.prepared_path / 'official-code'
    code_paths = []
    for name in constructors.sources:
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.exists():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        if path.exists():
            code_paths.append(path)
        elif name not in ('Vector2', 'Vector3', 'Pos2d'):
            raise ValueError('Missing current table constructor: ' + name)
    code_inputs = source.verify_code_files(code_paths)
    inputs.update(code_inputs)
    tip_rows = {row['GraphName']: row for row in tables['tip_dot']}
    graph_targets = set()
    for folder, receipt_name in CATALOGS.items():
        previous = json.loads(read(receipt_name))
        graph_targets.update(entry['GraphFile'] for entry in previous['entries']) if folder == 'HomeTipDots' else graph_targets.add(previous['graph']['installed'])

    # Only exact installed output records count as graph proof, never captured inputs.
    proofs = {}
    for path in sorted((ROOT / 'assets/reference').rglob('*.json')):
        name = path.relative_to(ROOT).as_posix()
        if name in dirty or name in CATALOGS.values():
            continue
        raw = path.read_bytes()
        if not any(target.encode('utf8') in raw for target in graph_targets):
            continue
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeError):
            continue
        for target, digest, version, pointer, meta in records(document):
            if version == source.version:
                proofs.setdefault(target, []).append(dict(receipt=name, receipt_sha256=sha(raw),
                    sha256=digest, pointer=pointer, meta_sha256=meta))

    for folder, receipt_name in CATALOGS.items():
        name = 'unity/Assets/Game/Resources/Home/' + folder + '/Assets.asset'
        raw, metadata = read(name), read(name + '.meta')
        previous = json.loads(read(receipt_name))
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        entries = previous['entries'] if folder == 'HomeTipDots' else [dict(
            GraphFile=previous['graph']['installed'], GraphGuid=previous['graph']['resource']['guid'])]
        actual_entries = data['entries'] if folder == 'HomeTipDots' else [data]
        assert len(entries) == len(actual_entries)
        dependencies = []
        after = raw.decode('utf8')
        for entry, installed in zip(entries, actual_entries):
            graph = entry['GraphFile']
            graph_raw, graph_meta = read(graph), read(graph + '.meta')
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', graph_meta)[1].decode()
            assert guid == entry['GraphGuid'] == installed['Graph']['guid']
            assert installed['Graph']['fileID'] == 11400000
            graph_data = yaml.load(graph_raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
            row = tip_rows[graph_data['m_Name']]
            assert (installed['GraphType'], installed['GraphScope']) == (graph_data['Type'], graph_data['Scope'])
            for key in ('GraphName', 'GraphPath'):
                assert installed[key] == row[key], ('Review changed graph routing', name, key)
            proof = next(p for p in proofs[graph] if p['sha256'] == sha(graph_raw))
            assert sha(read(proof['receipt'])) == proof['receipt_sha256']
            if proof['meta_sha256']:
                assert sha(graph_meta) == proof['meta_sha256']
            dependencies.append(dict(path=graph, sha256=sha(graph_raw), meta_sha256=sha(graph_meta), proof=proof, configuration=row))
        if folder == 'BagTipDots':
            for key in ('EquipTypes', 'ShowCanUseRedDotItemTypes', 'NewDayRefreshRedDotItemType'):
                value = b''.join(struct.pack('<i', v) for v in tables['game_settings'][key]).hex()
                after, count = re.subn(r'(?m)^(  ' + key + r': )[^\r\n]*', lambda m: m[1] + value, after)
                assert count == 1
        plans.append((name, raw, after.encode('utf8'), receipt_name, dict(
            manifest=source.version, apk_sha256=source.apk_sha256, configuration=configuration,
            entries=entries if folder == 'HomeTipDots' else None,
            graph=dict(installed=entries[0]['GraphFile'], resource=dict(guid=entries[0]['GraphGuid'])) if folder == 'BagTipDots' else None,
            dependencies=dependencies, format_changed=False,
            operation='Refresh existing local graph catalog bindings and Bag setting arrays only. Exact graph payloads have current output proofs; preserve layout, references, GUID and importer. Runtime code is outside this resource binding.')))

    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for name, before, after, receipt_name, receipt in plans:
        # Remove the retired receipt/payload before installing the prepared current data.
        (ROOT / receipt_name).unlink()
        if after != before:
            (ROOT / name).unlink()
            (ROOT / name).write_bytes(after)
        receipt['inputs'] = {k: v for k, v in inputs.items() if k not in CATALOGS.values()}
        receipt['outputs'] = [dict(path=name, sha256=sha(after), meta_sha256=sha((ROOT / (name + '.meta')).read_bytes()))]
        (ROOT / receipt_name).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
        print('Bound current catalog:', name, 'content changed:', before != after, flush=True)


if __name__ == '__main__':
    bind()
