"""Migrate original regular-achievement prefix claims and successful response order."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource,ROOT
from prepare_pet_score_chest_preview import original_method
from prepare_achievement_segments import generate as segments

TEMPLATE=ROOT/'scripts/templates/achievement_rules/AchievementRewardPorts.cs'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/AchievementRules/OfficialAchievementRewards.cs'
RECEIPT=ROOT/'assets/reference/achievement-rewards-source-manifest.json'
RECORD_METHODS=('public bool IsCanGetReward(', 'public bool IsAlreadyGotReward(', 'public bool IsAnyCanGetReward(',
    'public bool TryAddGotRewardByIndex(', 'public bool TrySetCanRewardsMaxIndex(')
PLAYER_METHODS=('public bool IsCanGetAchievementReward(', 'public bool IsAlreadyGotAchievementReward(',
    'public bool IsAnyCanGetAchievementReward(List<AchievementDataKey>',
    'public bool IsAnyCanGetAchievementReward(AchievementDataKey',
    'public bool TryGetCanGetAchievementRewardMaxIndex(', 'public int TryRecordAlreadyGotAchievementReward(',
    'public void FireOnRecordAlreadyGotAchievementRewardBatch(', 'public void FireOnUpdateAchievementData(',
    'public void RecordAchievementRewardByMaxIndex(', 'public void RecordAchievementRewardByDict(',
    'public bool TryResetAchievementGroupRecord(')

def sha(raw):return hashlib.sha256(raw).hexdigest()

def build(source,oracle=False):
    base=source.prepared_path/'official-code/common-source'
    paths=[base/'Common'/name for name in ('Player.cs','PlayerAchievement.cs','PlayerAchievementRecordDataWrap.cs','AchievementRecordData.cs')]
    paths.append(base/'PlayerServiceProxyImpl.cs');source.verify_code_files(paths)
    text={p.stem:p.read_text('utf-8-sig') for p in paths};methods={}
    def extract(owner,signatures):
        result=[]
        for signature in signatures:
            body=original_method(text[owner],signature);methods[owner+':'+signature]=sha(body.encode());result.append(body)
        return '\n\n'.join(result)
    records=extract('PlayerAchievementRecordDataWrap',RECORD_METHODS)
    group=extract('PlayerAchievement',('public PlayerAchievementRecordDataWrap GetGroupRecord(',))
    player=extract('Player',PLAYER_METHODS)
    response=extract('PlayerServiceProxyImpl',('private static void TryRecordAcheievement(',))
    if not oracle:
        player=player.replace('Parsers.Instance.AchievementRawInfoParser','parser')
        for name in ('dataKey','result'):
            player=player.replace(name+'.GroupId','parser.GetAchievementKeyToGroup('+name+')')
    response=response.replace('private static void TryRecordAcheievement(', 'public void ApplySuccessfulClaimResponse(')
    response=response.replace('MeManager.MainPlayer.', '')
    response=response.replace('Parsers.GameSettings.AchievementTypeListForShowAllInfosInSameType', 'showAllInSameType')
    if not oracle:
        response=response.replace('Parsers.Instance.AchievementRawInfoParser','parser')
        response=response.replace('item.GroupId','parser.GetAchievementKeyToGroup(item)')
    result=TEMPLATE.read_text('utf8').replace('/*RECORD_METHODS*/',records).replace('/*GET_GROUP*/',group)
    result=result.replace('/*PLAYER_METHODS*/',player).replace('/*RESPONSE_METHOD*/',response)
    result=result.replace('/*ORACLE_OWNER*/','Parsers.Instance.AchievementRawInfoParser=parser;' if oracle else '')
    if oracle:result=result.replace('Zjcs.Official.AchievementRules','AchievementSegmentsOracle')
    if not oracle and ('Parsers.' in result or '.GroupId' in result):raise ValueError('Unbound achievement reward parser owner')
    return ('\n'.join(line.rstrip() for line in result.splitlines())+'\n').encode(),paths,methods

def prepare(check=False,oracle=None):
    source=OfficialSource();raw,paths,methods=build(source,oracle is not None)
    if oracle:
        original,_=segments(source,True)
        original=original.replace(b'public abstract AchievementType AchievementType { get; }',
            b'public abstract AchievementType AchievementType { get; }\n    public int GroupId=>Parsers.Instance.AchievementRawInfoParser.GetAchievementKeyToGroup(this);')
        oracle.parent.mkdir(parents=True,exist_ok=True);oracle.write_bytes(raw)
        oracle.with_name('OriginalAchievementSegments.cs').write_bytes(original);return
    outputs={DEST:raw,Path(str(DEST)+'.meta'):('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:achievement-rewards').hexdigest()+'\nMonoImporter:\n  externalObjects: {}\n').encode()}
    inputs=paths+[Path(__file__),TEMPLATE,ROOT/'scripts/prepare_achievement_segments.py',
        ROOT/'scripts/fixtures/achievement_rewards_validation.cs',ROOT/'scripts/test_achievement_rewards.ps1']
    dependency=ROOT/'assets/reference/achievement-segments-source-manifest.json'
    record=dict(manifest=source.version,inputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in inputs},methods=methods,
        dependencies={dependency.relative_to(ROOT).as_posix():sha(dependency.read_bytes())},
        outputs={p.relative_to(ROOT).as_posix():sha(data) for p,data in outputs.items()},
        adaptations=['Original contiguous reward prefix, missing/not-ready errors, count semantics and notification order retained.',
            'Explicit parser lookup replaces singleton key.GroupId and parser accesses; local host owns durable transaction and progress producers.',
            'Successful same-type callback keeps original dictionary order and original count for each group; remaining count only controls the break.'])
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    previous=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,data in outputs.items():
        if path.exists() and path.read_bytes()==data:continue
        if check:raise ValueError('Achievement rewards source differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=previous.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent achievement reward edit: '+str(path))
    if not check:
        for path,data in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    print('Verified original achievement reward state and response methods:',len(methods),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--oracle',type=Path)
    args=parser.parse_args();prepare(args.check,args.oracle)
