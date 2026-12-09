"""Bind existing home currency catalogs to current resources, item types and sounds."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records, sha

RECEIPT = 'assets/reference/current-home-currency-catalogs-source-manifest.json'
TARGETS = {
    'Home/OfficialHomeTopBarAssetCatalog': 'parentPrefab managerPrefab topBarPrefab currencyPrefab currencies sounds',
    'Home/OfflineHomeCurrencyAssets': 'quickBuyPrefab payChangePrefab itemIconPrefab configuration texts iconConfig attachmentConfig images sounds',
}
CURRENT = 'assets/reference/current-home-quick-buy-window-source-manifest.json'
AUDIO = 'assets/reference/current-existing-native-audio-source-manifest.json'


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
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
    current_raw=read(CURRENT);current=json.loads(current_raw)
    assert current['manifest']==source.version and current['apk_sha256']==source.apk_sha256
    selection['receipts'][CURRENT]=sha(current_raw)
    for path,digest,version,pointer,meta in records(current):
        if version==source.version:covered.setdefault(path,[]).append(dict(receipt=CURRENT,pointer=pointer,manifest=version,sha256=digest,meta_sha256=meta))
    enum_path=source.prepared_path/'official-code/common-source/Common/PlayerItemType.cs'
    inputs.update(source.verify_code_files([enum_path]))
    enum={int(value):name for name,value in re.findall(r'(\w+) = (\d+)',read(enum_path.relative_to(ROOT).as_posix()).decode())}
    settings_path='unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'
    settings=json.loads(read(settings_path))['tables']['game_settings']
    assert any(p==settings_path and digest==sha(read(settings_path)) and version==source.version for p,digest,version,_,_ in records(current))
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    audio = json.loads(read(AUDIO))
    assert audio['manifest'] == source.version and audio['apk_sha256'] == source.apk_sha256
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

    def sound(event, ref):
        path = dependency(ref)
        matches = [dict(module=i, binding=j) for i, module in enumerate(audio['modules'])
                   for j, row in enumerate(module['bindings']) if row['event_id'] == event and path in row['outputs']]
        assert matches, ('Current audio event/output mapping absent', event, path)
        return dict(event_id=event, path=path, proof=AUDIO, matches=matches)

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
            if field == 'sounds':
                for entry in value:
                    assert set(entry) == {'eventId', 'clip'}
                    sounds.append(sound(entry['eventId'], entry['clip']))
            elif field == 'currencies':
                assert len(value)==3
                for entry in value:
                    assert set(entry)=={'type','itemId','icon'}
                    name=enum[entry['type']]
                    setting={'Money':'MoneyId','Diamon':'DiamonId','TiliId':'TiliId'}[name]
                    assert entry['itemId']==settings[setting]
                    aliases.append(dict(type=entry['type'],name=name,item_id=entry['itemId'],setting=setting,path=dependency(entry['icon'])))
            else:
                dependency(value)
        payload=raw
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
                 operation='Existing home top-bar and currency-window catalogs only. Every resource pointer has a current complete installed output proof. Currency types match the current official enum and item IDs match the current game settings; sound event IDs map to the exact installed current PCM clips. Preserve catalog bytes, ordered references, local GUIDs and object IDs. Unchanged serialization needs no runtime validation; changed-format window and runtime verification remain in their own receipts. No unused resource conversion.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current home currency catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
