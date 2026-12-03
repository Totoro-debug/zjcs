"""Compile original probability methods against independent storage/query fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_item_source_reward_probabilities import methods


def prepare(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation directory')
    source = OfficialSource()
    (probability, valid), selector, consumed = methods(source, reference=True)
    parts = ['using System; using System.Collections.Generic;', 'namespace ItemSourceRewardOriginal {',
             'public sealed partial class RewardRuleInfoParser {', probability, '}',
             'public static class ItemInfoManager {', valid, '}',
             '''public class MutableWeightRandomSelector<T> {
protected int mTotalWeight;
protected List<int> mWeights, mPrefixSumWeights;
protected List<T> mElements;
public int Count => mElements.Count;''', selector, '}',
             (ROOT / 'scripts/fixtures/item_source_reward_reference_ports.cs').read_text('utf-8-sig'), '}']
    raw = ('\n'.join(parts) + '\n').encode()
    (work / 'OriginalItemSourceRewardProbabilities.cs').write_bytes(raw)
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/prepare_item_source_reward_probabilities.py',
                 ROOT / 'scripts/fixtures/item_source_reward_reference_ports.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work / 'reward-probability-reference.json').write_text(json.dumps(dict(inputs=inputs,
        output_sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
