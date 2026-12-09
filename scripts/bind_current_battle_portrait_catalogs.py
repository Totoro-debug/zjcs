"""Bind existing battle portrait IDs to current official Sprite addresses and installed outputs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml

from bind_current_existing_font_copies import native_match
from bind_current_pointer_adapter_catalogs import SYSTEM_FIELDS
from inventory_resource_source_versions import records, sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/battle-hud/current-battle-portrait-catalogs-source-manifest.json'
TARGETS = tuple('unity/Assets/Game/Resources/Combat/' + name + '.asset' for name in (
    'EmbeddedSourceMonsterPortraitCatalog', 'OfficialBattlePetPortraitCatalog', 'StatusGraphMonsterPortraitCatalog'))


def pointer(value, path):
    for part in path.split('/')[1:]:
        key = part.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, cache, outputs, dependencies = {}, {}, [], {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    routes = read_asset_manifest(source.manifest_bytes('DefaultPackage'))

    def owner(name):
        if name not in cache:
            raw = read(name)
            assert sha(raw) == selection['receipts'][name]
            cache[name] = json.loads(raw)
        return cache[name]

    def projection_record(document, proof, name):
        value = pointer(document, proof['pointer'])
        if document.get('source_receipt') == 'assets/reference/current-png-backed-sprites-source-manifest.json':
            parent_name = document['source_receipt']
            encoded = read(parent_name)
            assert sha(encoded) == document['inputs'][parent_name]
            parent = json.loads(encoded)
            assert parent['manifest'] == source.version and parent['apk_sha256'] == source.apk_sha256
            index = value['source_index']
            original = parent['sprites'][index]
            assert original['path'] == name and value['previous_sha256'] == original['sha256']
            assert original['meta_sha256'] == value['meta_sha256']
            return original
        return value

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        for target in TARGETS:
            raw, meta = read(target), read(target + '.meta')
            history = remaining[target]['historical']
            assert any(row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))} for row in history)
            for row in history:
                assert (target, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(owner(row['receipt'])))
            docs = documents(raw.decode('utf-8-sig'))
            assert list(docs) == [11400000]
            body = docs[11400000]['MonoBehaviour']
            assert set(body) - SYSTEM_FIELDS == {'bindings'}
            script, = lookup[body['m_Script']['guid']]
            read(script)
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == body['m_Script']['guid']
            bindings = []
            assert len({row['iconId'] for row in body['bindings']}) == len(body['bindings'])
            for row in body['bindings']:
                assert set(row) == {'iconId', 'sprite'}
                icon_id, ref = row['iconId'], row['sprite']
                family = '/Pet/' if target == TARGETS[1] else '/Monster/'
                route, = [r for r in routes if family in r['path'] and r['path'].endswith('/G_' + str(icon_id) + '.png')]
                candidates = [obj for obj in apk.objects(route['bundle']) if obj.type.name == 'Sprite' and obj.read().m_Name == 'G_' + str(icon_id)]
                native, = candidates
                assert ref['fileID'] == 21300000
                name, = lookup[ref['guid']]
                payload, metadata = read(name), read(name + '.meta')
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
                if name.endswith('.png'):
                    importer = yaml.safe_load(metadata)['TextureImporter']
                    assert importer['spriteMode'] == 1 and ref['type'] == 3
                else:
                    assert ref['type'] == 2
                    sprite = documents(payload.decode('utf-8-sig'))[21300000]['Sprite']
                    assert sprite['m_Name'] == native.read().m_Name
                selected = None
                for proof in covered[name]:
                    if proof['manifest'] != source.version or proof['sha256'] not in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                        continue
                    document = owner(proof['receipt'])
                    assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in set(records(document))
                    if proof.get('meta_sha256'):
                        assert sha(metadata) == proof['meta_sha256']
                    if native_match(projection_record(document, proof, name), native, apk):
                        selected = proof
                        break
                assert selected, ('No current Sprite projection bound to the official portrait address', icon_id, name)
                dependencies[name] = dict(path=name, sha256=sha(payload), meta_sha256=sha(metadata), proof=selected)
                bindings.append(dict(icon_id=icon_id, path=name, address=route['path'], official_guid=route['guid'],
                    source=apk.provenance(native), object_sha256=sha(native.get_raw_data())))
            outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta), historical=history,
                script=script, bindings=bindings))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_native_apk.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/bind_current_existing_font_copies.py', 'scripts/bind_current_pointer_adapter_catalogs.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), format_changed=False,
        operation='Bind only installed embedded-source monster, battle-pet and status-graph portrait catalogs. Match each existing icon ID to the current official Monster/Pet image address, native Sprite and complete installed Sprite/PNG output proof. Follow the explicit PNG texture-reference correction to its authenticated native source record. Preserve ID order, existing bytes, GUIDs and importer types. No new portraits, unused conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound three existing battle portrait catalogs.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
