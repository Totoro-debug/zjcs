"""Port the complete current honor-title provider, async machine and handler."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta

NS='Zjcs.Official.CharacterHonorPlayables'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/CharacterHonorPlayables'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeCharacterHonorPlayables'
RECEIPT=ROOT/'assets/reference/official-map/current-character-honor-playables-source-manifest.json'
NAMES=('ECHonorTitlePlayableProviderView','ECCharacterHonorTitlePlayableHandler','HonorTitlePlayableConfig')

def convert(name,raw):
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*|GameFramework|R3);\n','',raw)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('[Inject]\n\tprivate ','public ').replace('[ScriptableObjectConfig]\n','')
    if name!='HonorTitlePlayableConfig':text=text.replace('public class '+name,'[System.Serializable]\npublic class '+name)
    text=re.sub(r'\bActionAgentComponent\b','ActionAgentComponentData',text)
    text=re.sub(r'\bActionComponent\b','ActionAgentActionData',text)
    text=text.replace('ECPlayableBaseHandler, IActionAgentEndEventReceiver, IEventReceiver, IActionAgentStartEventReceiver','ECPlayableBaseHandler')
    for kind in ('Start','End'):
        text=text.replace('(IActionAgent'+kind+'EventReceiver)this','ActionAgent_On'+kind)
        text=text.replace('void IActionAgent'+kind+'EventReceiver.ActionAgent_On'+kind,'private void ActionAgent_On'+kind)
    text=text.replace('public IPlayerLiteInfoManager PlayerLiteInfoManager { get; set; }','public IHonorTitleState State { get; set; }')
    text=text.replace('.PlayerLiteInfoManager.','.State.')
    text=text.replace('public IScriptableObjectConfig<HonorTitlePlayableConfig> HonorTitlePlayableConfig','public HonorTitlePlayableConfig HonorTitlePlayableConfig')
    text=text.replace('.HonorTitlePlayableConfig.Value.','.HonorTitlePlayableConfig.')
    text=text.replace('IResourceLoader','IProfessionImageResourceLoader').replace('AssetOperationHandle<GameObject>','IProfessionAssetOperation<GameObject>')
    text=re.sub(r'\bPlayerLiteInfo\b','IHonorTitleLiteInfo',text)
    text=text.replace('Awaiter<IHonorTitleLiteInfo>','UniTask<IHonorTitleLiteInfo>.Awaiter')
    text=re.sub(r'\bActorTargetData\b','IMapActorInputTarget',text)
    text=text.replace('new CancellationDisposable()','State.CreateCancellation()')
    text=re.sub(r'\bCancellationDisposable\b','IHonorTitleCancellation',text)
    text=text.replace('CharacterComponent component = GetComponent<CharacterComponent>();','CharacterComponentData component = GetComponent<CharacterComponentData>();\n\t\tvar target = State.GetTargetData(component);')
    text=text.replace('component.TargetData','target')
    text=text.replace('WorldMapCharacterComponent component = mECPlayableSupporterView.GetComponent<WorldMapCharacterComponent>();','ICharacterAppearState component = mECPlayableSupporterView.GetComponent<ICharacterAppearState>();')
    text=text.replace('component.Character.PlayerId','component.PlayerId').replace('MeManager.MainPlayer.Id','State.MainPlayerId')
    text=text.replace('action.Entity.ClassId','State.ActionClassId(action)').replace('Parsers.GameSettings.WorldFastTranserActionId','State.WorldFastTransferActionId')
    if name=='ECCharacterHonorTitlePlayableHandler':
        anchor='\tpublic override void Init('
        text=text.replace(anchor,'\tprivate IHonorTitleState State { get; set; }\n\n'+anchor)
        text=text.replace('base.Init(ecPlayableSupporterView, serviceProvider);','base.Init(ecPlayableSupporterView, serviceProvider);\n\t\tState = (IHonorTitleState)ServiceProvider.GetService(typeof(IHonorTitleState)) ?? throw new InvalidOperationException("Bind the original honor-title state.");')
    return '''// Complete selected original class; explicit shared-state and resource boundaries.
namespace '''+NS+'''
{
using Object=UnityEngine.Object;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WorldPlayerInput;
using GAction=Zjcs.Official.ProfessionUI.GAction;
'''+text+'\n}\n'

PORTS='''using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldPlayerInput;
namespace Zjcs.Official.CharacterHonorPlayables
{
    public interface IHonorTitleCancellation:IDisposable { CancellationToken Token { get; } }
    public interface IHonorTitleItems { bool TryGetValue(HonorType type,out int value); }
    public interface IHonorTitleAppearance { IHonorTitleItems HonorItemDict { get; } }
    public interface IHonorTitleLiteInfo { IHonorTitleAppearance AppearanceData { get; } }
    public interface IHonorTitleState
    {
        long MainPlayerId { get; }
        int WorldFastTransferActionId { get; }
        int ActionClassId(ActionAgentActionData action);
        IHonorTitleCancellation CreateCancellation();
        IMapActorInputTarget GetTargetData(CharacterComponentData character);
        UniTask<IHonorTitleLiteInfo> GetLiteInfo(IMapActorInputTarget target,CancellationToken cancellationToken);
    }
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    inputs=source.verify_code_files([code/'client-source'/(n+'.cs') for n in (*NAMES,'MyPlayableAnimation','IPlayerLiteInfoManager','ECPlayableBaseHandler','IECPlayableSupporter')]+[code/'common-source/Common'/(n+'.cs') for n in ('CharacterComponent','WorldMapCharacterComponent','PlayerLiteInfo','PlayerAppearanceDataWrap','AppearanceData','HonorType')])
    for folder in (DEST,NATIVE):folder.mkdir(parents=True,exist_ok=True);meta(folder)
    for name in NAMES:
        p=DEST/(name+'.cs');p.write_text(convert(name,(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n');meta(p)
    p=DEST/'CharacterHonorBindings.cs';p.write_text(PORTS,'utf8',newline='\n');meta(p)
    for folder,ns,refs in ((DEST,NS,['Zjcs.Official.CharacterAppearPlayables','Zjcs.Official.EntityViews','Zjcs.Official.EntityViewPlayables','Zjcs.Official.EntityClientComponents','Zjcs.Official.ProfessionUI','Zjcs.Official.StoryPlayableManager','Zjcs.Official.StorySourceFade','Zjcs.Official.StoryPlayables','Zjcs.Official.WorldPlayerInput','UniTask']),
                          (NATIVE,'Zjcs.Offline.World.NativeCharacterHonorPlayables',[NS,'Zjcs.Official.EntityClientComponents','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.ActivityBattleUI','Zjcs.Official.WorldPlayerInput','Zjcs.Offline.World.NativeWorldPlayerInput','Zjcs.Offline.World.NativeMap14SharedEntities','Unity.TextMeshPro','UniTask'])):
        p=folder/(ns+'.asmdef');p.write_text(json.dumps(dict(name=ns,references=refs,autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(p)
    for p in NATIVE.glob('*.cs'):meta(p)
    animation=ROOT/'unity/Assets/Game/Runtime/Official/StoryPlayables/MyPlayableAnimation.cs'
    raw=(code/'client-source/MyPlayableAnimation.cs').read_text('utf-8-sig').replace('using GameFramework;\n','')
    animation.write_text('namespace Zjcs.Official.StoryPlayables\n{\nusing Object=UnityEngine.Object;\n'+raw+'\n}\n','utf8',newline='\n')
    inputs[Path(__file__).relative_to(ROOT).as_posix()]=sha(Path(__file__).read_bytes())
    for relative in ('scripts/fixtures/character_honor_playable_checks.cs','scripts/prepare_current_character_honor_validation.py'):
        inputs[relative]=sha((ROOT/relative).read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for folder in (DEST,NATIVE) for p in [Path(str(folder)+'.meta'),*folder.iterdir()] if p.is_file()}
    for p in (animation,Path(str(animation)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    scope=ROOT/'unity/Assets/Game/Runtime/Offline/World/MainlineStoryPlayables/MainlineStoryPlayableScope.cs';outputs[scope.relative_to(ROOT).as_posix()]=sha(scope.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original honor-title provider with its compiler async machine, cancellation, config/GUID lookup, lease lifecycle and complete original honor handler. Preserves visible/new/main-player gates, transfer action branches, original listener order and the source release callback selection. Local player appearance and SDK cancellation borrow the owning verified shared state. Native configuration/resources, complete player construction and runtime verification remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
