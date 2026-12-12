"""Port the complete current player action-provider view and retain native state."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter

NS='Zjcs.Official.MapCharacterActions'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterActions'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMapCharacterActions'
RECEIPT=ROOT/'assets/reference/official-map/current-map-character-action-provider-source-manifest.json'

def convert(raw):
    text,_=logging_adapter(raw)
    text=text.replace('UnityEngine.Debug.LogError("Official playable diagnostic");','UnityEngine.Debug.LogError($"ECMapCharacterActionProviderView duplicate provider, ownerEntityId:{mEntity.Id}, currentActionEntityId:{mActionEntityId}, newActionEntityId:{action.Entity.Id}");')
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*);\n','',text)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('ECViewBase, IActionAgentStartEventReceiver, IEventReceiver, IActionAgentEndEventReceiver','ECViewBase')
    text=text.replace('public class ECMapCharacterActionProviderView','[System.Serializable]\npublic class ECMapCharacterActionProviderView')
    text=text.replace('private static readonly Dictionary<int, bool>', 'public IMapCharacterActionFacts Facts { get; set; }\n\n\tprivate static readonly Dictionary<int, bool>')
    text=re.sub(r'\bActionAgentComponent\b','ActionAgentComponentData',text)
    for kind in ('Start','End'):
        text=text.replace('(IActionAgent'+kind+'EventReceiver)this','ActionAgent_On'+kind)
        text=text.replace('void IActionAgent'+kind+'EventReceiver.ActionAgent_On'+kind+'(ActionAgentComponentData actionAgent, ActionComponent action)\n\t{','private void ActionAgent_On'+kind+'(ActionAgentComponentData actionAgent, ActionAgentActionData actionData)\n\t{\n\t\tobject action = actionData.Original;')
    text=text.replace('foreach (ActionRuntimeData value in mActionAgent.ActionDatas.Values)','foreach (object value in Facts.ActionDatas(mActionAgent))')
    text=text.replace('EcEntity entity = mEntity.Container.GetEntity(value.EntityId);','object entity = Facts.GetEntity(mEntity, Facts.RuntimeEntityId(value));')
    text=text.replace('ActionComponent component = entity.GetComponent<ActionComponent>();','object component = Facts.GetActionComponent(entity);')
    text=text.replace('action.Entity.GetComponent<IMapCharacterActionDataProvider>()','Facts.GetProvider(action)')
    text=text.replace('action.Entity.Id','Facts.EntityId(action)').replace('action.Entity.ClassId','Facts.ClassId(action)')
    text=text.replace('IMapCharacterActionDataProvider','IMapCharacterActionProvider')
    text=text.replace('ActionComponent action','object action')
    text=text.replace('mProvider.OnMapCharacterActionDataUpdated.Subscribe(OnProviderDataUpdated)','mProvider.Subscribe(OnProviderDataUpdated)')
    return 'using Zjcs.Official.EntityViews;\nusing Zjcs.Official.EntityClientComponents;\nusing Zjcs.Official.StoryPlayables;\nnamespace '+NS+'\n{\n'+text+'\n}\n'

PORTS='''using System;
using System.Collections;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StoryPlayables;
namespace Zjcs.Official.MapCharacterActions
{
    // Borrow the entire unchanged Common provider; project only the event consumed here.
    public interface IMapCharacterActionProvider
    {
        object Original { get; }
        IDisposable Subscribe(Action<IMapCharacterActionProvider> callback);
    }
    public interface IMapCharacterActionFacts
    {
        IEnumerable ActionDatas(ActionAgentComponentData agent);
        object RuntimeEntityId(object data);
        object GetEntity(ECViewEntityData owner,object originalId);
        object GetActionComponent(object entity);
        EcEntityIdentifier EntityId(object action);
        int ClassId(object action);
        IMapCharacterActionProvider GetProvider(object action);
    }
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code';original=code/'client-source/ECMapCharacterActionProviderView.cs'
    inputs=source.verify_code_files([original]+[code/'common-source/Common'/(name+'.cs') for name in ('ActionAgentComponent','ActionRuntimeData','ActionComponent','IMapCharacterActionDataProvider','ActionMapCharacterActionComponent','EcEntity','EcContainer')]+[code/'framework-firstpass-source/Framework/GAction.cs'])
    for folder in (DEST,NATIVE):folder.mkdir(parents=True,exist_ok=True);meta(folder)
    path=DEST/'ECMapCharacterActionProviderView.cs';path.write_text(convert(original.read_text('utf-8-sig')),'utf8',newline='\n');meta(path)
    path=DEST/'MapCharacterActionBindings.cs';path.write_text(PORTS,'utf8',newline='\n');meta(path)
    for folder,ns,refs in ((DEST,NS,['Zjcs.Official.EntityViews','Zjcs.Official.EntityClientComponents','Zjcs.Official.StoryPlayables']),
                         (NATIVE,'Zjcs.Offline.World.NativeMapCharacterActions',[NS,'Zjcs.Official.EntityViews','Zjcs.Official.EntityClientComponents','Zjcs.Official.StoryPlayables','Zjcs.Offline.World.NativeMap14SharedViews','Zjcs.Offline.World.NativeMap14SharedEntities'])):
        p=folder/(ns+'.asmdef');p.write_text(json.dumps(dict(name=ns,autoReferenced=False,references=refs),indent=2)+'\n','utf8',newline='\n');meta(p)
    meta(NATIVE/'NativeMapCharacterActionProviders.cs')
    for relative in ('scripts/prepare_current_map_character_action_provider.py','scripts/fixtures/map_character_action_provider_checks.cs','scripts/prepare_current_map_character_action_provider_validation.py'):
        p=ROOT/relative
        inputs[relative]=sha(p.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for folder in (DEST,NATIVE) for p in [Path(str(folder)+'.meta'),*folder.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original action-provider view, preserving current-action dictionary order, original start/end dispatch, positive/negative class cache, duplicate-provider branch, exact native provider identity and lease lifetime. Queries and provider subscriptions execute on the existing Common objects; no action rules or alternate action state are introduced. Complete player construction and dependent presentation views remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
