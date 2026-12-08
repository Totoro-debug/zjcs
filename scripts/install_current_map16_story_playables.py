"""Bind the installed Map16 playable closure to complete identical current native graphs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import records
from prepare_unity_map16_story_playable_prefabs import sha
from prepare_unity_map10_battle_data import json_bytes


def install(work, selection_path):
    assert work.parent == ROOT / 'output/validation'
    assert selection_path.is_relative_to(work)
    official = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    stage_path = work / 'map16-story-playables-current/plan.json'
    plan = json.loads(stage_path.read_bytes())
    assert plan['manifest'] == official.version and plan['apk_sha256'] == official.apk_sha256
    for name, expected in plan['inputs'].items():
        assert sha(read(name)) == expected, name
    history_name = 'assets/reference/official-map/map16-native-story-playables-source-manifest.json'
    history = json.loads(read(history_name))
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == official.version
    covered = {row['path']: row for row in selection['covered']}
    native_paths = {row['path'] for row in plan['items']}
    catalog_path = 'unity/Assets/Game/Resources/Map16/Native/native-story-playables-catalog.asset'
    config_path = 'unity/Assets/Game/Resources/Map16/Native/story-playables.json'
    targets = native_paths | {catalog_path, config_path}
    dependencies, proofs = [], {}
    for item in plan['items']:
        assert item['same_graph'] and item['same_external_table'] and not item['changed_objects']
        for kind in ('materials', 'meshes'):
            old = {row['identity']: row['sha256'] for row in item['old_' + kind]}
            current = {row['cab'] + ':' + row['path_id']: row['sha256'] for row in item['current_' + kind]}
            assert old == current, (item['path'], kind)
    previous = {row['path']: row['sha256'] for row in history['outputs']}
    outputs, payloads = [], {}
    for name, expected in previous.items():
        if name.endswith('.meta'):
            continue
        raw = read(name)
        meta = read(name + '.meta')
        if name in targets:
            assert sha(raw) == expected and sha(meta) == previous[name + '.meta']
            payloads[name] = raw
            outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta)))
            continue
        assert name in covered, ('Current dependency provenance is missing', name)
        match = None
        for proof in covered[name]['proofs']:
            if proof['manifest'] != official.version or proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            proof_name = proof['receipt']
            if proof_name not in proofs:
                proof_raw = read(proof_name)
                assert sha(proof_raw) == selection['receipts'][proof_name]
                proofs[proof_name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
            if (name, proof['sha256'], official.version, proof['pointer']) in proofs[proof_name]:
                match = proof
                break
        assert match, ('No stable path-specific current proof', name)
        if match.get('meta_sha256'):
            assert sha(meta) == match['meta_sha256']
        dependencies.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta),
            current_proof=dict(path=match['receipt'], sha256=inputs[match['receipt']], pointer=match['pointer'], output_sha256=match['sha256'])))
    assert set(payloads) == targets
    bindings = re.findall(rb'OfficialPath: ([a-f0-9]{32})\r?\n\s+Asset: \{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: 3\}', payloads[catalog_path])
    expected_bindings = {(item['official_guid'].encode(), re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(item['path'] + '.meta'))[1]) for item in plan['items']}
    assert {(key, guid) for key, _, guid in bindings} == expected_bindings and len(bindings) == 2
    config = json.loads(payloads[config_path])
    assert config == dict(catalogs=['native-story-playables-catalog'], expectedCount=2, manifest='884_156692', mapClassId=16)
    assert payloads[config_path].count(b'884_156692') == 1
    payloads[config_path] = payloads[config_path].replace(b'884_156692', official.version.encode())
    for row in outputs:
        row['sha256'] = sha(payloads[row['path']])
    proof = dict(manifest=official.version, apk_sha256=official.apk_sha256, mapClassId=16, format_changed=False,
        operation='Bind only the two installed disappearance playables and their catalog/configuration. Complete native hierarchies, object bytes, external reference tables, material objects and meshes match the historical inputs. Other installed payload dependencies retain their separately recorded current provenance. Preserve file identity and metadata; update only the resource configuration source version.',
        inputs=inputs, native_graphs=plan['items'], current_dependencies=dependencies, outputs=outputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    target_receipt = ROOT / 'assets/reference/official-map/current-map16-native-story-playables-source-manifest.json'
    assert not target_receipt.exists()
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for name, raw in payloads.items():
        (ROOT / name).write_bytes(raw)
    target_receipt.write_bytes(json_bytes(proof))
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    print('Bound two installed current Map16 playables and catalog; current dependencies:', len(dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    install(args.work.resolve(), args.selection.resolve())
