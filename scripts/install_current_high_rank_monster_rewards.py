"""Install the validated current high-rank monster reward closure from a validation workspace."""
from official_source import current_version
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import ROOT

MONSTER = 'unity/Assets/Game/Resources/World/Mainline/monster-reward-inputs.json'
SETTLEMENT = 'unity/Assets/Game/Runtime/Offline/Progression/OfflineWorldExplorationService.MonsterRewards.cs'
MAP_AWARD = 'unity/Assets/Game/Runtime/Presentation/World/OfficialMapAwardList.cs'
BAG = 'unity/Assets/Official/Inventory/bag-items.json'
SPRITE_MAP = 'unity/Assets/Official/Inventory/current-sprites.json'
CATALOG = 'unity/Assets/Game/Resources/Inventory/OfficialInventoryAssetCatalog.asset'
QUERY = 'unity/Assets/Game/Resources/Home/BagItemQueries/catalog.json'
GENERATOR = 'scripts/prepare_current_inventory_sprites.py'
RECEIPT = 'assets/reference/official-map/current-high-rank-monster-rewards-source-manifest.json'
MONSTER_PROOFS = ['assets/reference/official-map/current-monster-reward-projections-source-manifest.json',
                  'assets/reference/official-map/current-monster-map-reward-rows-source-manifest.json',
                  'assets/reference/official-map/current-mainline-reward-multipliers-source-manifest.json']
INVENTORY_PROOF = 'assets/reference/inventory-current-sprites-source-manifest.json'
QUERY_PROOF = 'assets/reference/bag-item-query-bindings-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value, original=None):
    newline = '\r\n' if original and b'\r\n' in original else '\n'
    return (json.dumps(value, ensure_ascii=False, indent=2).replace('\n', newline) + newline).encode('utf-8')


def install(work, result, reward_result):
    work, result, reward_result = work.resolve(), result.resolve(), reward_result.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and result.is_relative_to(work) and reward_result.is_relative_to(work)
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert json.loads((work / 'high-rank-reward-result.json').read_bytes())['passed']
    assert json.loads((reward_result / 'high-rank-reward-result.json').read_bytes())['passed']
    assert 'HIGH_RANK_MONSTER_REWARD_PASSED' in (reward_result / 'editor.log').read_text(encoding='utf-8', errors='replace')
    assert json.loads((work / 'inventory-native-play-success.json').read_bytes())['native_and_play_passed']
    log = (result / 'editor.log').read_text(encoding='utf-8', errors='replace')
    assert 'INVENTORY_CURRENT_SPRITES_NATIVE_PASSED' in log and 'INVENTORY_CURRENT_SPRITES_PLAY_PASSED' in log
    assert all((work / name).is_file() for name in ('high-rank-equipment.png', 'high-rank-box.png',
               'high-rank-map-equipment.png', 'high-rank-map-box.png'))
    tested = work / 'source/unity'
    stage = work / 'high-rank-inventory-candidate'
    candidate = json.loads((work / 'current-high-rank-monster-rewards-candidate-proof.json').read_bytes())
    native = json.loads((work / 'current-high-rank-equipment-icon-stage.json').read_bytes())
    source_items = json.loads((work / 'high-rank-bag-item-source-proof.json').read_bytes())
    plan = json.loads((stage / 'candidate-manifest.json').read_bytes())
    baselines = json.loads((work / 'high-rank-guard-baselines.json').read_bytes())
    assert set(baselines) == {SETTLEMENT, MAP_AWARD, QUERY, GENERATOR}
    assert all(sha((ROOT / path).read_bytes()) == value for path, value in baselines.items())
    assert candidate['manifest'] == native['manifest'] == source_items['manifest'] == plan['manifest'] == current_version()
    assert candidate['apk_sha256'] == native['apk_sha256'] == source_items['apk_sha256'] == plan['apk_sha256']
    assert sha((ROOT / MONSTER).read_bytes()) == candidate['prior_sha256']
    assert sha((ROOT / BAG).read_bytes()) == plan['ui_prior_sha256']
    assert sha((ROOT / SPRITE_MAP).read_bytes()) == plan['map_prior_sha256']
    assert sha((ROOT / CATALOG).read_bytes()) == plan['catalog_prior_sha256']
    assert sha((tested / Path(MONSTER).relative_to('unity')).read_bytes()) == candidate['candidate_sha256']
    assert (tested / Path(SETTLEMENT).relative_to('unity')).read_bytes() == (work / 'current-high-rank-monster-settlement.cs').read_bytes()
    assert (tested / Path(BAG).relative_to('unity')).read_bytes() == (stage / 'bag-items.json').read_bytes()
    assert (tested / Path(SPRITE_MAP).relative_to('unity')).read_bytes() == (stage / 'current-sprites.json').read_bytes()
    assert (tested / Path(QUERY).relative_to('unity')).read_bytes() == (stage / 'bag-query-catalog.json').read_bytes()
    candidate_files = [MONSTER, SETTLEMENT, MAP_AWARD, BAG, SPRITE_MAP, CATALOG, QUERY]
    changes = {path: (tested / Path(path).relative_to('unity')).read_bytes() for path in candidate_files}
    changes[SETTLEMENT] = changes[SETTLEMENT].replace(b'\r\n', b'\n')
    changes[SPRITE_MAP] = changes[SPRITE_MAP].replace(b'\r\n', b'\n')
    changes[CATALOG] = changes[CATALOG].replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    old_catalog = (ROOT / CATALOG).read_bytes().decode('utf-8').replace('\r\n', '\n')
    new_catalog = changes[CATALOG].decode('utf-8').replace('\r\n', '\n')
    assert old_catalog.split('  sprites:\n', 1)[0] == new_catalog.split('  sprites:\n', 1)[0]
    pattern = r'  - sourcePath: ([^\n]+)\n    sprite: \{fileID: 21300000, guid: ([a-f0-9]{32}), type: 2\}'
    old_bindings, new_bindings = re.findall(pattern, old_catalog), re.findall(pattern, new_catalog)
    assert new_bindings[:len(old_bindings)] == old_bindings
    assert set(new_bindings[len(old_bindings):]) == {(plan['aliases'][row['expected']['name']], row['guid']) for row in native['sprites']}
    changes[GENERATOR] = (work / 'current-inventory-sprite-generator.py').read_bytes().replace(b'\r\n', b'\n')
    replacements = dict(changes)
    installed_native = []
    for kind in ('sprites', 'textures'):
        for row in native[kind]:
            path = 'unity/Assets/Official/Inventory/NativeSprites/high-rank-' + row['guid'] + '.asset'
            for suffix, field in (('', 'sha256'), ('.meta', 'meta_sha256')):
                target = path + suffix
                assert not (ROOT / target).exists()
                content = (tested / Path(target).relative_to('unity')).read_bytes()
                assert sha(content) == row[field]
                if suffix == '.meta':
                    content = content.replace(b'\r\n', b'\n')
                replacements[target] = content
            installed_native.append((kind, path, row))
    assert len(installed_native) == 18
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    guarded = set(candidate_files + [GENERATOR, INVENTORY_PROOF, QUERY_PROOF, *MONSTER_PROOFS])
    assert not dirty.intersection(guarded), sorted(dirty.intersection(guarded))
    assert not (ROOT / RECEIPT).exists()
    originals = {path: (ROOT / path).read_bytes() for path in guarded}
    for path in MONSTER_PROOFS:
        doc = json.loads(originals[path])
        if 'output' in doc:
            assert doc['output']['sha256'] == sha(originals[MONSTER])
            doc['output']['sha256'] = sha(changes[MONSTER])
        else:
            output = next(v for v in doc['outputs'] if v['path'] == MONSTER)
            assert output['sha256'] == sha(originals[MONSTER])
            output['sha256'] = sha(changes[MONSTER])
        replacements[path] = json_bytes(doc, originals[path])
    bag_proof = json.loads(originals[QUERY_PROOF])
    assert bag_proof['outputs'][QUERY] == sha(originals[QUERY])
    bag_proof['outputs'][QUERY] = sha(changes[QUERY])
    bag_proof['additional_current_items'] = {'source': RECEIPT, 'ids': [9560, 9561, 9575, 9576]}
    replacements[QUERY_PROOF] = json_bytes(bag_proof, originals[QUERY_PROOF])
    inv_proof = json.loads(originals[INVENTORY_PROOF])
    for output in inv_proof['outputs']:
        path = output['path']
        if path in (SPRITE_MAP, CATALOG):
            assert output['sha256'] == sha(originals[path]) or output.get('sha256_lf') == sha(originals[path].replace(b'\r\n', b'\n'))
            output['sha256'] = sha(changes[path])
            output['sha256_lf'] = sha(changes[path].replace(b'\r\n', b'\n'))
    resources = {}
    for kind, path, row in installed_native:
        native_row = dict(row, path=path, meta_sha256=sha(replacements[path + '.meta']))
        if kind == 'sprites':
            native_row['expected'] = dict(row['expected'], path=path)
        entry = {'path': str(Path(path).relative_to('unity')).replace('\\', '/'), 'native': native_row}
        if kind == 'sprites':
            name = row['expected']['name']
            alias = plan['aliases'][name]
            entry.update(alias=alias, guid=row['guid'])
            inv_proof['aliases'].append(entry)
            resources['res://assets/official/sprites/' + alias] = dict(bundle=row['source']['bundle'],
                path_id=row['source']['path_id'], object=name, manifest=current_version())
        else:
            inv_proof['textures'].append(entry)
        for suffix in ('', '.meta'):
            content = replacements[path + suffix]
            inv_proof['outputs'].append({'path': path + suffix, 'sha256': sha(content),
                                         'sha256_lf': sha(content.replace(b'\r\n', b'\n'))})
    inv_proof['additional_native_source'] = RECEIPT
    replacements[INVENTORY_PROOF] = json_bytes(inv_proof, originals[INVENTORY_PROOF])
    outputs = [{'path': path, 'sha256': sha(raw), 'sha256_lf': sha(raw.replace(b'\r\n', b'\n'))}
               for path, raw in sorted(changes.items())]
    outputs += [{'path': path, 'sha256': sha(replacements[path]),
                 'sha256_lf': sha(replacements[path].replace(b'\r\n', b'\n'))} for _, path, _ in installed_native]
    receipt = {'manifest': current_version(), 'apk_sha256': candidate['apk_sha256'],
               'reward_tables': candidate['inputs'], 'item_table': source_items,
               'rule_ids': candidate['rule_ids'], 'added_rule_rows': candidate['added_rows'],
               'equipment_packages': candidate['random_packages'], 'resources': resources,
               'operation': 'Use original high-rank reward rows and weighted equipment pools. The user confirmed local expansion into equipment instances; bind only the resulting inventory and map award assets.',
               'outputs': outputs,
               'installer': {'path': Path(__file__).relative_to(ROOT).as_posix(), 'sha256': sha(Path(__file__).read_bytes())}}
    replacements[RECEIPT] = json_bytes(receipt)
    assert all((ROOT / p).read_bytes() == raw for p, raw in originals.items())
    for path, raw in replacements.items():
        (ROOT / path).write_bytes(raw)
    print('Installed verified high-rank reward closure:', len(outputs), 'outputs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--result', required=True, type=Path)
    parser.add_argument('--reward-result', required=True, type=Path)
    args = parser.parse_args()
    install(args.work, args.result, args.reward_result)
