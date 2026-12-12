"""Restore complete current PlayerIcon and PlayerIconMe in their shared modules."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta

OFFICIAL=ROOT/'unity/Assets/Game/Runtime/Official'
RECEIPT=ROOT/'assets/reference/official-map/current-player-icon-self-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/'PlayerIcon.cs',code/'PlayerIconMe.cs'])
    outputs={}
    for name in ('PlayerIcon','PlayerIconMe'):
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        text=text[text.index('public class '):]
        text=text.replace('PlayerIconStatus.IconStatus','int').replace('PlayerInfoPanelBase.PanelPopupSceneType','int')
        text=re.sub(r'\bPlayerLiteInfo\b','object',text).replace('ActorTargetData','IProfessionInfoTarget')
        if name=='PlayerIcon':
            text=re.sub(r'\bPlayerIcon\b','TeamPlayerIcon',text)
            text=re.sub(r'\bPlayerIconOther\b','TeamPlayerIconOther',text)
            text=text.replace('StateSwitcher<bool>','WorldStateSwitcher<bool>')
            text=text.replace('mTargetData.IsPlayer','(mTargetData.TargetType == ActorTargetType.Player)')
            text=text.replace('MeManager.Instance.PlayerId','services.MainPlayerId')
            text=text.replace('new PlayerTargetData(playerId)','DetailServices.CreatePlayerTarget(playerId)')
            anchor='\tpublic bool InitFinished'
            text=text.replace(anchor,'''    private ITeamIconServices services;
    private ITeamIconDetailServices DetailServices => services as ITeamIconDetailServices ??
        throw new System.InvalidOperationException("Bind the original player-target factory.");
    public void Configure(ITeamIconServices value)
    {
        services=value??throw new System.ArgumentNullException(nameof(value));
        if(myIconMe){myIconMe.ConfigureInfo(value.PlayerInfo);if(myIconMe.InfoUI)myIconMe.InfoUI.ConfigureInfo(value.PlayerInfo);}
        if(myIconOther)myIconOther.Configure(value);
    }

'''+anchor,1)
            target=OFFICIAL/'TeamUI/TeamPlayerIcon.cs'
            header='using UnityEngine;\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\nnamespace Zjcs.Official.TeamUI\n{\n'
        else:
            text=text.replace('PlayerIconMeHpSlider IconMeHpSlider;','Component IconMeHpSlider;')
            text=re.sub(r'\bProfession (from|to|profession)',lambda m:'int '+m[1],text).replace('SubRank subRank','int subRank')
            text=text.replace('MeManager.Instance != null','InfoBindings.ManagerAvailable').replace('MeManager.Instance.OnPlayerUpdate','InfoBindings.OnPlayerUpdate')
            text=text.replace('new PlayerInfoData(MeManager.MainPlayer)','InfoBindings.BuildData(InfoBindings.MainPlayer)')
            text=text.replace('new PlayerInfoData(mPlayerLiteInfo, mTargetData)','InfoBindings.BuildLiteData(mPlayerLiteInfo, mTargetData)')
            text=text.replace('IconMeHpSlider.Init();','((IProfessionPlayerInfoHpSlider)IconMeHpSlider).Init();')
            text=text.replace('InfoUI.PlayerHeadPortrait.ResetInitState();','((IProfessionPlayerInfoHead)InfoUI.PlayerHeadPortrait).ResetInitState();')
            text=text.replace('new PlayerBriefInfo(MeManager.MainPlayer, isOnline: true, mEquipPlanRef, mTreasurePlanRef)',
                'ProfessionPlayerInfoPlanBridge.BuildBriefInfo(InfoBindings, InfoBindings.MainPlayer, true, mEquipPlanRef, mTreasurePlanRef)')
            text=text.replace('new PlayerBriefInfo(MeManager.MainPlayer, isOnline: true)','InfoBindings.BuildBriefInfo(InfoBindings.MainPlayer, online: true)')
            text=text.replace('PlayerBriefInfo briefInfo','object briefInfo')
            text=text.replace('MeManager.MainPlayer','InfoBindings.MainPlayer').replace('StageType.PlayerDuel.GetSkillGroupId','InfoBindings.DuelSkillGroup')
            text=text.replace('WindowManager.Instance.Popup','InfoBindings.Popup').replace('(PlayerDetailInfoPanel panel)','(IProfessionPlayerInfoDetailPanel panel)')
            text=text.replace('panel.Init(briefInfo, PanelPopupSceneType, groupId, explicitSkillPlanIndex);',
                'ProfessionPlayerInfoPlanBridge.Init(panel, briefInfo, PanelPopupSceneType, groupId, explicitSkillPlanIndex);')
            anchor='\tprivate int mStatus;'
            text=text.replace(anchor,'''    private IProfessionPlayerInfoBindings mBindings;
    private IProfessionPlayerInfoBindings InfoBindings => mBindings ?? ProfessionPlayerInfoBindings.Required;
    public void ConfigureInfo(IProfessionPlayerInfoBindings bindings)
    {mBindings=bindings??throw new System.ArgumentNullException(nameof(bindings));}

'''+anchor,1)
            target=OFFICIAL/'ProfessionUI/PlayerIconMe.cs'
            header='using UnityEngine;\nusing Object=UnityEngine.Object;\nnamespace Zjcs.Official.ProfessionUI\n{\n'
        for token in ('MeManager','WindowManager','PlayerDetailInfoPanel','PlayerBriefInfo','PlayerIconStatus','ActorTargetData'):
            if token in text:raise ValueError('Unbound current icon dependency: '+token)
        text='// Complete current original class; see player-icon-self source receipt.\n'+header+text+'\n}\n'
        target.write_text('\n'.join(line.rstrip() for line in text.splitlines())+'\n','utf8',newline='\n')
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    bridge=OFFICIAL/'ProfessionUI/ProfessionPlayerInfoPlanBridge.cs';meta(bridge)
    for p in (bridge,Path(str(bridge)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),OFFICIAL/'TeamUI/TeamIconServices.cs',OFFICIAL/'TeamUI/TeamIconDetailServices.cs',
        OFFICIAL/'ProfessionUI/ProfessionPlayerInfoBindings.cs',OFFICIAL/'ProfessionUI/UIBase.cs',
        ROOT/'scripts/fixtures/player_icon_self_checks.cs',ROOT/'scripts/prepare_current_player_icon_self_validation.py',
        ROOT/'scripts/prepare_current_player_icon_other_validation.py',
        ROOT/'scripts/fixtures/legacy_player_icon_regression.cs',
        ROOT/'unity/Assets/Game/Editor/ProfessionUI/ProfessionPlayerInfoValidation.cs',
        ROOT/'unity/Assets/Game/Editor/ProfessionUI/ProfessionValidationWorkspace.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    proof=dict(manifest=source.version,inputs=inputs,outputs=outputs,
        scope='Complete original PlayerIcon and PlayerIconMe, reused by TeamUI and native Map10. Keeps all fields, properties, methods, initialization and event order, both target overloads, battle-plan references, brief construction before popup and captured group/index with live popup scene. Explicit target/data/detail overloads cross typed local service boundaries; full native hierarchy, status and formal entry still require integration.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
