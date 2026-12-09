"""Bind existing fast hang-up, bed window and repair adapters to current dependencies."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records, sha

RECEIPT = 'assets/reference/current-home-hangup-adapter-catalogs-source-manifest.json'
TARGETS = {
    'Home/OfficialHomeRepairAssetCatalog': 'repairPrefab repairedNotifyPrefab texts icons',
    'Home/OfficialHomeFastHangUpAssetCatalog': 'selectionPrefab itemIconPrefab hintPrefab iconConfig attachmentConfig texts rules images',
    'Home/OfficialHomeHangUpWindowAssetCatalog': 'bedPrefab blessingRulePrefab texts bedRewardImagePath bedRewardImage fastHangUpEventId fastHangUpClip',
}
AUDIO = 'assets/reference/current-native-layered-audio-source-manifest.json'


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
    audio = json.loads(read(AUDIO))
    assert audio['manifest'] == source.version and audio['apk_sha256'] == source.apk_sha256
    asset_raw = source.manifest_bytes('DefaultPackage')
    assets = {r['guid']: r for r in read_asset_manifest(asset_raw)}
    enum_path = source.prepared_path / 'official-code/common-source/Common/EFurniture.cs'
    inputs.update(source.verify_code_files([enum_path]))
    furniture = {int(number): name for name, number in re.findall(r'(\w+) = (\d+)', read(enum_path.relative_to(ROOT).as_posix()).decode())}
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

    def sound(event, ref):
        path = dependency(ref)
        assert audio['playback']['event']['id'] == event
        assert any(row['path'] == path and row['sha256'] == sha(read(path)) for row in audio['outputs'])
        return dict(event_id=event, path=path, proof=AUDIO, pointer='/playback/event')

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
            if field == 'icons':
                for entry in value:
                    assert set(entry) == {'furniture', 'prefab'}
                    name = furniture[entry['furniture']]
                    asset, = [r for r in assets.values() if r['path'] == 'Assets/Prefabs/UI/Home/Furniture/' + name + '.prefab']
                    path = dependency(entry['prefab'])
                    assert Path(path).stem == name
                    aliases.append(dict(furniture=entry['furniture'], current_asset=asset, path=path))
            elif field == 'images':
                for entry in value:
                    assert set(entry) == {'path', 'assetGuid', 'sprite'}
                    asset = assets[entry['assetGuid']]
                    assert (asset['address'] or asset['path'].removesuffix('.png')) == 'Assets/Image/' + entry['path'], (asset, entry)
                    aliases.append(dict(original_guid=entry['assetGuid'], current_asset=asset, path=dependency(entry['sprite'])))
            elif field == 'bedRewardImagePath':
                asset, = [r for r in assets.values() if (r['address'] or r['path'].removesuffix('.png')) == 'Assets/Image/' + value]
                aliases.append(dict(original_guid=asset['guid'], current_asset=asset, path=dependency(fields['bedRewardImage'])))
            elif field == 'fastHangUpEventId':
                sounds.append(sound(value, fields['fastHangUpClip']))
            else:
                dependency(value)
        payload = raw
        plans[target] = payload
        outputs.append(dict(path=target, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta),
                            historical=historical, script=script, sounds=sounds, aliases=aliases))
    read('official-source.json')
    generator = Path(__file__).relative_to(ROOT).as_posix()
    inputs[generator] = sha(Path(__file__).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Concurrent change', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
                 current_asset_manifest_sha256=sha(asset_raw), inputs=inputs, dependencies=list(dependencies.values()), outputs=outputs,
                 operation='Existing fast hang-up, bed window and repair adapter catalogs only: all resource pointers have current complete output proofs; image addresses and original GUIDs resolve in the current official manifest; the sound event maps to the exact installed clip in the current audio receipt; repair icons resolve through the current official furniture enum and prefab addresses. Retain local fields, ordered references, GUIDs and object IDs without runtime validation for identical format. Runtime code and other catalogs retain separate provenance; no unused assets added.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current home hang-up adapter catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)

