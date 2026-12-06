"""Check selected fast-hang-up items against the actual award dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from stage_current_884_home_fast_hangup_rules import TEXTS

CATALOG = 'unity/Assets/Game/Resources/Home/OfficialHomeFastHangUpAssetCatalog.asset'
AWARD = 'unity/Assets/Game/Resources/Home/home-award-queue-data.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test(work, currency_work):
    work, currency_work = work.resolve(), currency_work.resolve()
    assert work.parent == currency_work.parent == (ROOT / 'output/validation').resolve()
    plan_path = work / 'home-fast-hangup-plan.json'
    plan = json.loads(plan_path.read_bytes())
    for path, digest in {**plan['inputs'], **plan['code_inputs']}.items():
        assert sha(ROOT / path) == digest, path
    payload = ROOT / plan['staged']['path']
    assert sha(payload) == plan['output']['sha256']
    rules = json.loads(payload.read_bytes())
    catalog = (ROOT / CATALOG).read_text('utf8')
    pattern = re.compile(r'(?m)^  - path: (.+)\n\s+assetGuid: ([0-9a-f]{32})\n'
                         r'\s+sprite: \{fileID: (\d+), guid: ([0-9a-f]{32}), type: \d+\}')
    entries = {path: (asset_guid, int(file_id), sprite_guid)
        for path, asset_guid, file_id, sprite_guid in pattern.findall(catalog)}
    assert entries and all(file_id for _, file_id, _ in entries.values())
    selected = rules['tables']['item']
    assert len(selected) == len(plan['selection']['item']) and [r['ClassId'] for r in selected] == plan['selection']['item']
    icons = {r['RawIcon'] for r in selected if not r['IconEffect']}
    assert icons <= entries.keys(), ('Unbound selected item icons', sorted(icons - entries.keys()))
    guid_map = {}
    with (currency_work / 'snapshot-guid-index.txt').open(encoding='utf8') as stream:
        for line in stream:
            path, guid = line.rstrip('\n\r').rsplit(':guid: ', 1)
            guid_map[guid] = path[:-5].replace('\\', '/')
    project = work / 'focused-unity'
    for icon in icons:
        sprite_guid = entries[icon][2]
        assert sprite_guid in guid_map and (project / guid_map[sprite_guid]).is_file(), icon
    texts = json.loads((ROOT / TEXTS).read_bytes())
    text_values = {row['key']: row['text'] for row in texts['texts']}
    assert len(text_values) == len(texts['texts'])
    assert {'item_' + str(row['ClassId']) + '_name' for row in selected} <= text_values.keys()
    award = json.loads((ROOT / AWARD).read_bytes())
    experience, = [row for row in selected if row['ClassId'] == 50]
    fields = ('ClassId', 'Quality', 'ItemType', 'Rank', 'RawIcon', 'IconEffect', 'CanOverlap')
    assert all(experience[field] == award['item'][field] for field in fields)
    award_texts = {row['key']: row['text'] for row in award['texts']}
    assert all(award_texts[key] == text_values[key] for key in award_texts.keys() & text_values.keys())
    assert isinstance(rules['tables']['game_settings']['IgnoreShowAwardId'], list)
    assert {'Green', 'White', 'TextColorConfig'} <= rules['globalColors'].keys()
    receipt = dict(plan_sha256=sha(plan_path), candidate_sha256=sha(payload),
        inputs={path: sha(ROOT / path) for path in (CATALOG, AWARD, TEXTS)},
        selected_items=len(selected), selected_icons=len(icons),
        result='Existing reward items, icon bindings, names, XP definition and shared texts agree')
    (work / 'fast-hangup-bindings-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8', newline='\n')
    print(receipt['result'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--currency-work', required=True, type=Path)
    args = parser.parse_args()
    test(args.work, args.currency_work)
