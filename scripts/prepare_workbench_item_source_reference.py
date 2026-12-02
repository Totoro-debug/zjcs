"""Prepare unchanged source generators and the item-detail factory for workbench data comparison."""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT, OfficialSource


def prepare(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned workbench reference directory')
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    consumed = []

    def read(name, client=False):
        path = code / ('client-source' if client else 'common-source/Common') / (name + '.cs')
        if not path.is_file():
            path = code / 'common-source' / (name + '.cs')
        consumed.append(path)
        return path.read_text('utf-8-sig')

    pieces = ['using System; using System.Collections.Generic; using System.ComponentModel; using System.Linq; using Newtonsoft.Json.Linq;',
              'namespace WorkbenchItemOriginal {']
    names = ('ItemType', 'ItemSourceType', 'ItemUseEffectType', 'IItemSourceAgent', 'ItemSourceData', 'ItemSourceBlockData',
             'ItemSourceQuickBuyAgent', 'ItemSourceConfigAgent', 'ItemSourceItemMergeAgent', 'ItemSourceMapResourceAgent')
    for name in names:
        text = re.sub(r'(?m)^using [^\n]+\n|^namespace Common;\s*', '', read(name))
        pieces.append(text)
    factory = re.sub(r'(?m)^using [^\n]+\n', '', read('ItemDetailDialogFactory', client=True))
    pieces.append(factory)
    for name in sorted(set(re.findall(r'typeof\((\w+)\)', factory))):
        pieces.append('public class ' + name + ' {}')
    info = read('ItemInfo')
    getters = []
    for name in ('IsAppearance', 'IsHomeDecoration', 'IsAppearanceChest'):
        match = re.search(r'public bool ' + name + r' => [^;]+;', info)
        if not match:
            raise ValueError('Restore the original item factory property: ' + name)
        getters.append(match[0])
    ports = (ROOT / 'scripts/fixtures/workbench_item_source_reference_ports.cs').read_text('utf-8-sig')
    pieces.append(ports.replace('/*ORIGINAL_ITEM_FACTORY_PROPERTIES*/', '\n'.join(getters)))
    pieces.append('}')
    raw = ('\n'.join(pieces) + '\n').encode()
    (work / 'OriginalWorkbenchItemSources.cs').write_bytes(raw)
    from item_source_projection import verified_source_rows
    from prepare_treasure_item_sources import enum_names
    tables = json.loads((work / 'workbench-source-reference-tables.json').read_bytes())['tables']
    data = json.loads((ROOT / 'unity/Assets/Game/Resources/Treasure/workbench-item-details.json').read_bytes())
    wanted = {row['ClassId'] for row in data['Items']}
    common = code / 'common-source/Common'
    types = enum_names(common / 'ItemType.cs')
    sources = enum_names(common / 'ItemSourceType.cs')
    achievements = enum_names(common / 'AchievementType.cs')
    probes = []
    for name in ('ignore_before_map', 'duplicate_config_with_condition'):
        changed = copy.deepcopy(tables)
        if name == 'ignore_before_map':
            changed['game_settings']['IgnoreSourceItemIdList'].append(1)
        else:
            row = copy.deepcopy(next(row for row in changed['item_source'] if row['Id'] == 1 and row['ItemSourceType'] == next(key for key, value in sources.items() if value == 'DelegateTask')))
            row['BlockCondition'] = 510
            changed['item_source'].append(row)
        expected = verified_source_rows(changed, wanted, changed['game_settings'], types, sources, achievements)
        probes.append(dict(Name=name, Tables=changed, Expected=expected))
    probe_path = work / 'workbench-item-source-probes.json'
    probe_path.write_text(json.dumps(probes, ensure_ascii=False, separators=(',', ':')), 'utf8')
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/fixtures/workbench_item_source_reference_ports.cs',
                 work / 'workbench-source-reference-tables.json', probe_path, ROOT / 'scripts/item_source_projection.py'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work / 'workbench-item-source-reference.json').write_text(json.dumps(dict(inputs=inputs,
        output_sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', 'utf8', newline='\n')
    print('WORKBENCH_ITEM_SOURCE_REFERENCE_PREPARED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
