"""Migrate original source probability arithmetic and the selector methods it uses."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_treasure_properties import logs
from prepare_treasure_item_sources import write_output

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources'
RECEIPT = ROOT / 'assets/reference/item-source-reward-probabilities-source-manifest.json'


def methods(source, reference=False):
    code = source.prepared_path / 'official-code/common-source/Common'
    texts = {name: (code / (name + '.cs')).read_text('utf-8-sig') for name in
             ('RewardRuleInfoParser', 'WeightRandomSelector', 'MutableWeightRandomSelector', 'ItemInfoManager')}
    item_type = code / 'ItemType.cs'
    if not re.search(r'\bRandomReward\s*=\s*110\b', item_type.read_text('utf-8-sig')):
        raise ValueError('Review the original random reward item type')
    probability = original_method(texts['RewardRuleInfoParser'], 'public List<(int, double)> GetRewardItemsAndProbabilities(int ruleId, ICondition.DataHub')
    probability += '\n' + original_method(texts['RewardRuleInfoParser'], 'private static void RemoveInvalidItem(')
    valid = original_method(texts['ItemInfoManager'], 'public static bool IsItemValidByFilter(')
    selector = '\n'.join(original_method(texts[name], signature) for name, signature in (
        ('WeightRandomSelector', 'protected void CalcWeight('),
        ('WeightRandomSelector', 'public float GetRatioWeight('),
        ('MutableWeightRandomSelector', 'public MutableWeightRandomSelector()'),
        ('MutableWeightRandomSelector', 'public void Add('),
        ('MutableWeightRandomSelector', 'public void RemoveAt('),
        ('MutableWeightRandomSelector', 'public T GetItemAt('),
        ('MutableWeightRandomSelector', 'public int GetWeightAt(')))
    # Reference retains original symbol names and parser calls. Its globals are
    # storage/query-only fixtures, independent of the production substitutions.
    if not reference:
        probability = probability.replace('ItemInfoParser itemInfoParser = Parsers.Instance.ItemInfoParser;', 'IItemSourceRewardTables itemInfoParser = tables;')
        probability = probability.replace('RandomRewardInfoParser randomRewardInfoParser = Parsers.Instance.RandomRewardInfoParser;', 'IItemSourceRewardTables randomRewardInfoParser = tables;')
        probability = probability.replace('itemInfoParser.Get(', 'itemInfoParser.GetItem(')
        probability = probability.replace('RewardRuleInfo rewardRuleInfo = Get(', 'RewardRuleInfo rewardRuleInfo = tables.Get(')
        probability = probability.replace('ItemType.RandomReward', '110')
        for old, new in (('MutableWeightRandomSelector', 'ItemSourceRewardSelector'), ('RewardRuleInfo', 'ItemSourceRewardRule'),
                         ('ItemInfo', 'ItemSourceRewardItem'), ('IItemFilter', 'IItemSourceRewardFilter'),
                         ('ICondition.DataHub', 'ItemSourceRewardDataHub')):
            probability = probability.replace(old, new)
        probability = probability.replace('ItemSourceRewardItemManager.IsItemValidByFilter', 'IsItemValidByFilter')
        valid = valid.replace('ItemInfo', 'ItemSourceRewardItem').replace('IItemFilter', 'IItemSourceRewardFilter')
        selector = selector.replace('MutableWeightRandomSelector', 'ItemSourceRewardSelector')
    parts = [logs(part, 'Diagnostics' if reference else 'tables') for part in (probability, valid)]
    selector = logs(selector, 'Diagnostics' if reference else 'diagnostics')
    return parts, selector, [code / (name + '.cs') for name in texts] + [item_type]


def build():
    source = OfficialSource()
    (probability, valid), selector, consumed = methods(source)
    body = 'using System;\nusing System.Collections.Generic;\nnamespace Zjcs.Official.ItemSources\n{\n'
    body += '''public sealed class ItemSourceRewardProbabilities
{
    readonly IItemSourceRewardTables tables;
    public ItemSourceRewardProbabilities(IItemSourceRewardTables tables) { this.tables = tables ?? throw new ArgumentNullException(nameof(tables)); }
'''
    body += probability + '\n' + valid + '\n}\n'
    body += '''public class ItemSourceRewardSelector<T>
{
    readonly Action<string> diagnostics;
    protected int mTotalWeight;
    protected List<int> mWeights, mPrefixSumWeights;
    protected List<T> mElements;
    public int Count => mElements.Count;
    public ItemSourceRewardSelector(Action<string> report) : this() { diagnostics = report ?? throw new ArgumentNullException(nameof(report)); }
'''
    selector = selector.replace('diagnostics.ReportError(', 'ReportError(')
    body += selector + '\n    void ReportError(string method) { diagnostics?.Invoke(method); }\n}\n}\n'
    outputs = {DEST / 'ItemSourceRewardProbabilities.cs': body.encode()}
    for path in (DEST / 'ItemSourceRewardProbabilities.cs', DEST / 'ItemSourceRewardPorts.cs'):
        meta = Path(str(path) + '.meta')
        outputs[meta] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:item-source-probabilities:' + path.name).encode()).hexdigest()
                         + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/prepare_item_source_reward_reference.py',
                 ROOT / 'scripts/test_item_source_reward_probabilities.ps1',
                 ROOT / 'scripts/fixtures/item_source_reward_probabilities_validation.cs',
                 ROOT / 'scripts/fixtures/item_source_reward_reference_ports.cs',
                 DEST / 'ItemSourceRewardPorts.cs', ROOT / 'scripts/prepare_treasure_properties.py',
                 ROOT / 'scripts/prepare_pet_score_chest_preview.py', ROOT / 'docs/character/inventory.md'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    outputs[RECEIPT] = (json.dumps(dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest() for path, raw in outputs.items()},
        scope='Original reward probability aggregation, reverse filter removal and mutable weight selector arithmetic for item-source queries. '
              'Callers provide actual rule selection and package construction; this is not a drop quantity, draw or destination gameplay implementation.',
        adaptations=['Explicit table and data-hub boundaries replace global parsers; original branches and float/int operations remain.',
                     'Only selector methods reached by the probability query are included. Diagnostics are routed to the caller.']),
        ensure_ascii=False, indent=2) + '\n').encode()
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
                raise ValueError('Original source reward probabilities differ: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another probability edit: ' + str(path))
            write_output(path, raw)
    print('ITEM_SOURCE_REWARD_PROBABILITIES_VERIFIED')
