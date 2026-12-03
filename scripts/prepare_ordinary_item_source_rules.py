"""Migrate all seven original ordinary item-source handlers through explicit parser/profile ports."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_item_detail_native import enum_names
from prepare_treasure_item_sources import write_output
from prepare_treasure_properties import logs

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources'
RECEIPT = ROOT / 'assets/reference/ordinary-item-source-rules-source-manifest.json'
KINDS = ('QuickBuy', 'FurnitureHangUp', 'DelegateTask', 'NormalMaterial', 'ItemMerge', 'FantasyLadder', 'MapResource')


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source/Common'
    consumed = []
    outputs = {}

    def read(name):
        path = code / (name + '.cs')
        consumed.append(path)
        return path.read_text('utf-8-sig')

    enums = (
        ('FunctionType', 'ItemSourceFunctionType', {'ItemMerge', 'DemonBattlefield', 'Bagualu', 'Map', 'Task'}),
        ('ConditionDataType', 'ItemSourceConditionDataType', {'PlayerLevel', 'PlayerSubRank', 'PlayerMapClassId'}),
        ('MaterialDungeonType', 'ItemSourceMaterialDungeonType', None),
        ('MapRegionStatus', 'ItemSourceMapRegionStatus', None),
    )
    for original, target, wanted in enums:
        read(original)
        values = enum_names(code / (original + '.cs'))
        members = [(value, name) for value, name in values.items() if wanted is None or name in wanted]
        if wanted is not None and {name for _, name in members} != wanted:
            raise ValueError('Original source enum changed: ' + original)
        body = '\n'.join('        ' + name + ' = ' + str(value) + ',' for value, name in members)
        outputs[DEST / (target + '.cs')] = ('namespace Zjcs.Official.ItemSources\n{\n    public enum ' + target + '\n    {\n' + body + '\n    }\n}\n').encode()

    for kind in KINDS:
        name = 'ItemSource' + kind + 'Handler'
        body = re.sub(r'(?m)^using [^\n]+\n', '', read(name)).replace('namespace Common;', '')
        temporary = bool(re.search(r'\benabled\s*=|return enabled;', body))
        if temporary:
            body = body.replace('bool enabled;', 'bool sourceResult;')
        body = logs(body, 'Tables')
        if temporary:
            body = re.sub(r'\benabled\b', 'sourceResult', body)
        body = body.replace('Player player', 'IItemSourcePlayer player')
        body = body.replace('player.IsFunctionLimit(', '((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(')
        body = body.replace('player.IsMapAccessible(', '((IItemSourceOrdinaryPlayer)player).IsMapAccessible(')
        body = body.replace('player.TryGetMapRegionVisibilityList(', '((IItemSourceOrdinaryPlayer)player).TryGetMapRegionVisibilityList(')
        body = body.replace('player.Level', '((IItemSourceOrdinaryPlayer)player).Level').replace('player.SubRank', '((IItemSourceOrdinaryPlayer)player).SubRank')
        for original, target, _ in enums:
            body = re.sub(r'\b' + original + r'\b', target, body)
        body = body.replace('QuickBuyInfo quickBuyInfo = Parsers.Instance.QuickBuyInfoParser.Get(', 'ItemSourceQuickBuyInfo quickBuyInfo = Original.GetQuickBuy(')
        body = body.replace('ItemSourceDataManager.Instance.TryGetAgent(', 'Original.TryGetConfigAgent(').replace('out ItemSourceConfigAgent agent', 'out IItemSourceConfigAgent agent')
        body = body.replace('FunctionLimitInfo functionLimitInfo = Parsers.Instance.FunctionLimitInfoParser.Get(', 'ItemSourceFunctionLimitInfo functionLimitInfo = Original.GetFunctionLimit(')
        body = body.replace('Parsers.Instance.MopUpDungeonInfoParser.GetUnlockDungeonHighestLevel(', 'Original.GetUnlockDungeonHighestLevel(')
        body = body.replace('Parsers.Instance.FurnitureInfoParser.Get(Parsers.GameSettings.BagualuItemId)', 'Original.GetFurniture(Original.BagualuItemId)')
        body = body.replace('Parsers.Instance.ItemMergeInfoParser.GetMaterials(', 'Original.GetMergeMaterials(').replace('ItemSourceDataManager.Instance.CanGet(', 'Original.CanGetItem(')
        body = body.replace('ItemMapLocationData', 'ItemSourceMapLocationData').replace('ItemMapLocationMapAreaData', 'ItemSourceMapAreaData')
        body = body.replace('Parsers.Instance.ItemMapLocationInfoParser.GetLocationInfos(', 'Original.Maps.GetLocationInfos(')
        body = body.replace('ICondition.DataHub', 'ItemSourceRewardDataHub')
        body = body.replace('static bool CanReward(', 'bool CanReward(')
        body = body.replace('RewardRuleInfoParser rewardRuleInfoParser = Parsers.Instance.RewardRuleInfoParser;', 'IItemSourceMapTables rewardRuleInfoParser = Original.Maps;')
        body = body.replace('MapUtils.MapCompareToAndReturnOrder(', 'Original.Maps.MapCompareToAndReturnOrder(')
        body = body.replace('MapRegionInfoParser mapRegionInfoParser = Parsers.Instance.MapRegionInfoParser;', 'IItemSourceMapTables mapRegionInfoParser = Original.Maps;')
        body = body.replace('MapRegionInfo byArea', 'ItemSourceRegionInfo byArea')
        at = body.index('{') + 1
        body = body[:at] + '\n        readonly IItemSourceOrdinaryTables Original;\n        public ' + name + '(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }\n' + body[at:]
        if any(token in body for token in ('Parsers.', 'MapUtils.', 'ItemSourceDataManager.', 'GLogger', 'Log.Error')):
            raise ValueError('Unbound original ordinary-source rule: ' + name)
        outputs[DEST / (name + '.cs')] = ('using System;\nusing System.Collections.Generic;\nnamespace Zjcs.Official.ItemSources\n{\n' + body + '\n}\n').encode()

    for path in list(outputs):
        guid = hashlib.md5(('zjcs:ordinary-item-source-rules:' + path.name).encode()).hexdigest()
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + guid + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/prepare_treasure_properties.py', ROOT / 'scripts/prepare_pet_item_detail_native.py',
                 ROOT / 'scripts/prepare_ordinary_item_source_reference.py', ROOT / 'scripts/test_ordinary_item_source_rules.ps1',
                 ROOT / 'scripts/fixtures/ordinary_item_source_reference_ports.cs', ROOT / 'scripts/fixtures/ordinary_item_source_rules_validation.cs',
                 DEST / 'ItemSourceOrdinaryPorts.cs', DEST / 'ItemSourceOrdinaryPorts.cs.meta', DEST / 'ItemSourceRulePorts.cs', DEST / 'ItemSourceHandler.cs',
                 ROOT / 'docs/character/inventory.md'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    outputs[RECEIPT] = (json.dumps(dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest() for path, raw in outputs.items()},
        scope='Original common availability and merge-source CanGet methods for all seven ordinary-source types. '
              'Map accessibility, public-region search, reward-context supplies, positive-probability search and call order remain original. '
              'The actual parser/profile adapters, native source rows, navigation destinations and destination gameplay require separate integration.',
        adaptations=['Typed profile/parser boundaries replace original globals; original branches, exceptions, return values and query ordering remain.',
                     'A local map reward search captures the explicitly supplied parser instead of the original static global; no reward probabilities are approximated.',
                     'Register the seven handlers only for a table owner that supplies all original ordinary-source ports.']), ensure_ascii=False, indent=2) + '\n').encode()
    return outputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs = build()
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if args.check:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('Original ordinary-source rules differ: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another ordinary-source edit: ' + str(path))
            write_output(path, raw)
    print('ORDINARY_ITEM_SOURCE_RULES_VERIFIED')
