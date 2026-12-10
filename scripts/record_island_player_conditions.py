"""Pin the current source semantics of island HP and equipped-count conditions."""
import hashlib
import json
from pathlib import Path
from official_source import OfficialSource, ROOT


def fragment(path, begin, end):
    text = (ROOT / path).read_text('utf8')
    offset = text.index(begin)
    value = text[offset:text.index(end, offset)]
    return dict(path=path, begin=begin, end=end, normalized_sha256=hashlib.sha256(value.encode()).hexdigest())


def main():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source/Common'
    names = ('HpPercentCondition', 'HoldEquipCondition', 'HoldSkillCondition', 'Formula',
        'LevelCondition', 'SubRankCondition', 'StoryCountCondition')
    inputs = source.verify_code_files([code / (name + '.cs') for name in names])
    if 'EquipManager.Values.Count((PlayerEquip it) => it.ItemIndex != 0)' not in (code / 'HoldEquipCondition.cs').read_text('utf-8-sig'):
        raise ValueError('Review changed original equipped-equipment count')
    if 'Math.Max(num2, num)' not in (code / 'HoldSkillCondition.cs').read_text('utf-8-sig'):
        raise ValueError('Review changed original per-plan maximum skill count')
    directory = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/'
    receipts = [fragment(directory + 'OfficialMainlineMapRuntime.Data.cs',
        '        private float QueryPlayerHpPercent()', '\n        private bool IsStoryTagCompleted('),
        fragment(directory + 'Map13OfflinePlayerConditionEvaluator.cs',
        '                case "HpPercentCondition":', '\n                default:'),
        fragment(directory + 'Map13OfflinePlayerConditionEvaluator.cs',
        '        private static bool CompareFloat(', '\n    }')]
    receipt = dict(manifest=source.version, verified_code=inputs, adapter_fragments=receipts,
        tools={Path(__file__).relative_to(ROOT).as_posix(): hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        operation='Use actual player HP, nonzero equipped-equipment identities and the maximum matching equipped-skill count in one plan. '
            'Keep original count thresholds and float Equals/CompareTo semantics; inventory counts and approximate float equality are not substituted.')
    (ROOT / 'assets/reference/official-map/island-player-conditions-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    main()
