"""Stage complete current speed-view scripts for native prefab binding."""
import argparse
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory


DEST=ROOT/'unity/Assets/Game/Runtime/Official/BattleSpeedUI'
CLIENT=('FightMainPanelItem','FightMainPanelSpeedUI','FightMainPanelSpeedModule','GameSpeedRedDotItem','PlayerUIBase','RedDotItemBase')
FRAMEWORK=('StateAnimatorConfig','StateAnimatorData')
ENUMS=('StageType','PlayerFightState','FightCreateModeType','GamePlayModeType')
COMMON=('DoubleUtils','GameSpeedExtensions')


def port(text,name):
    text=re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
    text=re.sub(r'^using (?!System(?:[.;])|UnityEngine(?:[.;]))[^\n]+;\n','',text,flags=re.M)
    text=re.sub(r'^namespace Common;\n','',text,flags=re.M)
    text=re.sub(r'^\s*\[Inject\]\n','\n',text,flags=re.M)
    if name in ('FightMainPanelSpeedUI','FightMainPanelSpeedModule','PlayerUIBase','ButtonSound'):
        text=re.sub(r'(public class '+name+r'[^\n]+)\n\{',r'\1, IBattleSpeedBound\n{\n\tpublic IBattleSpeedServices SpeedServices { protected get; set; }',text,count=1)
    text=text.replace('StateSwitcher<bool>','Zjcs.Official.World.NativeLabelUI.StateSwitcher<bool>')
    if name=='ButtonSound':
        text=re.sub(r'\bEvent\b','BattleSpeedEventValue',text)
        text=text.replace('clickEvent.Post(((Component)this).gameObject)', 'clickEvent.Post(((Component)this).gameObject, SpeedServices.Audio)')
    text=text.replace('switch (parameterType - 1)','switch ((int)parameterType - 1)')
    text=text.replace('private IGamePlayManager mGamePlayManager { get; set; }',
        'public IBattleSpeedGamePlayManager mGamePlayManager { private get; set; }')
    text=text.replace('private TipDotSystem TipDotSystem { get; set; }',
        'public IBattleSpeedTipDotSystem TipDotSystem { private get; set; }')
    text=text.replace('TipDotSystem tipDotSystem = TipDotSystem;','IBattleSpeedTipDotSystem tipDotSystem = TipDotSystem;')
    text=text.replace('protected IFightRootProxy mFightRoot { get; set; }',
        'public IBattleSpeedFightRoot mFightRoot { protected get; set; }')
    text=text.replace('myGame.Component','((IBattleSpeedFightComponent)myGame.Component)')
    text=text.replace('fight.Component','((IBattleSpeedFightComponent)fight.Component)')
    text=text.replace('mFightRoot.StageInfo','SpeedServices.FightRoot.StageInfo')
    text=text.replace('Parsers.Instance.StageInfoParser','SpeedServices.Stages')
    text=text.replace('Parsers.Instance.GamePlayModeInfoParser','SpeedServices.Modes')
    text=text.replace('Parsers.GameSettings','SpeedServices.Settings')
    text=text.replace('MeManager.MainPlayer','SpeedServices.MainPlayer').replace('MeManager.MainTeam','SpeedServices.MainTeam').replace('MeManager.Instance','SpeedServices.Players')
    text=text.replace('IsFunctionLimit(FunctionType.BattleAccelerate)','IsBattleAccelerateLimited()')
    text=text.replace('LanguageUtils.GetLimitTextWrap(FunctionType.BattleAccelerate)','SpeedServices.Language.GetBattleAccelerateLimitText()')
    text=text.replace('LanguageManager.Instance','SpeedServices.Language')
    text=text.replace('BroadcastManager.Instance','SpeedServices.Messages').replace('BroadcastManager.ShowErrText','SpeedServices.Messages.ShowErrText')
    text=text.replace('ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerGameChangeSpeed','SpeedServices.Requests.ChangeSpeed')
    text=text.replace('FightConst.sMaxSpeed','SpeedServices.MaxSpeed')
    text=text.replace('GameSpeedExtensions.GetRealTeamGameSpeed','BattleSpeedExtensions.GetRealTeamGameSpeed')
    text=text.replace('key.BlackboardDataType == BlackboardDataType.PlayerData','key.IsPlayerData')
    text=text.replace('Parsers.Instance.ConditionInfoParser','player.Conditions')
    for original,replacement in (
        ('LanguageUtils.TextKeyArgWrap','BattleSpeedTextArguments'),('FightComponent','IBattleSpeedFightComponent'),
        ('BattleSettings','IBattleSpeedBattleSettings'),('PlayerGame','IBattleSpeedPlayerGame'),
        ('GameSettings','IBattleSpeedSettings'),('Player','IBattleSpeedPlayer'),
        ('GamePlayModeBattleSpeed','BattleSpeedMode'),('GamePlayModeSpeed','BattleSpeedEntry'),
        ('ConditionInfoParser','IBattleSpeedConditions'),
        ('FightRoleCharacterComponent','IBattleSpeedRoleCharacter'),('PlayerGameChangeSpeedRequest','BattleSpeedChangeRequest'),
        ('BlackboardDataKeyPlayerData','BattleSpeedBlackboardKey'),('BlackboardDataPlayerDataKeyType','BattleSpeedBlackboardValue'),
        ('BlackboardDataKey','IBattleSpeedBlackboardKey'),('BlackboardDataWrap','object')):
        text=re.sub(r'\b'+re.escape(original)+r'\b',replacement,text)
    text=re.sub(r'\bStageInfo (?=stageInfo\b|info\b)', 'IBattleSpeedStageInfo ',text)
    text=text.replace('public static class GameSpeedExtensions','public static class BattleSpeedExtensions')
    if name=='FightMainPanelSpeedUI':
        start=text.index('\t\t\tILogger logger = FightLog.Logger;')
        end=text.index('\n\t\t}',start)
        text=text[:start]+'\t\t\tSpeedServices.Messages.WarnSpeedOutOfRange(speed, SpeedServices.MaxSpeed);'+text[end:]
    aliases='''using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
'''
    return 'namespace Zjcs.Official.BattleSpeedUI\n{\n'+aliases+text+'\n}\n'


def stage(work):
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code';outputs={};inputs=[]
    groups=[(name,code/'client-source'/(name+'.cs')) for name in CLIENT]
    groups += [(name,code/'framework-source'/(name+'.cs')) for name in FRAMEWORK]
    groups += [(name,code/'common-source/Common'/(name+'.cs')) for name in COMMON]
    groups.append(('ButtonSound',code/'framework-firstpass-source/ButtonSound.cs'))
    for name in ENUMS:
        candidates=[code/'common-source/Common'/(name+'.cs'),code/'client-source'/(name+'.cs')]
        path=next((p for p in candidates if p.exists()),None)
        if path is None:raise ValueError('Recover the selected current enum source: '+name)
        groups.append((name,path))
    for name,path in groups:
        inputs.append(identity(path));outputs[DEST/(name+'.cs')]=port(path.read_text('utf-8-sig'),name)
    for name in ('BattleSpeedServices','BattleSpeedBindings','BattleSpeedSoundEvent','BattleSpeedEventValue'):
        path=ROOT/'scripts/templates'/(name+'.cs');inputs.append(identity(path));outputs[DEST/(name+'.cs')]=path.read_text('utf-8-sig')
    outputs[DEST/'Zjcs.Official.BattleSpeedUI.asmdef']=json.dumps(dict(name='Zjcs.Official.BattleSpeedUI',rootNamespace='Zjcs.Official.BattleSpeedUI',
        references=['Zjcs.Official.BattleHudUI','Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI','Zjcs.Official.World.NativeLabelUI','Unity.ugui']),indent=2)+'\n'
    folder_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-ui:folder').hex
    outputs[Path(str(DEST)+'.meta')]='fileFormatVersion: 2\n'+'guid: '+folder_guid+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n'
    raw={p:t.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8') for p,t in outputs.items()}
    for path in list(raw):
        if path.suffix=='.meta':continue
        key=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-ui:'+path.relative_to(ROOT).as_posix()).hex
        meta='fileFormatVersion: 2\r\nguid: '+key+'\r\n'
        if path.suffix=='.cs':meta+='MonoImporter:\r\n  externalObjects: {}\r\n  serializedVersion: 2\r\n  defaultReferences: []\r\n  executionOrder: 0\r\n  icon: {instanceID: 0}\r\n'
        else:meta+='AssemblyDefinitionImporter:\r\n  externalObjects: {}\r\n'
        meta+='  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n';raw[Path(str(path)+'.meta')]=meta.encode()
    rows=[]
    for path,data in raw.items():
        target=work/'battle-speed-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        import hashlib
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(data).hexdigest()))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=rows,generator=identity(Path(__file__).resolve()),
        scope='Staged complete current speed scripts and explicit desktop dependency boundaries; prefab binding, runtime service integration and activation remain required.',
        adaptations=['Retain complete original lifecycle, guards, speed selection, lock/restriction messages, blackboard reads, callbacks and event ownership.',
            'Desktop context projections replace client singletons, settings/parser access, player/network operations, tip-dot and localization services.',
            'Original state-switcher serialized references use the existing native label contracts; only the diagnostic formatter is replaced.',
            'Keep Unity object identity for the fight host and cast its actual component to the speed-view projection.'])
    (work/'current-speed-ui-script-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged complete current speed scripts:',len(groups),'original source files;',len(rows),'outputs.',flush=True)
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    stage(parser.parse_args().work.resolve())
