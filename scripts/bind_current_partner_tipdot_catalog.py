"""Bind only existing partner tip definitions and graphs to the current source."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import documents

TARGET = 'unity/Assets/Game/Resources/Partners/OfficialPartnerTipDotAssetCatalog.asset'
HISTORY = 'assets/reference/partner-tipdot-catalog-source-manifest.json'
GRAPHS = 'assets/reference/current-partner-tipdot-graphs-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-tipdot-catalog-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert history['manifest'] == '884_156692' and history['outputs'][TARGET] == sha(raw)
    assert history['outputs'][TARGET + '.meta'] == sha(meta)
    catalog = documents(raw.decode('utf-8-sig'))[11400000]['MonoBehaviour']
    assert {key for key in catalog if not key.startswith('m_')} == {'definitions'}
    script = 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerTipDotAssetCatalog.cs'
    read(script)
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == catalog['m_Script']['guid']
    existing = catalog['definitions']
    names = [row['GraphName'] for row in existing]
    assert len(names) == len(set(names)) == history['rows']
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    decompilation = json.loads(read((source.prepared_path / 'client-decompilation-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == decompilation['manifest'] == source.version
    assert code['apk_sha256'] == decompilation['apk_sha256'] == source.apk_sha256
    for name in ('Console.dll', 'Luban.dll'):
        record = code['assemblies'][name]
        assert record['decoded_sha256'] == decompilation['assemblies'][name]['decoded_sha256']
        assert sha(read((source.prepared_path / 'native-conversion/inputs/Managed' / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    constructors = Constructors(source.prepared_path / 'official-code')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        obj, = [obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle')
                if obj.type.name == 'TextAsset' and obj.peek_name() in ('tip_dot.g', 'tip_dot.g.bytes')]
        payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        current = constructors.table(payload, 'TbTipDotInfo')
        assert len(current) == len({row['GraphName'] for row in current})
        selected = [row for row in current if row['GraphName'] in names]
        fields = [{key: value for key, value in row.items() if key != 'Graph'} for row in existing]
        assert selected == fields, 'Existing definition fields or relative table order changed; review replacement'
        table = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                     payload_sha256=sha(payload), constructor='TbTipDotInfo', selected_rows=selected)
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    project, = [project for project in decompilation['projects'] if project['assembly'] == 'Console.dll']
    expected = {entry['path']: entry for entry in project['files']}
    for name, text in constructors.sources.items():
        path = (constructors.source_root / (name + '.cs')).relative_to(ROOT).as_posix()
        content = read(path)
        assert sha(content) == expected[path]['sha256'] and len(content) == expected[path]['bytes']
        assert content.decode('utf-8-sig').replace('\r\n', '\n') == text
    graphs = json.loads(read(GRAPHS))
    assert graphs['manifest'] == source.version and graphs['apk_sha256'] == source.apk_sha256
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())
    graph_outputs = {row['path']: (i, row) for i, row in enumerate(graphs['outputs'])}
    bindings = []
    for row in existing:
        ref = row['Graph']
        if ref == {'fileID': 0}:
            continue
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID'] == 11400000 and ref['type'] == 2
        path, = lookup[ref['guid']]
        index, proof = graph_outputs[path]
        data, metadata = read(path), read(path + '.meta')
        assert sha(data) == proof['sha256'] and sha(metadata) == proof['meta_sha256']
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
        assert documents(data.decode('utf-8-sig'))[11400000]['MonoBehaviour']['m_Name'] == row['GraphName']
        assert (path, proof['sha256'], source.version, '/outputs/' + str(index), proof['meta_sha256']) in set(records(graphs))
        bindings.append(dict(name=row['GraphName'], path=path, sha256=sha(data), meta_sha256=sha(metadata),
                             proof=dict(receipt=GRAPHS, pointer='/outputs/' + str(index))))
    assert [row['name'] for row in bindings] == history['bound_graphs']
    for name in ('official-source.json', 'scripts/official_tables.py', 'scripts/official_metadata.py',
                 'scripts/official_apk.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, installed=True,
        inputs=inputs, table=table, graph_bindings=bindings,
        outputs=[dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta))],
        operation='Only existing catalog definitions are selected. Decode the current full official table with authenticated current constructors; require every installed definition and relative order to match. Authenticate the three current graph payloads independently. Keep all catalog bytes, null graph selections, script and resource identities. Additional current table definitions and unbound graphs are not installed or converted. Same contents and format require no Unity runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current tip definitions:', len(existing), 'graphs:', len(bindings), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
