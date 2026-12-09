"""Rebind existing local reference-only adapters after all their payloads have current proofs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import records
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes

BASE = 'unity/Assets/Game/'
SCHEMAS = {
    'Partners/OfficialPartnerGiftPageAssetCatalog': ('Offline/PartnersUI/OfficialPartnerGiftPageAssetCatalog', 'giftPrefab giftTexts relationshipTexts images iconConfig attachmentConfig regionFont sourceFont'),
    'Partners/OfficialPartnerDetailPropertyAssetCatalog': ('Offline/PartnersUI/OfficialPartnerDetailPropertyAssetCatalog', 'propertyPrefab texts common'),
}
EXTRA = 'assets/reference/current-partner-gift-prefab-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-property-gift-adapters-source-manifest.json'



def owned(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT


def stage(work, selection_path):
    owned(work)
    assert selection_path.is_relative_to(ROOT / 'output/validation')
    source = OfficialSource()
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    remaining = {row['path']: row for row in selection['remaining']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, cache = {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    extra = json.loads(read(EXTRA))
    assert extra['manifest'] == source.version and extra['installed'] and extra['format_changed']
    assert extra['validation']['visual_inspected']
    for path, digest, version, pointer, meta in records(extra):
        if version == source.version:
            covered.setdefault(path, []).append(dict(receipt=EXTRA, pointer=pointer, manifest=version, sha256=digest, meta_sha256=meta))
    lookup = json.loads(read((work / 'catalog-reference-guid-paths.json').relative_to(ROOT).as_posix()))
    outputs, catalogs = [], []
    for key, (script, field_names) in SCHEMAS.items():
        target = BASE + 'Resources/' + key + '.asset'
        raw, meta = read(target), read(target + '.meta')
        historical = [row for row in remaining[target]['historical'] if row['manifest'] == '884_156692']
        assert historical
        for row in historical:
            old = json.loads(read(row['receipt']))
            assert (target, row['sha256'], row['manifest'], row['pointer']) in {
                (p, digest, version, ptr) for p, digest, version, ptr, _ in records(old)}
        installed = subprocess.check_output(['git', 'show', 'HEAD:' + target])
        assert installed == raw, ('Catalog must be a committed installed snapshot', target)
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        script_path = BASE + 'Runtime/' + script + '.cs'
        script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script_path + '.meta'))[1].decode()
        read(script_path)
        assert data['m_Script']['guid'] == script_guid
        fields = {k: v for k, v in data.items() if not k.startswith('m_')}
        assert set(fields) == set(field_names.split())
        dependencies = []
        for field, ref in fields.items():
            assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
            path, = lookup[ref['guid']]
            assert (ROOT / path).resolve().is_relative_to(ROOT / 'unity/Assets')
            payload, metadata = read(path), read(path + '.meta')
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
            selected = None
            for proof in covered[path]:
                if proof['manifest'] != source.version or proof['sha256'] not in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))):
                    continue
                owner = proof['receipt']
                if owner not in cache:
                    proof_raw = read(owner)
                    if owner != EXTRA:
                        assert sha(proof_raw) == selection['receipts'][owner]
                    cache[owner] = set((p, digest, version, ptr) for p, digest, version, ptr, _ in records(json.loads(proof_raw)))
                if (path, proof['sha256'], source.version, proof['pointer']) in cache[owner]:
                    selected = proof
                    break
            assert selected, ('No stable current payload proof', path)
            if selected.get('meta_sha256'):
                assert sha(metadata) == selected['meta_sha256']
            if payload.startswith(b'%YAML'):
                assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', payload)
            elif ref['fileID'] == 4900000:
                assert path.endswith(('.json', '.txt', '.bytes', '.xml'))
            elif ref['fileID'] == 12800000:
                assert path.lower().endswith(('.ttf', '.otf'))
            elif ref['fileID'] == 8300000:
                assert path.lower().endswith(('.wav', '.ogg'))
            else:
                raise AssertionError(('Review raw payload object type', path, ref))
            dependencies.append(dict(field=field, reference=ref, path=path, sha256=sha(payload), meta_sha256=sha(metadata), proof=selected))
        outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta)))
        # Later adapters may refer to an earlier catalog in this same acyclic plan.
        covered.setdefault(target, []).append(dict(receipt=RECEIPT, pointer='/outputs/' + str(len(outputs)-1),
            manifest=source.version, sha256=sha(raw), meta_sha256=sha(meta)))
        cache[RECEIPT] = {(row['path'], row['sha256'], source.version, '/outputs/' + str(i))
                          for i, row in enumerate(outputs)}
        catalogs.append(dict(path=target, script=script_path, dependencies=dependencies,
            historical=historical, installed_snapshot_sha256=sha(installed)))
        print('Current reference-only catalog:', key, 'dependencies:', len(dependencies), flush=True)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/inventory_resource_source_versions.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    (work / 'partner-property-gift-adapters-plan.json').write_bytes(json_bytes(dict(manifest=source.version,
        apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs, catalogs=catalogs, outputs=outputs,
        operation='Bind only existing local adapter reference fields whose exact payloads have independent current source proofs. Preserve all catalog bytes, GUIDs, field names and object IDs. This does not certify the associated runtime implementation.')))


def install(work):
    owned(work)
    plan = json.loads((work / 'partner-property-gift-adapters-plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    (ROOT / RECEIPT).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound current reference-only catalogs:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.mode == 'stage':
        assert args.selection
        stage(args.work.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
