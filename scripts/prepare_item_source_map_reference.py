"""Compile original map availability, region selection and current reward methods."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_item_source_reward_probabilities import methods as reward_methods


def prepare(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation directory')
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    (probability, valid), selector, consumed = reward_methods(source, reference=True)
    parts = ['using System; using System.Collections.Generic; using System.Linq; using Newtonsoft.Json.Linq;',
             'namespace ItemSourceMapOriginal {']
    owners = (
        ('common-source/Common/Player.cs', 'public sealed partial class Player',
         ('public bool IsMapAccessible(', 'public void SetMapRegionStatus(',
          'public bool TryGetMapRegionVisibilityList(', 'public bool TryGetMapRegionStatusList(',
          'public MapRegionStatus GetMapRegionStatus(', 'public bool TryFindItemMapAndAreaInfo(',
          'public bool TryGetMaxPublicArea(', 'public bool CanGetItemFromMapLocation(')),
        ('common-source/MapUtils.cs', 'public static class MapUtils',
         ('public static int MapCompareToAndReturnOrder(int curMapClassId, int curMapOrder,',)),
        ('common-source/Common/MapWorldInfo.cs', 'public sealed partial class MapWorldInfo',
         ('public override MapRegionStatus MapDefaultRegionStatus',)),
        ('common-source/Common/MapWorldActivedCondition.cs', 'public sealed partial class MapWorldActivedCondition',
         ('public override bool IsMet(',)),
        ('common-source/Common/MapRegionInfoParser.cs', 'public sealed partial class MapRegionInfoParser',
         ('public MapRegionInfo GetByArea(',)),
        ('common-source/Common/RandomRewardInfoParser.cs', 'public sealed partial class RandomRewardInfoParser',
         ('public MutableWeightRandomSelector<ItemInfo> GetItemListByPackage(int id,',
          'public Dictionary<ItemInfo, int> GetRandomItemWeight(')),
        ('common-source/Common/RewardRuleInfoParser.cs', 'public sealed partial class RewardRuleInfoParser',
         ('public RewardRuleInfo Get(int id, ICondition.DataHub',)))
    for relative, owner, signatures in owners:
        path = code / relative
        consumed.append(path)
        text = path.read_text('utf-8-sig')
        parts.extend((owner + ' {', '\n'.join(original_method(text, signature) for signature in signatures), '}'))
    parts.extend(('public sealed partial class RewardRuleInfoParser {', probability, '}',
        'public sealed partial class ItemInfoManager {', valid, '}',
        '''public class MutableWeightRandomSelector<T> {
protected int mTotalWeight;
protected List<int> mWeights, mPrefixSumWeights;
protected List<T> mElements;
public int Count => mElements.Count;''', selector, '}',
        (ROOT / 'scripts/fixtures/item_source_map_reference_ports.cs').read_text('utf-8-sig'), '}'))
    raw = ('\n'.join(parts) + '\n').encode()
    (work / 'OriginalItemSourceMapRuntime.cs').write_bytes(raw)
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/prepare_item_source_reward_probabilities.py',
                 ROOT / 'scripts/fixtures/item_source_map_reference_ports.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work / 'map-runtime-reference.json').write_text(json.dumps(dict(inputs=inputs,
        output_sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
