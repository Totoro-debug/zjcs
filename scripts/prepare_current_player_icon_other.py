"""Restore the complete current PlayerIconOther through the shared TeamUI port."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/TeamUI'
RECEIPT=ROOT/'assets/reference/official-map/current-player-icon-other-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source/PlayerIconOther.cs'
    inputs=source.verify_code_files([code])
    panel=code.parent/'PlayerInfoPanelBase.cs'
    inputs.update(source.verify_code_files([panel]))
    enum=method(panel.read_text('utf-8-sig'),'public enum PanelPopupSceneType')
    if enum[enum.index('{')+1:enum.rindex('}')].replace('\n','').replace('\t','').replace(' ','').split(',').index('Brief')!=4:
        raise ValueError('Original Brief popup scene changed')
    original=code.read_text('utf-8-sig')
    # Generated awaiter scaffolding is reconstructed below from both original
    # MoveNext bodies; retain every ordinary field, property and method.
    body='public class TeamPlayerIconOther : UIBase\n{\n'+original[original.index('\tprivate const float kRequestLoopInterval'):]
    body=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',body)
    a=body.index('\t[Inject]');b=body.index('\n\tpublic string Name',a)
    body=body[:a]+'''    private ITeamIconServices services;
    private ITeamIconStatus Status => (ITeamIconStatus)myIconStatus;
    private ITeamIconDetailServices DetailServices => services as ITeamIconDetailServices ??
        throw new InvalidOperationException("Bind the original target factory and explicit player battle-plan detail services.");
    public void Configure(ITeamIconServices value)
    { services=value??throw new ArgumentNullException(nameof(value));if(InfoUI)InfoUI.ConfigureInfo(value.PlayerInfo); }
'''+body[b:]
    body=body.replace('public PlayerIconStatus myIconStatus;','public Component myIconStatus;')
    body=body.replace('ActorTargetData','IProfessionInfoTarget')
    body=re.sub(r'\bPlayerLiteInfo\b','object',body)
    body=re.sub(r'\bCancellationTokenDisposable\b','CancellationTokenSource',body)
    body=body.replace('PlayerIconStatus.IconStatus','int').replace('PlayerInfoPanelBase.PanelPopupSceneType.Brief','4').replace('PlayerInfoPanelBase.PanelPopupSceneType','int')
    body=body.replace('mTargetData.IsPlayer','(mTargetData.TargetType == ActorTargetType.Player)')
    body=body.replace('myIconStatus.PopupWindow.IsVisible','Status.IsVisible').replace('myIconStatus.myInitFinished','Status.InitFinished')
    body=body.replace('GetComponent<PlayerIconStatus>()','GetComponent<ITeamIconStatus>() as Component')
    body=body.replace('myIconStatus.Init(data);','Status.Init(data);')
    body=body.replace('myIconStatus.UpdateFriendshipStatus();','Status.UpdateFriendshipStatus();').replace('myIconStatus.SetFriendInfo(','Status.SetFriendInfo(')
    body=body.replace('new PlayerTargetData(playerId)','DetailServices.CreatePlayerTarget(playerId)')
    body=body.replace('InfoUI.PlayerHeadPortrait.ResetInitState();','((IProfessionPlayerInfoHead)InfoUI.PlayerHeadPortrait).ResetInitState();')
    body=body.replace('MeManager.MainPlayer == null','!services.MainPlayerAvailable')
    body=body.replace('MeManager.MainPlayer?.RelationshipData != null','services.RelationshipAvailable')
    for name in ('OnAddRelation','OnRemoveRelation'):
        body=body.replace('MeManager.MainPlayer.RelationshipData.'+name,'services.'+{'OnAddRelation':'RelationAdded','OnRemoveRelation':'RelationRemoved'}[name])
    body=body.replace('RelationshipData_OnAddRelation(RelationData obj)','RelationshipData_OnAddRelation(long targetId)').replace('obj.TargetId == PlayerId','targetId == PlayerId')
    body=body.replace('MeManager.MainPlayer.RelationshipData.GetRelationType(PlayerId) == RelationType.Friend','services.IsFriend(PlayerId)')
    body=body.replace('new PlayerInfoData(info, mTargetData)','services.PlayerInfo.BuildLiteData(info, mTargetData)').replace('info.Id','services.LiteInfoId(info)')
    # Logging-only replacements retain the surrounding original control flow.
    body=re.sub(r'GLogger(?:Error|Warn)InterpolatedStringHandler message;\n\s*bool enabled;','',body)
    pattern=r'(?:GLogger\w+InterpolatedStringHandler )?message = new GLogger\w+InterpolatedStringHandler[^\n]*\n\s*if \(enabled\)\s*\{.*?\n\s*\}\n\s*Log\.(Warn|Error)\([^\n]*\);'
    def diagnostic(match):
        text=re.search(r'message.AppendLiteral\(("[^\n]*")\);',match[0])[1]
        level='Warning' if match[1]=='Warn' else 'Error'
        return 'Debug.Log'+level+'('+text+', this);'
    body=re.sub(pattern,diagnostic,body,flags=re.S)
    a=body.index('\t[AsyncStateMachine(');b=body.index('\n\tprivate void Clear()',a)
    body=body[:a]+'''    private async UniTaskVoid RequestPlayerLiteInfo(CancellationToken cancellationToken)
    {
        object result=await services.GetLiteInfo(mTargetData,cancellationToken);
        InitByInfo(result);
        if(!myKeepUpdate){Clear();return;}
        while(!cancellationToken.IsCancellationRequested)
        {
            await UniTask.WaitForSeconds(kRequestLoopInterval,false,(PlayerLoopTiming)8,cancellationToken,false);
            result=await services.GetLiteInfo(mTargetData,cancellationToken,latest:true);
            InitByInfo(result);
        }
    }
'''+body[b:]
    body=body.replace('val.Dispose();','val.Cancel();\n            val.Dispose();')
    # The source popup is an external window service; forward its complete
    # callback arguments, without dropping the explicit skill-plan index.
    old=method(body,'private void ShowPlayerBaseInfo()')
    start=old.index('\t\t\tWindowManager.Instance.Popup(');end=old.index('\n\t\t}',start)
    new=old[:start]+'            services.PopupNpc(this,mTargetData as IProfessionInfoNpcTarget);'+old[end:]
    body=body.replace(old,new)
    a=body.index('\t[AsyncStateMachine(');b=body.index('\n\tprivate void RelationshipData_OnRemoveRelation',a)
    body=body[:a]+'''    private async UniTaskVoid ShowPlayerInfo()
    {
        if(mTargetData.TargetType!=ActorTargetType.Player)throw new InvalidCastException("Original detail request requires a PlayerTargetData.");
        long playerId=mTargetData.TargetId;
        object info=(mEquipPlanRef>0||mTreasurePlanRef>0)
            ? await DetailServices.GetPlayerBriefInfo(playerId,mEquipPlanRef,mTreasurePlanRef)
            : await services.GetPlayerBriefInfo(playerId);
        if(info!=null && gameObject!=null && gameObject.activeInHierarchy)
        {
            int explicitSkillPlanIndex=mSkillPlanRef>0?mSkillPlanRef-1:-1;
            int skillPlanGroupId=mSkillPlanGroupId>0?mSkillPlanGroupId:services.PlayerInfo.DuelSkillGroup(-1L,-1L);
            if(explicitSkillPlanIndex==-1)services.PopupPlayer(this,info,mPanelPopupSceneType,skillPlanGroupId);
            else DetailServices.PopupPlayer(this,info,mPanelPopupSceneType,skillPlanGroupId,explicitSkillPlanIndex);
        }
    }
'''+body[b:]
    for token in ('GLogger','Log.Warn','Log.Error','[AsyncStateMachine','_003C','MessagePipe','MeManager','WindowManager','new PlayerTargetData','PlayerIconStatus'):
        if token in body:raise ValueError('Unresolved original icon dependency: '+token)
    header='''// Complete current original PlayerIconOther; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.TeamUI
{
'''
    target=DEST/'TeamPlayerIconOther.cs'
    text=header+body+'\n}\n'
    target.write_text('\n'.join(line.rstrip() for line in text.splitlines())+'\n','utf8',newline='\n')
    meta(DEST/'TeamIconDetailServices.cs')
    for p in (Path(__file__),DEST/'TeamIconServices.cs',DEST/'TeamIconDetailServices.cs',
            ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/UIBase.cs',
            ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionPlayerInfoBindings.cs',
            ROOT/'scripts/prepare_current_player_icon_other_validation.py',ROOT/'scripts/fixtures/player_icon_other_checks.cs',
            ROOT/'scripts/fixtures/legacy_player_icon_regression.cs',
            ROOT/'unity/Assets/Game/Editor/ProfessionUI/ProfessionPlayerInfoValidation.cs',
            ROOT/'unity/Assets/Game/Editor/ProfessionUI/ProfessionValidationWorkspace.cs',
            ROOT/'unity/Assets/Game/Editor/OfficialMap12PlayModeAcceptance.TeamIcons.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    paths=(target,Path(str(target)+'.meta'),DEST/'TeamIconDetailServices.cs',DEST/'TeamIconDetailServices.cs.meta')
    proof=dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in paths},
        async_reconstruction=dict(request=sha(method(original,'private struct _003CRequestPlayerLiteInfo_003Ed__38').encode()),
            detail=sha(method(original,'private struct _003CShowPlayerInfo_003Ed__45').encode())),
        cancellation_adapter='MessagePipe cancellation ownership maps to CancellationTokenSource; Clear cancels, disposes and clears the owner. Original UniTaskVoid exception routing and WaitForSeconds(9, false, LastPostLateUpdate, token, false) are retained.',
        scope='Complete selected PlayerIconOther ordinary fields, properties and methods with both async state machines reconstructed. Shared TeamUI class and existing UI/data/status services are reused. Protocol payloads and SDK components cross consumed interfaces. Explicit battle-plan detail branches require ITeamIconDetailServices; full map player, status, resource and window binding remain required.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
