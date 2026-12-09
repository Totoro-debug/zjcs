"""Bind existing home player-info and player-panel catalogs to current resources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records, sha

RECEIPT = 'assets/reference/current-home-player-catalogs-source-manifest.json'
TARGETS = {
    'Home/OfficialHomePlayerInfoAssetCatalog': 'namePrefab levelPrefab combatRatingPrefab originalParentContext localizedTexts sourceFont sourceFontPath originalFontConfig defaultFontAsset fontEntries',
    'Home/OfficialHomePlayerPanelAssetCatalog': 'prefab originalParentContext localizedTexts statusPrefabs sprites sounds',
}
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
            assert (ref['fileID'] == 4900000 and name.endswith(('.json', '.txt', '.bytes'))) or (ref['fileID'] == 8300000 and name.endswith(('.wav', '.ogg'))) or (ref['fileID'] == 12800000 and name.lower().endswith(('.ttf','.otf')))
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
        if 'originalFontConfig' in fields:
            font_path=dependency(fields['originalFontConfig']);font=json.loads(read(font_path))
            assert fields['defaultFontAsset']==font['DefaultFontAsset']
            assert fields['fontEntries']==[dict(Name=name,**row) for name,row in font['FontAssetInfoDict'].items()]
            default=font['FontAssetInfoDict'][font['DefaultFontAsset']]
            assert fields['sourceFontPath']==default['FontPath']
            ttf=read(dependency(fields['sourceFont']))
            import hashlib
            assert len(ttf)==default['Length'] and hashlib.md5(ttf).hexdigest()==default['Hash']
            aliases.append(dict(font_config=font_path,default=font['DefaultFontAsset'],source_path=fields['sourceFontPath'],font_entries=fields['fontEntries']))
        for field, value in fields.items():
            if field in {'sourceFontPath','defaultFontAsset','fontEntries'}:continue
            if field == 'sounds':
                for entry in value:
                    assert set(entry)=={'eventId','clip'}
                    sounds.append(sound(entry['eventId'],entry['clip']))
            elif field in {'statusPrefabs','sprites'}:
                pointer='prefab' if field=='statusPrefabs' else 'sprite'
                for entry in value:
                    assert set(entry)=={'guid',pointer}
                    assert entry['guid'] in assets
                    aliases.append(dict(original_guid=entry['guid'],current_asset=assets[entry['guid']],path=dependency(entry[pointer])))
            else:dependency(value)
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
                 operation='Existing home player-info and player-panel catalogs only. Each resource pointer has a complete current installed output proof; status and sprite aliases resolve in the current official manifest, sounds map to the exact current clips. Every cached font metadata entry and default selector matches the current complete font configuration; the selected installed TTF matches its configured MD5 and size. Preserve adapter bytes, loading identity, ordered references and GUIDs. Same format needs no runtime validation; no unused fonts or assets converted.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current home player catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
