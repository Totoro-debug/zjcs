"""Bind existing pointer-only local adapter catalogs to current installed resources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import records, sha

SYSTEM_FIELDS = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
    'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Script', 'm_Name', 'm_EditorClassIdentifier'}


def bind(work, targets, receipt, current_proofs=()):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert re.fullmatch(r'assets/reference/current-[a-z0-9-]+-source-manifest.json', receipt)
    assert not (ROOT / receipt).exists() and targets and len(targets) == len(set(targets))
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, dependencies, cache, outputs = {}, {}, {}, []

    def read(name):
        assert name in tracked and name not in dirty, ('Uncommitted or concurrent catalog input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    for name in current_proofs:
        assert name.startswith('assets/reference/') and name.endswith('-source-manifest.json')
        encoded = read(name)
        document = json.loads(encoded)
        assert document['manifest'] == source.version and document['apk_sha256'] == source.apk_sha256
        selection['receipts'][name] = sha(encoded)
        for path, digest, version, pointer, meta in records(document):
            if version == source.version:
                covered.setdefault(path, []).append(dict(receipt=name, pointer=pointer,
                    manifest=version, sha256=digest, meta_sha256=meta))
    lookup = json.loads((work / 'guid-paths.json').read_bytes())

    def dependency(reference):
        assert set(reference) == {'fileID', 'guid', 'type'} and reference['fileID']
        name, = lookup[reference['guid']]
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == reference['guid']
        for proof in covered[name]:
            if proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            owner = proof['receipt']
            if owner not in cache:
                encoded = read(owner)
                assert sha(encoded) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(encoded)))
            assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in cache[owner]
            if proof.get('meta_sha256'):
                assert sha(meta) == proof['meta_sha256']
            if raw.startswith(b'%YAML'):
                assert re.search(rb'(?m)^--- !u!\d+ &' + str(reference['fileID']).encode() + rb'\r?$', raw)
            else:
                expected = 4900000 if name.endswith(('.json', '.txt', '.bytes', '.xml')) else 8300000 if name.endswith(('.wav', '.ogg')) else 12800000 if name.lower().endswith(('.ttf', '.otf')) else None
                assert expected == reference['fileID'], ('Unknown imported resource type', name)
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=proof)
            return name
        raise AssertionError(('No current dependency proof', name))

    for target in targets:
        assert target.startswith('unity/Assets/Game/Resources/') and target.endswith('.asset')
        raw, meta = read(target), read(target + '.meta')
        historical = remaining[target]['historical']
        assert any(h['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))) for h in historical)
        for h in historical:
            assert (target, h['sha256'], h['manifest'], h['pointer'], h.get('meta_sha256')) in set(records(json.loads(read(h['receipt']))))
        assert raw.count(b'--- !u!') == 1
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        script, = lookup[data['m_Script']['guid']]
        assert script.startswith('unity/Assets/Game/Runtime/') and script.endswith('.cs')
        read(script)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == data['m_Script']['guid']
        fields = {k: v for k, v in data.items() if k not in SYSTEM_FIELDS}
        assert fields and all(isinstance(v, dict) and set(v) == {'fileID', 'guid', 'type'} for v in fields.values()), 'Only pure reference adapters; scalar data needs its own official source binding'
        bindings = {field: dependency(value) for field, value in fields.items()}
        outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta), historical=historical, script=script, bindings=bindings))
    read('official-source.json')
    generator = Path(__file__).relative_to(ROOT).as_posix()
    # A newly authored tool is a producer, not an uncommitted resource input.
    inputs[generator] = sha(Path(__file__).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Concurrent input change', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs,
        outputs=outputs, dependencies=list(dependencies.values()),
        operation='Existing local reference-only adapter catalogs: every non-system field is a non-null resource pointer with a current complete installed output proof. Verify historical installed bytes, exact GUIDs and local object IDs, preserve catalog bytes and loading identity. Native prefab format changes are validated by their own receipts; adapter format and content are identical and need no additional runtime validation. Scalar settings, business logic and unreferenced resources are excluded.')
    (ROOT / receipt).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound existing pointer-only catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--target', action='append', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--current-proof', action='append', default=[], help='Committed current receipt added since the inventory snapshot')
    args = parser.parse_args()
    bind(args.work, args.target, args.receipt, args.current_proof)
