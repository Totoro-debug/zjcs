"""Bind remaining installed home entry selectors to authenticated current tip graphs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity
from UnityPy.classes.PPtr import PPtr

RECEIPT = 'assets/reference/current-home-entry-tip-addresses-source-manifest.json'
PROOFS = ('assets/reference/current-home-tip-source-objects-source-manifest.json',
          'assets/reference/current-home-tip-graph-snapshots-source-manifest.json')
FOLDERS = ('ActivityEntry', 'FirstPayEntry', 'FunctionMenu', 'HangUpWindows')


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent selector input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def guid(path):
        return re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(path + '.meta'))[1].decode()

    snapshots = {}
    for path in PROOFS:
        proof = json.loads(read(path))
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        for row in proof['outputs']:
            name = row['path']
            if not any('/' + folder + '/' in name for folder in FOLDERS):
                continue
            raw = read(name)
            assert sha(raw) == row['sha256'] and sha(read(name + '.meta')) == row['meta_sha256']
            document = json.loads(raw)
            assert document['manifest'] == source.version
            snapshots[guid(name)] = (name, document, path)

    selected = [r for r in selection['remaining'] if any(
        r['path'].startswith('unity/Assets/Official/Home/UI/' + folder + '/TipAddresses/') for folder in FOLDERS)]
    assert len(selected) == 10
    local = {}
    for row in selected:
        path = row['path']
        raw = read(path)
        assert sha(raw) == row['sha256']
        history = []
        for origin in row['historical']:
            receipt = json.loads(read(origin['receipt']))
            assert (path, origin['sha256'], origin['manifest'], origin['pointer'], origin.get('meta_sha256')) in set(records(receipt))
            if origin['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                history.append(origin)
        assert history
        docs = documents(raw.decode('utf-8-sig'))
        assert len(docs) == 1
        fields = docs[11400000]['MonoBehaviour']
        snapshot, document, proof = snapshots[fields['sourceGraphData']['guid']]
        key = fields['originalIdentity']
        native = document['objects'][key]
        assert fields['m_Name'] == native['fields']['m_Name']
        for name in ('Type', 'Scope', 'TipDotNodeId'):
            if name in fields:
                assert fields[name] == native['fields'][name]
        local[path] = dict(fields=fields, native=native, identity=key, historical=history,
            sha256=sha(raw), meta_sha256=sha(read(path + '.meta')), snapshot=snapshot, snapshot_receipt=proof)

    by_identity = {r['identity']: path for path, r in local.items()}
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for path, row in local.items():
            native = row['native']
            obj, = [o for o in apk.objects(native['source']['bundle']) if identity(o) == row['identity']]
            assert sha(obj.get_raw_data()) == native['original_sha256']
            assert apk.provenance(obj) == native['source']
            fields = schemas.read(obj)
            assert fields == native['fields']
            typ = obj.read(check_read=False).m_Script.read().m_ClassName
            assert typ == native['type']
            script_name = {'TipDotNodeGraph': 'HomeTipDotGraphAddress', 'TipDotGraphNode': 'HomeTipDotNodeAddress'}[typ]
            script = 'unity/Assets/Game/Runtime/Official/HomeHudUI/' + script_name + '.cs'
            assert row['fields']['m_Script']['guid'] == guid(script)
            read(script)
            if typ == 'TipDotGraphNode':
                parent = PPtr(**fields['graph'], assetsfile=obj.assets_file).deref()
                target = by_identity[identity(parent)]
                assert row['fields']['graph'] == dict(fileID=11400000, guid=guid(target), type=2)
            else:
                assert typ == 'TipDotNodeGraph'
    for row in schemas.records.values():
        # Schema inputs are additionally authenticated by CurrentSchemas.
        if isinstance(row, dict) and 'path' in row and 'sha256' in row:
            assert sha(read(row['path'])) == row['sha256']
    for path in ('official-source.json', 'scripts/bind_current_home_entry_tip_addresses.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/inventory_resource_source_versions.py', 'scripts/prepare_current_partner_native.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=path, **{k: v for k, v in row.items() if k != 'fields'}) for path, row in local.items()],
        format_changed=False,
        operation='Bind only existing historical home entry tip selectors to complete current native fields and current graph snapshots. Retain names, graph and node identities, scripts, source graph bindings, local serialization and metadata. Graph dependencies and execution rules retain their separate source receipts. Same format; no additional runtime validation.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing current home entry tip selectors:', len(local), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
