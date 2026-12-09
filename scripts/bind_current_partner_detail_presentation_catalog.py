"""Bind the existing partner detail presentation adapter to current resources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records, sha
from npc_travel_language import language

RECEIPT = 'assets/reference/current-partner-detail-presentation-catalog-source-manifest.json'
TARGETS = {'Partners/PartnerNativeDetailPresentationAssets': 'adventureTip settings regions sprites icons texts'}
HISTORY = 'assets/reference/partner-detail-presentation-native-source-manifest.json'


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, cache = {}, {}

    def read(name):
        raw = (ROOT / name).read_bytes()
        assert name not in dirty, ('Concurrent edit', name)
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    history = json.loads(read(HISTORY))
    asset_raw = source.manifest_bytes('DefaultPackage')
    assets = {r['guid']: r for r in read_asset_manifest(asset_raw)}
    dependencies, outputs = {}, []

    def dependency(ref):
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
        name, = lookup[ref['guid']]
        assert name in tracked and name + '.meta' in tracked
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        selected = None
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            owner = row['receipt']
            if owner not in cache:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(proof_raw)))
            if (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in cache[owner]:
                selected = row
                break
        assert selected, ('No complete current output proof', name)
        if selected.get('meta_sha256'):
            assert selected['meta_sha256'] == sha(meta)
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        else:
            assert (ref['fileID'] == 4900000 and name.endswith(('.json', '.txt', '.bytes'))) or (ref['fileID'] == 8300000 and name.endswith(('.wav', '.ogg')))
        dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected)
        return name

    plans = {}
    for key, schema in TARGETS.items():
        target = 'unity/Assets/Game/Resources/' + key + '.asset'
        raw, meta = read(target), read(target + '.meta')
        historical = remaining[target]['historical']
        assert any(r['manifest'] == '884_156692' and r['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))) for r in historical)
        for row in historical:
            document = json.loads(read(row['receipt']))
            assert (target, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(document))
        assert raw.count(b'--- !u!') == 1
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        script, = lookup[data['m_Script']['guid']]
        assert script.startswith('unity/Assets/Game/Runtime/') and script.endswith('.cs')
        read(script)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == data['m_Script']['guid']
        fields = {k: v for k, v in data.items() if not k.startswith('m_')}
        assert set(fields) == set(schema.split())
        sounds, aliases = [], []
        for field, value in fields.items():
            if field == 'sprites':
                original = {r['address']: r for r in history['sprites']}
                for entry in value:
                    assert set(entry) == {'Path', 'Sprite'}
                    row = original[entry['Path']]
                    asset = assets[row['official_asset']['guid']]
                    assert asset['path'] == row['official_asset']['path']
                    aliases.append(dict(address=entry['Path'], current_asset=asset, path=dependency(entry['Sprite'])))
            elif field == 'icons':
                for entry in value:
                    assert set(entry) == {'Guid', 'Sprite'}
                    asset = assets[entry['Guid']]
                    aliases.append(dict(original_guid=entry['Guid'], current_asset=asset, path=dependency(entry['Sprite'])))
            elif field == 'texts':
                texts, language_sources = language([r['Key'] for r in value], source=source)
                assert all(texts[r['Key']] == r['Text'] for r in value), 'Changed detail text requires synchronization'
            else:
                dependency(value)
        payload = raw
        plans[target] = payload
        outputs.append(dict(path=target, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta),
                            historical=historical, script=script, language_sources=language_sources, aliases=aliases))
    read('official-source.json')
    generator = Path(__file__).relative_to(ROOT).as_posix()
    inputs[generator] = sha(Path(__file__).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Concurrent change', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
                 current_asset_manifest_sha256=sha(asset_raw), inputs=inputs, dependencies=list(dependencies.values()), outputs=outputs,
                 operation='Bind only the installed detail presentation adapter after each prefab, settings, region catalog, sprite and icon has a current output proof. Resolve existing aliases and approved substitutions through the historical binding and current original asset GUIDs; selected localized text is identical. Preserve the complete adapter bytes, field order, local identities and existing image selection. Owning detail UI prefabs and business rules retain separate provenance; no unused images converted.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current partner detail presentation catalog:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)

