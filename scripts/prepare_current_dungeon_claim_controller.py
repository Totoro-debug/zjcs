"""Port current settlement claim controls across explicit local services."""
import argparse
import json
from pathlib import Path
import re
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_unity_story_playable_runtime import logging_adapter

DIRECTORY=ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI'


def controller_source():
    config=OfficialSource();source=config.prepared_path/'official-code/client-source/DailyDungeonCostMoneyContent.cs'
    config.verify_code_files([source]);text=source.read_text('utf-8-sig');text,_=logging_adapter(text)
    text=text.replace('Official playable diagnostic','Official dungeon claim diagnostic')
    for namespace in ('Common','Framework','Framework.DependencyInjection','Framework.Logging','Framework.Logging.InterpolatedStringHandler','MessagePipe','R3'):
        text=text.replace('using '+namespace+';\n','')
    text='using Zjcs.Official.WorldUI;\n'+text
    for before,after in (
        ('StateSwitcher<','WorldStateSwitcher<'),('MultiLanguageText','WorldMultiLanguageText'),
        ('DailyDungeonBattleInfo','DailyDungeonClaimBattleInfo'),('PlayerFightResultDailyDungeonDataWrap','DailyDungeonClaimResultInfo'),
        ('LanguageUtils.TextKeyArgWrap','DailyDungeonClaimTextArgs'),('ConfirmDialog dialog','IDailyDungeonClaimConfirmDialog dialog'),
        ('ConfirmDialog go','IDailyDungeonClaimConfirmDialog go'),('WindowManager.Instance.Popup','Host.PopupConfirmDialog'),
        ('MeManager.MainPlayer','Host.Player'),('Player mainPlayer =','IDailyDungeonClaimPlayer mainPlayer ='),
        ('Host.Player.DailyDungeonData.ResultData.IsEnd','Host.Player.IsResultEnded'),
        ('TimeManager.Instance.GetDateTime()','Host.Now'),('TimeUtils.IsSameDay','Host.IsSameDay'),
        ('Parsers.GameSettings.DailyDungeonSetting.DailyDungeonDailyFreeCount','Host.DailyFreeCount'),
        ('DailyDungeonUtils.TryPopupBuyCountDialog()','Host.PopupBuyCountDialog()'),
        ('IPlayerBenefitUpdateEvent data','object data'),('IEnterNewDay _','object _')):
        text=text.replace(before,after)
    text=text.replace('\tprivate DisposableBag mEventDisposable;\n','')
    start=text.index('\t[Inject]');end=text.index('\tpublic bool IsAlreadyGetReward',start)
    text=text[:start]+'\tpublic IDailyDungeonClaimHost Host { get; set; }\n\n'+text[end:]
    start=text.index('\tprivate void OnEnable()');end=text.index('\tprivate void OnPlayerBenefitUpdate',start)
    text=text[:start]+'''\tprivate void OnEnable()
\t{
\t\tHost.BenefitsUpdated += OnPlayerBenefitUpdate;
\t\tHost.NewDayEntered += OnEnterNewDay;
\t\tHost.Player.OnUpdateDailyDungeonRemainCount += MainPlayer_OnUpdateDailyDungeonCount;
\t}

\tprivate void OnDisable()
\t{
\t\tHost.BenefitsUpdated -= OnPlayerBenefitUpdate;
\t\tHost.NewDayEntered -= OnEnterNewDay;
\t\tif (Host.Player != null)
\t\t{
\t\t\tHost.Player.OnUpdateDailyDungeonRemainCount -= MainPlayer_OnUpdateDailyDungeonCount;
\t\t}
\t\tmIsReceiving = false;
\t}

'''+text[end:]
    before='ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerDailyDungeonGetRewardPrivateMap().OnSuccess += (PlayerDailyDungeonGetRewardResponse ob) =>'
    assert text.count(before)==1;text=text.replace(before,'Host.ClaimPrivate(() =>')
    before='\t\t\t};\n\t\t}\n\t\telse if (!TryReceiveReward())';assert text.count(before)==1
    text=text.replace(before,'\t\t\t});\n\t\t}\n\t\telse if (!TryReceiveReward())')
    pattern=r'ServiceProxyBase<PlayerServiceProxyImpl>\.Instance\.OperPlayerDailyDungeonGetReward\(new PlayerDailyDungeonGetRewardRequest\s*\{\s*Times = maxAwardTimes\s*\}\)\.OnComplete \+= \(PlayerDailyDungeonGetRewardResponse ob, int err\) =>'
    text,count=re.subn(pattern,'Host.Claim(maxAwardTimes, (int err) =>',text);assert count==1
    before='\t\t\t\t\t};\n\t\t\t\t}';assert text.count(before)==1;text=text.replace(before,'\t\t\t\t\t});\n\t\t\t\t}')
    text=re.sub(r'BroadcastManager.Instance.SystemMsg\(LanguageManager.Instance.GetText\(("[^"\n]+")\)\)',r'Host.SystemMessage(\1)',text)
    assert not any(token in text for token in ('ServiceProxyBase','DisposableBag','ISubscriber','GLogger','MeManager','WindowManager','TimeUtils.','Parsers.'))
    start=text.index('public class DailyDungeonCostMoneyContent')
    text=text[:start]+'namespace Zjcs.Official.DungeonSettlementUI\n{\n'+text[start:].rstrip()+'\n}\n'
    return source,text


def generate():
    DIRECTORY.mkdir(exist_ok=True);source,text=controller_source()
    (DIRECTORY/'DailyDungeonCostMoneyContent.cs').write_bytes(text.encode())
    config=OfficialSource();enum_source=config.prepared_path/'official-code/common-source/Common/DailyDungeonDifficulty.cs';config.verify_code_files([enum_source])
    enum=enum_source.read_text('utf-8-sig').replace('namespace Common;','namespace Zjcs.Official.DungeonSettlementUI\n{').rstrip()+'\n}\n'
    (DIRECTORY/'DailyDungeonDifficulty.cs').write_bytes(enum.encode())
    assembly=dict(name='Zjcs.Official.DungeonSettlementUI',rootNamespace='Zjcs.Official.DungeonSettlementUI',references=['Unity.ugui','Zjcs.Official.WorldUI'],autoReferenced=True)
    (DIRECTORY/'Zjcs.Official.DungeonSettlementUI.asmdef').write_bytes((json.dumps(assembly,indent=2)+'\n').encode())
    for path in [DIRECTORY,*DIRECTORY.glob('*')]:
        if path.suffix=='.meta':continue
        meta=Path(str(path)+'.meta')
        if meta.exists():continue
        raw='fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-claim:'+path.relative_to(ROOT).as_posix()).hex+'\n'
        if path.is_dir():raw+='folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
        meta.write_bytes(raw.encode())
    print('Generated current claim controller with original branches and explicit local services.',flush=True)


def verify():
    source,text=controller_source();port=DIRECTORY/'DailyDungeonCostMoneyContent.cs'
    if port.read_text('utf-8-sig')!=text:raise ValueError('Current claim controller differs from the reviewed official-source transformation')
    config=OfficialSource();enum_source=config.prepared_path/'official-code/common-source/Common/DailyDungeonDifficulty.cs'
    clock_source=config.prepared_path/'official-code/common-source/Common/TimeUtils.cs';config.verify_code_files([enum_source,clock_source])
    expected=enum_source.read_text('utf-8-sig').replace('namespace Common;','namespace Zjcs.Official.DungeonSettlementUI\n{').rstrip()+'\n}\n'
    enum_port=DIRECTORY/'DailyDungeonDifficulty.cs'
    if enum_port.read_text('utf-8-sig')!=expected:raise ValueError('Current original difficulty enum changed')
    return dict(original=identity(source),port=identity(port),generator=identity(Path(__file__).resolve()),
        difficulty=dict(original=identity(enum_source),port=identity(enum_port)),clock_contract=identity(clock_source),
        host=identity(DIRECTORY/'IDailyDungeonClaimHost.cs'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify();print('Verified complete current claim controller source transformation.')
    else:generate()
