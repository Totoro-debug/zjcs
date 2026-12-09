"""Bind existing appearance-manager adapters to independently current payloads."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from inventory_resource_source_versions import records, sha
from official_source import ROOT, OfficialSource

TARGETS = (
    'unity/Assets/Official/Combat/WeaponTextures/Bindings/asset-manager-config.asset',
    'unity/Assets/Official/Partners/Appearance/Resources/Partners/appearance-asset-manager-config.asset',
)
SCRIPT = 'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceAssetManagerConfig.cs'
RECEIPT = 'assets/reference/current-appearance-manager-configs-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    remaining = {row['path']: row for row in selection['remaining']}
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, configs = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    read(SCRIPT)
    script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(SCRIPT + '.meta'))[1].decode()
    for target in TARGETS:
        raw, meta = read(target), read(target + '.meta')
        assert subprocess.check_output(['git', 'show', 'HEAD:' + target], cwd=ROOT) == raw
        assert sha(raw) == remaining[target]['sha256']
        historical = [row for row in remaining[target]['historical'] if row['manifest'] == '884_156692']
        assert historical
        for row in historical:
            assert (target, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(json.loads(read(row['receipt']))))
        assert len(re.findall(rb'(?m)^--- !u!', raw)) == 1
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        assert data['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
        fields = {k: v for k, v in data.items() if not k.startswith('m_')}
        assert set(fields) == {'UIDyeShader', 'DefaultSkeletonMaterial'}
        dependencies = []
        for field, ref in fields.items():
            assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
            path, = lookup[ref['guid']]
            assert (ROOT / path).resolve().is_relative_to(ROOT / 'unity/Assets')
            payload, metadata = read(path), read(path + '.meta')
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
            proof = None
            for candidate in covered[path]:
                if candidate['manifest'] != source.version or candidate['sha256'] not in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))):
                    continue
                owner = candidate['receipt']
                receipt = read(owner)
                assert sha(receipt) == selection['receipts'][owner]
                assert (path, candidate['sha256'], source.version, candidate['pointer'], candidate.get('meta_sha256')) in set(records(json.loads(receipt)))
                if candidate.get('meta_sha256'):
                    assert sha(metadata) == candidate['meta_sha256']
                proof = candidate
                break
            assert proof, ('No current payload proof', path)
            class_id = 48 if field == 'UIDyeShader' else 21
            if payload.startswith(b'%YAML'):
                assert re.search(rb'(?m)^--- !u!' + str(class_id).encode() + b' &' + str(ref['fileID']).encode() + rb'\r?$', payload)
            else:
                assert field == 'UIDyeShader' and path.endswith('.shader') and ref['fileID'] == 4800000
                assert re.search(rb'\bShader\s+"[^"]+"\s*\{', payload)
            dependencies.append(dict(field=field, reference=ref, path=path,
                                     sha256=sha(payload), meta_sha256=sha(metadata), proof=proof))
        outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta)))
        configs.append(dict(path=target, historical=historical, dependencies=dependencies))
    for path in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/inventory_resource_source_versions.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
                 inputs=inputs, outputs=outputs, configs=configs,
                 operation='Bind only existing 884 local appearance-manager reference adapters after their shader and material payloads have independent current source proofs. Retain complete installed configuration bytes, fields, GUIDs and local object IDs. Associated runtime code and other appearance resources retain independent provenance. Same contents and format: no runtime verification or conversion of unused resources.')
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Bound current appearance manager configurations:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
