"""Port the original shared sequential achievement reward record methods."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/AchievementRules/OfficialAchievementRewardRecord.cs'
RECEIPT = ROOT / 'assets/reference/achievement-reward-records-source-manifest.json'


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source/Common'
    path = code / 'PlayerAchievementRecordDataWrap.cs'
    inputs = source.verify_code_files([path, code / 'AchievementRecordData.cs'])
    original = path.read_text('utf-8-sig')
    signatures = ('public bool IsCanGetReward(', 'public bool IsAlreadyGotReward(', 'public bool IsAnyCanGetReward(',
        'public bool TryAddGotRewardByIndex(', 'public bool TrySetCanRewardsMaxIndex(')
    methods = [original_method(original, name) for name in signatures]
    claim = methods[3]
    start = claim.index('\n\t\t\tGLoggerErrorInterpolatedStringHandler')
    end = claim.index('\n\t\t\treturn false;', start)
    claim = claim[:start] + '\n\t\t\treportError?.Invoke("Non-sequential achievement reward: player=" + playerId + ", next=" + (GotRewardMaxIndex + 1) + ", requested=" + index);' + claim[end:]
    methods[3] = claim
    text = ('// Original PlayerAchievementRecordDataWrap queries and sequential updates.\n'
        '// Mongo synchronization and diagnostics are supplied by the local owner.\n'
        'using System;\nnamespace Zjcs.Official.AchievementRules\n{\n'
        'public sealed class OfficialAchievementRewardRecord\n{\n'
        '    public int CanRewardsMaxIndex = -1, GotRewardMaxIndex = -1;\n'
        '    readonly Action<string> reportError;\n'
        '    public OfficialAchievementRewardRecord(Action<string> reportError = null) { this.reportError = reportError; }\n'
        + '\n'.join(methods) + '\n}\n}\n').encode('utf8')
    meta = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:official-achievement-reward-record').hexdigest() + '\n').encode()
    outputs = {DEST.relative_to(ROOT).as_posix(): text, DEST.relative_to(ROOT).as_posix() + '.meta': meta}
    for p in (Path(__file__), ROOT / 'scripts/prepare_pet_score_chest_preview.py'):
        inputs[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    receipt = (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={p: hashlib.sha256(raw).hexdigest() for p, raw in outputs.items()},
        scope='Original common achievement reward availability, sequential received-index updates and maximum-eligible-index changes. Mongo synchronization is replaced by explicit local save ownership; logging is adapted. No progress, rewards or claims are synthesized.'), ensure_ascii=False, indent=2) + '\n').encode('utf8')
    return outputs, receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    for name, raw in {**outputs, RECEIPT.relative_to(ROOT).as_posix(): receipt}.items():
        p = ROOT / name
        if args.check:
            if p.read_bytes() != raw: raise ValueError('Original achievement reward record changed: ' + name)
        else: p.write_bytes(raw)
    print('ACHIEVEMENT_REWARD_RECORDS_VERIFIED')
