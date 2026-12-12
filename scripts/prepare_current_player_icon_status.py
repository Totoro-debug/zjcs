"""Restore source status/slider classes and verify the reused friendship class."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

OFFICIAL=ROOT/'unity/Assets/Game/Runtime/Official/TeamUI'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativePlayerIconStatus'
RECEIPT=ROOT/'assets/reference/official-map/current-player-icon-status-source-manifest.json'

def verify_friendship(code):
    original=(code/'FriendshipInfo.cs').read_text('utf-8-sig')
    text=method(original,'public class FriendshipInfo')
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('IFriendshipData','ITeamInviteFriendshipData').replace('new PlayerFriendshipData(targetPlayerId)','services.GetPlayerFriendshipData(targetPlayerId)')
    text=text.replace('((UnityEvent)Btn.onClick).AddListener((UnityAction)ToggleText);','Btn.onClick.AddListener(ToggleText);')
    text=text.replace('MeManager.MainPlayer != null','services.MainPlayerAvailable')
    text=text.replace('MeManager.MainPlayer.RelationshipData.OnFriendshipUpdate','services.FriendshipUpdated')
    text=text.replace('CultureNumberArg.Compact(friendshipToTarget + friendshipToPlayer)','services.Icons.PlayerInfo.CompactNumber(unchecked(friendshipToTarget + friendshipToPlayer))')
    text=text.replace('\t\tLevelExpParser levelExpParser = Parsers.Instance.LevelExpParser;\n','').replace('levelExpParser.CalcLevelByExp','services.RelationshipLevelByExp').replace('levelExpParser.GetLevelUpExp','services.RelationshipLevelUpExp').replace('levelExpParser.GetExp','services.RelationshipExp')
    installed=method((OFFICIAL/'FriendshipInfo.cs').read_text('utf8'),'public class FriendshipInfo')
    a=installed.index('\tprotected ITeamInviteUiServices services;');b=installed.index('\n\tpublic List<Image>',a)
    installed=installed[:a]+installed[b:]
    normalize=lambda v:re.sub(r'\s+','',v)
    if normalize(text)!=normalize(installed):raise ValueError('Reused friendship class differs from current complete source')
    return sha(normalize(text).encode())

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    paths=[code/(name+'.cs') for name in ('PlayerIconStatus','SpriteSlider','FriendshipInfo','ICharacterLiteStatusInfoManager')]
    paths += [code.parent/'common-source/Common'/n for n in ('CharacterLiteStatusInfo.cs','TimeManager.cs')]
    inputs=source.verify_code_files(paths)
    decoded=code.parent/'managed/decoded/Console.dll'
    runtime=ROOT/'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    if decoded.read_bytes()!=runtime.read_bytes():raise ValueError('Use the exact selected original Console status implementation')
    for p in (decoded,runtime,ROOT/'unity/Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    popup=code.parent/'framework-firstpass-source/PopupWindow.cs'
    inputs.update(source.verify_code_files([popup]))
    if 'public bool IsVisible => ((Component)this).gameObject.activeSelf;' not in popup.read_text('utf-8-sig'):
        raise ValueError('Recheck source popup visibility property')
    friendship=verify_friendship(code)
    outputs={}
    for name in ('PlayerIconStatus','SpriteSlider'):
        text=method((code/(name+'.cs')).read_text('utf-8-sig'),'public class '+name)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        if name=='PlayerIconStatus':
            text=text.replace('public class PlayerIconStatus : UIBase','public class PlayerIconStatus : UIBase, ITeamIconStatus')
            a=text.index('\t[Inject]');b=text.index('\n\tpublic void Init(',a)
            text=text[:a]+'''    private IPlayerIconStatusServices services;
    public void Configure(IPlayerIconStatusServices value){services=value??throw new ArgumentNullException(nameof(value));}
    bool ITeamIconStatus.InitFinished=>myInitFinished;
    bool ITeamIconStatus.IsVisible=>PopupWindow.IsVisible;

'''+text[b:]
            text=re.sub(r'\bCharacterLiteStatusInfo\b','IPlayerIconLiteStatusInfo',text)
            text=text.replace('ActorTargetData','IProfessionInfoTarget').replace('PlayerIcon myIcon','TeamPlayerIcon myIcon')
            text=text.replace('MultiLanguageText','WorldMultiLanguageText')
            text=text.replace('if (!(mTargetData is PlayerTargetData playerTargetData))','if (mTargetData == null || mTargetData.TargetType != ActorTargetType.Player)')
            text=text.replace('return playerTargetData.PlayerId;','return mTargetData.TargetId;')
            text=text.replace('if (mTargetData is PlayerTargetData playerTargetData)','if (mTargetData != null && mTargetData.TargetType == ActorTargetType.Player)')
            text=text.replace('CharacterLiteStatusInfoManager.Subscribe(playerTargetData.PlayerId,','services.Subscribe(mTargetData.TargetId,')
            text=text.replace('mTargetData.ToFriendshipData()','services.GetFriendshipData(mTargetData)')
            text=text.replace('MeManager.MainPlayer.RelationshipData.GetRelationType(PlayerId) == RelationType.Friend','services.IsFriend(PlayerId)')
            text=text.replace('myIcon.SetStatus((myInfo.HpPercent <= 0f) ? IconStatus.Die : IconStatus.Normal);','myIcon.SetStatus((int)((myInfo.HpPercent <= 0f) ? IconStatus.Die : IconStatus.Normal));')
        else:
            text=text.replace('public class SpriteSlider : MonoBehaviour','public class SpriteSlider : MonoBehaviour, ITeamHpSpriteSlider')
            pos=text.rindex('}')
            text=text[:pos]+'''    float ITeamHpSpriteSlider.MinValue {set=>MinValue=value;}
    float ITeamHpSpriteSlider.MaxValue {set=>MaxValue=value;}
    float ITeamHpSpriteSlider.Value {set=>Value=value;}
'''+text[pos:]
        for token in ('[Inject]','MeManager','PlayerTargetData','CharacterLiteStatusInfoManager'):
            if token in text:raise ValueError('Unbound original status dependency: '+token)
        header='// Complete current original class; see player-icon-status receipt.\nusing System;\nusing System.Collections;\nusing UnityEngine;\nusing UnityEngine.UI;\nusing Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\nusing Object=UnityEngine.Object;\nnamespace Zjcs.Official.TeamUI\n{\n'
        target=OFFICIAL/(name+'.cs');target.write_text('\n'.join(l.rstrip() for l in (header+text+'\n}\n').splitlines())+'\n','utf8',newline='\n');meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    meta(OFFICIAL/'PlayerIconStatusServices.cs')
    meta(NATIVE)
    target=NATIVE/'Zjcs.Offline.World.NativePlayerIconStatus.asmdef'
    target.write_text(json.dumps(dict(name='Zjcs.Offline.World.NativePlayerIconStatus',autoReferenced=False,references=[
        'Zjcs.Official.TeamUI','Zjcs.Offline.World.NativeMap14SharedEntities']),indent=2)+'\n','utf8',newline='\n');meta(target)
    meta(NATIVE/'NativePlayerIconStatusInfo.cs')
    for p in [OFFICIAL/'PlayerIconStatusServices.cs',OFFICIAL/'PlayerIconStatusServices.cs.meta',Path(str(NATIVE)+'.meta'),*NATIVE.iterdir()]:
        if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),OFFICIAL/'FriendshipInfo.cs',OFFICIAL/'TeamIconServices.cs',OFFICIAL/'TeamInviteUiServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/NativeMap14SharedAssemblies.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/MainlineSharedClientServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldPopupWindow.cs',
        ROOT/'scripts/prepare_current_player_icon_status_validation.py',ROOT/'scripts/fixtures/player_icon_status_checks.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    proof=dict(manifest=source.version,inputs=inputs,outputs=outputs,complete_friendship_tokens_sha256=friendship,
        scope='Complete original status and sprite-slider classes. Reuses verified complete FriendshipInfo. The native status facade borrows the exact original Console CharacterLiteStatusInfo object, retaining its complete recovery formula and TimeManager. The status subscription/friendship service and full native player hierarchy still require formal integration.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
