"""Bind the existing star-god page, selected definitions, images and texts."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from npc_travel_language import language
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import documents

TARGET = 'unity/Assets/Game/Resources/Partners/OfficialPartnerStarGodAssetCatalog.asset'
HISTORY = 'assets/reference/partner-star-god-native-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-star-god-catalog-source-manifest.json'


def bind(work, selection_path):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert selection_path.is_relative_to(ROOT / 'output/validation')
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, dependencies, cache = {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())

    def current_output(path, preferred=None):
        raw, metadata = read(path), read(path + '.meta')
        for proof in covered[path]:
            if preferred and proof['receipt'] != preferred:
                continue
            if proof['manifest'] != source.version or proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            owner = proof['receipt']
            if owner not in cache:
                payload = read(owner)
                assert sha(payload) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(payload)))
            assert (path, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in cache[owner]
            if proof.get('meta_sha256'):
                assert sha(metadata) == proof['meta_sha256']
            dependencies[path] = dict(path=path, sha256=sha(raw), meta_sha256=sha(metadata), proof=proof)
            return raw
        raise AssertionError(('No current installed output', path))

    def dependency(ref):
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
        path, = lookup[ref['guid']]
        raw = current_output(path)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(path + '.meta'))[1].decode() == ref['guid']
        assert raw.startswith(b'%YAML') and re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        return path

    history = json.loads(read(HISTORY))
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert history['manifest'] == '884_156692'
    assert history['installed_output_sha256'][TARGET] == sha(raw)
    assert history['installed_output_sha256'][TARGET + '.meta'] == sha(meta)
    data = documents(raw.decode('utf-8-sig'))[11400000]['MonoBehaviour']
    assert {key for key in data if not key.startswith('m_')} == {'pagePrefab', 'definitions', 'images', 'texts'}
    script = 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerStarGodAssetCatalog.cs'
    read(script)
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == data['m_Script']['guid']
    dependency(data['pagePrefab'])
    rules = json.loads(current_output('unity/Assets/Official/Partners/partner-rules.json',
                                     'assets/reference/partner-rules-source-manifest.json'))
    assert rules['manifest'] == source.version
    npcs = {row['Id']: row for row in rules['tables']['npc']}
    conditions = {row['ClassId']: row['Condition'] for row in rules['tables']['conditions']}
    items = {row['ClassId']: row for row in rules['tables']['item']}
    constructors = Constructors(source.prepared_path / 'official-code')
    tables = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        objects = apk.objects('defaultpackage_assets_config_luban.bundle')
        for name, constructor in (('npc_star_god.g', 'TbNpcStarGodInfo'), ('npc_region_image.g', 'TbNpcRegionImageInfo')):
            obj, = [obj for obj in objects if obj.type.name == 'TextAsset' and obj.peek_name() in (name, name + '.bytes')]
            payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = dict(source=apk.provenance(obj), payload_sha256=sha(payload), constructor=constructor,
                                rows=constructors.table(payload, constructor))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    inputs.update(source.verify_code_files([constructors.source_root / (name + '.cs') for name in constructors.sources]))
    for name, text in constructors.sources.items():
        path = (constructors.source_root / (name + '.cs')).relative_to(ROOT).as_posix()
        assert read(path).decode('utf-8-sig').replace('\r\n', '\n') == text
    expected, addresses, keys = [], set(), set()
    for installed in data['definitions']:
        npc = npcs[installed['Id']]
        assert npc['NpcRoleType'] == 2 and npc['NpcType'] != 2
        region = next((row for row in tables['npc_region_image.g']['rows'] if row['NpcId'] == npc['Id']), None)
        regional = region.get('RegionFullBodyRImages') if region else None
        address = (regional.get('0') or regional.get(0) if regional else None) or npc['FullBodyImage']
        star = next((row for row in tables['npc_star_god.g']['rows'] if row['NpcClassId'] == npc['Id']), None)
        location = 'npc_star_god_location_' + str(npc['Id']) if star else None
        expected.append(dict(Id=npc['Id'], IsStarGodNpc=1, IsMapExploreBoss=0, NameKey=npc['NameKey'],
                             LocationDescKey=location, StaticFullBodyImagePath=address))
        addresses.add(address)
        keys.add(npc['NameKey'])
        if location:
            keys.add(location)
        condition = npc['CanMeetCondition']
        direct = [conditions[ident] for ident in condition['Ids']] if condition['_type'] in (
            'CompositeAndCondition', 'CompositeOrCondition') else [condition]
        addresses.update(items[row['ClassId']]['RawIcon'] for row in direct if row['_type'] == 'HasItemCondition')
    assert expected == data['definitions'], 'Existing definition fields changed; review replacement'
    manifest = source.manifest_bytes('DefaultPackage')
    assets = {row['guid']: row for row in read_asset_manifest(manifest)}
    assert addresses == {row['path'] for row in data['images']}
    image_bindings = []
    for row in data['images']:
        asset = assets[row['assetGuid']]
        assert 'Assets/Image/' + row['path'] in (asset['address'], asset['path'].removesuffix('.png'))
        image_bindings.append(dict(address=row['path'], current_asset=asset, path=dependency(row['sprite'])))
    texts, text_inputs = language(keys, source=source)
    assert set(texts) == keys == {row['key'] for row in data['texts']}
    assert all(row['text'] == texts[row['key']] for row in data['texts'])
    for evidence in text_inputs.values():
        assert evidence['manifest'] == source.version
        assert evidence['sha256'] == evidence.get('raw_sha256', evidence['sha256'])
    for name in ('official-source.json', 'scripts/official_tables.py', 'scripts/official_manifest.py',
                 'scripts/current_native_apk.py', 'scripts/npc_travel_language.py', 'scripts/official_bundle_reader.py',
                 'scripts/prepare_current_partner_native.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    selected_ids = {row['Id'] for row in data['definitions']}
    for name, table in tables.items():
        field = 'NpcClassId' if name == 'npc_star_god.g' else 'NpcId'
        table['selected_rows'] = [row for row in table.pop('rows') if row[field] in selected_ids]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, installed=True,
        inputs=inputs, dependencies=list(dependencies.values()), tables=tables,
        current_asset_manifest_sha256=sha(manifest), image_bindings=image_bindings, language_sources=text_inputs,
        outputs=[dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta))],
        operation='Only the installed star-god catalog selections are considered. Match existing definitions against current NPC rules and current star-god/regional-image tables, their meet-item icon paths, official Chinese texts and asset addresses. Require independent current page and image payload proofs. Preserve catalog bytes, fields, order and resource identities. Additional NPCs, images and graphs are not converted or installed. Same contents and format require no runtime validation; rule implementations retain independent provenance.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current star-god catalog:', len(expected), 'definitions;', len(image_bindings), 'images', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection.resolve())
