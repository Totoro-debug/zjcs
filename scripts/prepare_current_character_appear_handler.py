"""Restore the complete current player appearance handler and async machine."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/CharacterAppearPlayables'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeCharacterAppearPlayables'
RECEIPT=ROOT/'assets/reference/official-map/current-character-appear-handler-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    originals=[code/'client-source/ECCharacterAppearPlayableHandler.cs',code/'client-source/ECPlayableBaseHandler.cs',code/'game-framework-source/GameFramework/LoadingPanelManager.cs',code/'game-framework-source/GameFramework/SplashStatus.cs',code/'common-source/MeManager.cs',code/'client-source/IECPlayableSupporter.cs']
    originals.extend(code/'common-source/Common'/(n+'.cs') for n in ('MapCharacterBaseComponent','WorldMapCharacterComponent','IECCharacterAppearPlayableBlocker'))
    inputs=source.verify_code_files(originals);outputs={}
    splash=ROOT/'unity/Assets/Game/Runtime/Official/World/Map13EntityFadeHandlers/SplashStatus.cs'
    if re.sub(r'\s+','',method(originals[3].read_text('utf-8-sig'),'public enum SplashStatus'))!=re.sub(r'\s+','',method(splash.read_text('utf8'),'public enum SplashStatus')):raise ValueError('Existing loading-state enum differs from current source')
    inputs[splash.relative_to(ROOT).as_posix()]=sha(splash.read_bytes())
    formal=ROOT/'unity/Assets/Game/Runtime/Official/EntityViewPlayables'
    for name,signature in (('ECPlayableBaseHandler','public abstract class ECPlayableBaseHandler'),('IECPlayableSupporter','public interface IECPlayableSupporter')):
        original=(code/'client-source'/(name+'.cs')).read_text('utf-8-sig');actual=(formal/(name+'.cs')).read_text('utf8')
        expected=method(original,signature).replace('EcEntity EcEntity','ECViewEntityData EcEntity')
        if re.sub(r'\s+','',expected)!=re.sub(r'\s+','',method(actual,signature)):raise ValueError('Reused complete playable contract differs: '+name)
        inputs[(formal/(name+'.cs')).relative_to(ROOT).as_posix()]=sha((formal/(name+'.cs')).read_bytes())
    text=originals[0].read_text('utf-8-sig');text=re.sub(r'(?m)^using (?:Common|GameFramework);\n','',text);text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('public class ECCharacterAppearPlayableHandler','[Serializable]\npublic class ECCharacterAppearPlayableHandler')
    text=text.replace('LoadingPanelManager.Instance','eCCharacterAppearPlayableHandler.Scene.LoadingPanel')
    text=text.replace('MapCharacterBaseComponent','ICharacterAppearState').replace('component.Character.PlayerId','component.PlayerId').replace('MeManager.MainPlayer.Id','Scene.MainPlayerId')
    text=text.replace('(!(component is WorldMapCharacterComponent worldMapCharacterComponent) || !worldMapCharacterComponent.IsAppearPlayableBlocked())','(!component.IsWorldCharacter || !component.IsAppearPlayableBlocked())')
    anchor='\tpublic override void Init(IECPlayableSupporter ecPlayableSupporterView, IServiceProvider serviceProvider)'
    text=text.replace(anchor,'    private ICharacterAppearScene Scene { get; set; }\n\n'+anchor)
    text=text.replace('base.Init(ecPlayableSupporterView, serviceProvider);','base.Init(ecPlayableSupporterView, serviceProvider);\n        Scene=(ICharacterAppearScene)ServiceProvider.GetService(typeof(ICharacterAppearScene))??throw new InvalidOperationException("Bind the original character appearance scene.");')
    if any(token in text for token in ('LoadingPanelManager.','MeManager.','MapCharacterBaseComponent','WorldMapCharacterComponent')):raise ValueError('Unbound current appearance handler dependency')
    DEST.mkdir(parents=True,exist_ok=True);target=DEST/'ECCharacterAppearPlayableHandler.cs';target.write_text('''// Complete current original class and compiler async machine; see source receipt.
namespace Zjcs.Official.CharacterAppearPlayables
{
using Zjcs.Official.EntityViewPlayables;
using SplashStatus=Zjcs.Official.World.Map13EntityFadeHandlers.SplashStatus;
using Awaiter=Cysharp.Threading.Tasks.UniTask.Awaiter;
'''+text.rstrip()+'\n}\n','utf8',newline='\n')
    for folder,name,refs in ((DEST,'Zjcs.Official.CharacterAppearPlayables',['Zjcs.Official.EntityViewPlayables','Zjcs.Official.EntityViews','Zjcs.Official.StorySourceFade','Zjcs.Official.StoryPlayableManager','Zjcs.Official.StoryPlayables','Zjcs.Official.World.Map13EntityFadeHandlers','UniTask']),(NATIVE,'Zjcs.Offline.World.NativeCharacterAppearPlayables',['Zjcs.Official.CharacterAppearPlayables','Zjcs.Official.EntityViews','Zjcs.Official.World.Map13EntityFadeHandlers','Zjcs.Offline.World.NativeMap14SharedEntities','Zjcs.Offline.World.NativeMap14SharedViews'])):
        folder.mkdir(parents=True,exist_ok=True);meta(folder);p=folder/(name+'.asmdef');p.write_text(json.dumps(dict(name=name,references=refs,autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
        for p in list(folder.iterdir()):
            if p.is_file() and not p.name.endswith('.meta'):meta(p)
        for p in [Path(str(folder)+'.meta'),*sorted(folder.iterdir())]:
            if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/character_appear_handler_checks.cs',ROOT/'scripts/prepare_current_character_appear_handler_validation.py',ROOT/'scripts/fixtures/chat_tip_player_runner.cs',ROOT/'scripts/fixtures/chat_tip_player_build.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete current ECCharacterAppearPlayableHandler including its compiler async machine, exact PreLateUpdate loading wait, main-player/world-blocker gates, one-play initialization, event-free immediate fades, source/target binding, cancellation and token disposal. Reuses source loading enum and shared character blocker query; native player hierarchy, scene loading ownership and complete island playthrough remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Restored complete current character appearance handler',len(outputs))

if __name__=='__main__':prepare()
