"""Migrate the complete selected actor/player input flow and handler managers."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/WorldPlayerInput'
RECEIPT=ROOT/'assets/reference/official-map/current-world-player-input-source-manifest.json'
HEAD='''using System;
using System.Collections.Generic;
using UnityEngine;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Object = UnityEngine.Object;
namespace Zjcs.Official.WorldPlayerInput
{
'''
PORTS='''public interface IMapActorInputTarget : IProfessionInfoTarget
{
    bool IsPlayer { get; }
    bool TryGetActorName(out string name);
}
public interface IMapPlayerInputTargets
{ IMapActorInputTarget GetTargetData(CharacterComponentData character); }
public interface IMapPlayerInputIcons
{ PlayerInfoUI MeInfoUI { get; } PlayerInfoUI OtherInfoUI { get; } }
public interface IMapActorInputLiteInfo { string Name { get; } }
public interface IMapActorInputNames
{ bool TryGetLiteInfoFromCache(long id,out IMapActorInputLiteInfo info); }
public interface IMapPlayerInputFight { long GameMapId { get; } }
public interface IMapPlayerInputPlayer
{
    long Id { get; }
    IEnumerable<KeyValuePair<long,IMapPlayerInputFight>> CurrentGames { get; }
}
public interface IMapPlayerInputMap : IWorldInputSupport
{ void FireOnClickEntityInput(ECViewEntityData entity,Pos2d position,bool isLogicClick); }
public interface IMapPlayerInputContext
{
    IMapPlayerInputPlayer MainPlayer { get; }
    UniTask<object> GetPlayerBriefInfo(long playerId);
    UniTask SwitchInGame(long gameId);
    object BuildPlayerBriefInfo(IMapPlayerInputPlayer player,bool isOnline);
    int GetSkillGroupId(StageType stage,long playerId,long targetId);
    UniTask Popup(Action<IProfessionPlayerInfoDetailPanel> initialize);
}
'''
ASYNC='''
    // Reconstructed from the complete original OnClickPlayer state machine.
    private async UniTaskVoid OnClickPlayer(IMapActorInputTarget playerTarget, Pos2d pos)
    {
        if (!IsMyself)
        {
            object info = await PlayerContext.GetPlayerBriefInfo(PlayerId);
            if (info != null && (Object)gameObject != (Object)null && gameObject.activeInHierarchy)
                PlayerContext.Popup(panel => panel.Init(info, (int)PanelPopupSceneType.Map,
                    PlayerContext.GetSkillGroupId(StageType.PlayerDuel, -1L, -1L))).Forget();
            return;
        }
        foreach (KeyValuePair<long, IMapPlayerInputFight> current in PlayerContext.MainPlayer.CurrentGames)
        {
            if (current.Value.GameMapId == 0L) continue;
            await PlayerContext.SwitchInGame(current.Key);
            return;
        }
        PlayerContext.Popup(panel => panel.Init(
            PlayerContext.BuildPlayerBriefInfo(PlayerContext.MainPlayer, isOnline: true),
            (int)PanelPopupSceneType.Detail, PlayerContext.GetSkillGroupId(StageType.Main, -1L, -1L))).Forget();
    }
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    names=('WorldActorInputBase','WorldPlayerInput','IWorldPlayerClickHandlerManager',
        'WorldPlayerClickHandlerManager','IWorldActorInputBlockManager','WorldActorInputBlockManager')
    common=source.prepared_path/'official-code/common-source/Common'
    inputs=source.verify_code_files([code/(name+'.cs') for name in names]+[
        code/'PlayerInfoPanelBase.cs',*[common/(name+'.cs') for name in (
            'StageType','ActorTargetData','PlayerTargetData','NpcTargetData','CharacterComponent','Player','PlayerFightData')]])
    DEST.mkdir(exist_ok=True);meta(DEST)
    original_async=None
    for name in names:
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        if name=='WorldPlayerInput':
            original_async=method(text,'private void MoveNext()')
            text='public class WorldPlayerInput : WorldActorInputBase, IWorldPlayerInput\n{\n'+text[text.index('\t[SerializeField]\n\tprivate bool mIgnoreClick;'):]
            start=text.index('\t[AsyncStateMachine(')
            text=text[:start]+ASYNC+'\n}\n'
            text=text.replace('MeManager.MainPlayer.Id','PlayerContext.MainPlayer.Id')
            text=text.replace('mMyMapCharacter.MyIcon.myIconMe.InfoUI','((IMapPlayerInputIcons)mMyMapCharacter.MyIcon).MeInfoUI')
            text=text.replace('mMyMapCharacter.MyIcon.myIconOther.InfoUI','((IMapPlayerInputIcons)mMyMapCharacter.MyIcon).OtherInfoUI')
            text=text.replace('MapInput.FireOnClickEntityInput','((IMapPlayerInputMap)MapInput).FireOnClickEntityInput')
            text=text.replace('ActorTargetData targetData = component.Component.TargetData;',
                'IMapActorInputTarget targetData = ActorTargets.GetTargetData(component.Component);')
            text=text.replace('targetData as PlayerTargetData','targetData')
            text=text.replace('public override bool ClickOverriden',
                'public IMapPlayerInputContext PlayerContext { get; set; }\n\tpublic IMapPlayerInputTargets ActorTargets { get; set; }\n\n\tpublic override bool ClickOverriden')
        # ILSpy numbers the warning handler in the duplicate-registration arm;
        # it has its own block scope and the same diagnostic-only shape.
        text=re.sub(r'\bmessage2\b','message',text)
        text,_=logging_adapter(text)
        text=re.sub(r'(?m)^using [^;]+;\n','',text)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        text=re.sub(r'\[Inject\]\n\tprivate ([\w<>]+) (\w+) \{ get; set; \}',r'public \1 \2 { get; set; }',text)
        text=re.sub(r'(?m)^\t\tbool enabled;\n','',text)
        if name=='WorldActorInputBase':
            text=text.replace('public ActorTargetData TargetData','public IMapActorInputTarget TargetData')
            text=text.replace('return mMyMapCharacter.MapCharacter?.Character?.TargetData;',
                'return (IMapActorInputTarget)mMyMapCharacter.MapCharacter?.Character?.TargetData;')
            text=text.replace('CharacterComponent characterComponent','IMapCharacterIdentity characterComponent')
            text=text.replace('IPlayerLiteInfoManager','IMapActorInputNames').replace('PlayerLiteInfo playerLiteInfo','IMapActorInputLiteInfo playerLiteInfo')
        target=DEST/(name+'.cs');target.write_text(HEAD+'\n'.join(line.rstrip() for line in text.splitlines())+'\n}\n','utf8',newline='\n');meta(target)
    target=DEST/'WorldPlayerInputBindings.cs';target.write_text(HEAD+PORTS+'}\n','utf8',newline='\n');meta(target)
    for name,original in [('StageType',source.prepared_path/'official-code/common-source/Common/StageType.cs'),('PanelPopupSceneType',code/'PlayerInfoPanelBase.cs')]:
        text=method(original.read_text('utf-8-sig'),'public enum '+name)
        target=DEST/(name+'.cs');target.write_text(HEAD+text+'\n}\n','utf8',newline='\n');meta(target)
    target=DEST/'Zjcs.Official.WorldPlayerInput.asmdef'
    target.write_text(json.dumps(dict(name='Zjcs.Official.WorldPlayerInput',autoReferenced=False,references=[
        'UniTask','Zjcs.Official.EntityLifecycle','Zjcs.Official.EntityViews','Zjcs.Official.EntityClientComponents',
        'Zjcs.Official.EntityWorldInput','Zjcs.Official.MapCharacterViews','Zjcs.Official.ProfessionUI','Zjcs.Official.World.NativeTerrain','Unity.ugui']),indent=2)+'\n','utf8',newline='\n');meta(target)
    for path in [Path(__file__),ROOT/'scripts/prepare_unity_story_playable_runtime.py',
                 ROOT/'scripts/fixtures/world_player_input_checks.cs',ROOT/'scripts/prepare_current_world_player_input_validation.py',
                 ROOT/'unity/Assets/Game/Runtime/Official/EntityWorldInput/AWorldEntityInput.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterViews/ECViewExtensions.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterViews/IMyMapController.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/EntityClientComponents/MyCharacter.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/PlayerInfoUI.cs',
                 ROOT/'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes',
                 ROOT/'assets/reference/official-map/current-shared-map-resources-source-manifest.json']:
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    native=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeWorldPlayerInput';meta(native)
    for path in native.iterdir():
        if path.is_file() and path.suffix!='.meta':meta(path)
    for path in [Path(str(native)+'.meta'),*native.iterdir()]:
        if path.is_file():inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'),*DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        async_reconstruction=dict(source_state_machine_sha256=sha(original_async.encode()),
            branches=['other player: await brief, nonnull/live/active guard, map popup with duel group',
                'self: enumerate current games in source order, await first nonzero map then return/dispose',
                'self without active map: deferred online brief creation and detail popup with main group'],
            scope='Original UniTaskVoid exception publication, await suspension and callback timing retained; compiler-generated closure/state labels reconstructed as async C#.'),
        scope='Complete original actor/player click flow, both handler interfaces/managers and source enums; target/player projections read their owning original shared objects. Actual icon/detail services, map dispatch and full 3001 integration remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
