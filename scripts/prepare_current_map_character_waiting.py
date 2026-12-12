"""Port the complete pinned character-action waiting-icon view."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter

NS='Zjcs.Official.MapCharacterWaiting'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterWaiting'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMapCharacterWaiting'
RECEIPT=ROOT/'assets/reference/official-map/current-map-character-waiting-source-manifest.json'
NAMES=('ECMapCharacterActionWaitingIconView','MapCharacterActionWaitingIconSprite')

def convert(name,raw):
    text,_=logging_adapter(raw)
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*);\n','',text)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('[Inject]\n\tprivate ','public ')
    text=text.replace('public class ECMapCharacterActionWaitingIconView','[System.Serializable]\npublic class ECMapCharacterActionWaitingIconView')
    text=text.replace('AssetOperationHandle<','IProfessionAssetOperation<').replace('IResourceLoader','IProfessionImageResourceLoader')
    text=text.replace('IMapCharacterActionGroupHandle','IMapCharacterActionWaitingState')
    text=text.replace('ResourceLoader.LoadSprite(info.SubResourcePath)','ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + info.SubResourcePath)')
    if name=='ECMapCharacterActionWaitingIconView':
        text=text.replace('{\n\t[SerializeField]','{\n\tpublic IMapCharacterWaitingScene Scene { get; set; }\n\tpublic IMapCharacterWaitingActions Actions { get; set; }\n\n\t[SerializeField]',1)
        text=text.replace('UIUtils.Instantiate(mPrefabHandle.Result, mSlot, EUIInstantiateFlag.AutoActive)','MapCharacterWaitingInstantiation.Instantiate(Scene, mPrefabHandle.Result, mSlot)')
        text=text.replace('Parsers.Instance.ChatActionInfoParser.TryGetByMapCharActionId','Actions.TryGetByMapCharActionId')
    if any(s in text for s in ('Parsers.','Framework.','GLogger','Log.Error','UIUtils.')):raise ValueError('Unbound waiting-icon dependency')
    return 'using System;\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\nusing Zjcs.Official.MapCharacterViews;\nusing Zjcs.Official.ProfessionUI;\nnamespace '+NS+'\n{\n'+text+'\n}\n'

PORTS='''using System;
using UnityEngine;
namespace Zjcs.Official.MapCharacterWaiting
{
    // Only the read/event surface consumed by the original presentation view.
    public interface IMapCharacterActionWaitingState
    {
        event Action OnWaitingStartStateUpdated;
        bool ShouldShowLeaderWaitingIcon(long leaderPlayerId);
        bool TryGetLeaderWaitingActionId(long leaderPlayerId,out int playerActionId);
    }
    public interface IMapCharacterWaitingAction { string SubResourcePath { get; } }
    public interface IMapCharacterWaitingActions
    { bool TryGetByMapCharActionId(int playerActionId,out IMapCharacterWaitingAction info); }
    public interface IMapCharacterWaitingScene
    { GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays); }
    public static class MapCharacterWaitingInstantiation
    {
        // UIUtils.Instantiate(..., AutoActive) preserves all native local transforms.
        public static GameObject Instantiate(IMapCharacterWaitingScene scene,GameObject prefab,Transform parent)
        { var value=scene.Instantiate(prefab,parent,false);value.SetActive(true);return value; }
    }
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    inputs=source.verify_code_files([code/'client-source'/(n+'.cs') for n in (*NAMES,'UIUtils','EUIInstantiateFlag','IMapCharacterActionGroupHandle','MapCharacterActionGroupHandle')]+[code/'common-source/Common'/(n+'.cs') for n in ('ChatActionInfoParser','ChatActionInfo','TbChatActionInfo')])
    inputs.update(source.verify_code_files([code/'framework-firstpass-source/ResourceLoaderExtensions.cs']))
    for folder in (DEST,NATIVE):folder.mkdir(parents=True,exist_ok=True);meta(folder)
    for name in NAMES:
        p=DEST/(name+'.cs');p.write_text(convert(name,(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n');meta(p)
    p=DEST/'MapCharacterWaitingBindings.cs';p.write_text(PORTS,'utf8',newline='\n');meta(p)
    for folder,ns,refs in ((DEST,NS,['Zjcs.Official.EntityViews','Zjcs.Official.EntityLifecycle','Zjcs.Official.MapCharacterViews','Zjcs.Official.ProfessionUI']),
        (NATIVE,'Zjcs.Offline.World.NativeMapCharacterWaiting',[NS,'Zjcs.Official.ProfessionUI','Zjcs.Offline.World.NativeMap14SharedEntities','Config'])):
        p=folder/(ns+'.asmdef');p.write_text(json.dumps(dict(name=ns,references=refs,autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(p)
    for p in NATIVE.glob('*.cs'):meta(p)
    inputs[Path(__file__).relative_to(ROOT).as_posix()]=sha(Path(__file__).read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for folder in (DEST,NATIVE) for p in [Path(str(folder)+'.meta'),*folder.iterdir()] if p.is_file()}
    tables=source.prepared_path/'all-tables-source-manifest.json';proof=json.loads(tables.read_bytes());current=json.loads((source.prepared_path/'code-manifest.json').read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or not proof['completed'] or current['metadata_sha256']!=proof['metadata_sha256'] or sha((code/'global-metadata.dat').read_bytes())!=proof['metadata_sha256']:raise ValueError('Current table schema differs')
    inputs[tables.relative_to(ROOT).as_posix()]=sha(tables.read_bytes())
    original=source.prepared_path/'official-data/chat_action.g.bytes';row,=[r for r in proof['inputs'] if ROOT/r['path']==original]
    if sha(original.read_bytes())!=row['sha256']:raise ValueError('Changed current chat_action table')
    inputs[original.relative_to(ROOT).as_posix()]=row['sha256']
    folder=ROOT/'unity/Assets/Official/World/Shared/MapCharacterWaitingConfigCurrent/Resources/MapCharacterWaiting/Config';folder.mkdir(parents=True,exist_ok=True)
    p=folder/'chat_action.bytes';p.write_bytes(original.read_bytes());meta(p)
    p=folder/'catalog.json';p.write_text(json.dumps(dict(Manifest=source.version,Resource='MapCharacterWaiting/Config/chat_action',Sha256=row['sha256']),indent=2)+'\n','utf8',newline='\n');meta(p)
    for p in folder.iterdir():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    while folder!=ROOT/'unity/Assets/Official/World/Shared':
        meta(folder);p=Path(str(folder)+'.meta');outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes());folder=folder.parent
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original waiting-icon view and sprite binding. Preserves waiting-state subscription, lazy GUID load, AutoActive-only instantiation, action cache, parser lookup, default sprite fallback and resource release order. Shared parser runs unchanged; group state is an injected presentation dependency, with no offline multiplayer replacement. Native assets and complete player ownership remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
