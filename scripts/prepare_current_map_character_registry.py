"""Restore complete current character manager and scene proxy implementations."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_requests import method
from prepare_unity_story_playable_runtime import logging_adapter

NS='Zjcs.Official.MapCharacterRegistry'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterRegistry'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMapCharacterRegistry'
RECEIPT=ROOT/'assets/reference/official-map/current-map-character-registry-source-manifest.json'
NAMES=('MapMyCharacterManager','MapMyCharacterManagerProxy')

def convert(name,raw):
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*|GFrameCore[^;]*|Microsoft[^;]*|ZLogger|R3);\n','',raw)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    if name=='MapMyCharacterManager':
        text=text.replace('public readonly struct MyCharacterEnumrator(Dictionary<long, IMyMapController> dict)','public readonly struct MyCharacterEnumrator')
        text=text.replace('private readonly Dictionary<long, IMyMapController> mDict = dict;','private readonly Dictionary<long, IMyMapController> mDict;\n\n\t\tpublic MyCharacterEnumrator(Dictionary<long, IMyMapController> dict) { mDict = dict; }')
        text=re.sub(r'\t\[Inject\]\n\tprivate ILogger<MapMyCharacterManager> Logger \{ get; set; \}\n','',text)
        start=text.index('\t\t\tILogger logger =');end=text.index('\n',text.index('GZLoggerExtensions.Error(',start))
        text=text[:start]+'\t\t\tUnityEngine.Debug.LogError($"AddCharacter failed, PlayerId 重复了 :{playerId}, preEntId:{ecEntity?.Id}, preEntClassId:{ecEntity?.ClassId}, curEntId:{ecEntity2?.Id}, curEntClassId:{ecEntity2?.ClassId}");'+text[end:]
        text=re.sub(r'\bEcEntity\b','ECViewEntityData',text)
    else:
        text=text.replace('private DisposableBag mDisposableBag;','private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();\n\n\tpublic IMapCharacterContext Context { get; set; }')
        text=text.replace('mDisposableBag = default;','mDisposableBag = new ProfessionResourceOperationBag();')
        text=re.sub(r'Disposable.AddTo<IDisposable>\((mManager\.[^;]+), ref mDisposableBag\);',r'mDisposableBag.Add(\1);',text)
    if any(s in text for s in ('[Inject]','ILogger','ZLogger','Disposable.AddTo')) or re.search(r'\bDisposableBag\b',text):raise ValueError('Unbound character-manager dependency '+name)
    return '// Complete current source, with scene/platform dependencies explicitly ported.\nnamespace '+NS+'\n{\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\nusing Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.MapCharacterViews;\nusing Zjcs.Official.StoryPlayables;\nusing ProfessionResourceOperationBag=Zjcs.Official.ProfessionUI.ProfessionResourceOperationBag;\n'+text+'\n}\n'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code';events=code/'framework-firstpass-source/Framework/GAction.cs'
    inputs=source.verify_code_files([code/'client-source'/(n+'.cs') for n in NAMES]+[events])
    # Both event arities are full existing source ports, including observer
    # versioning, callback order, disposal and safe exception continuation.
    event_port=ROOT/'unity/Assets/Game/Runtime/Official/StoryPlayables/GAction.cs';norm=lambda text:re.sub(r'\s+','',text)
    for signature in ('public sealed class GAction<T>','public sealed class GAction<T1, T2>'):
        expected,_=logging_adapter(method(events.read_text('utf-8-sig'),signature));expected=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',expected)
        if norm(expected)!=norm(method(event_port.read_text('utf8'),signature)):raise ValueError('Current shared character event source differs: '+signature)
    inputs[event_port.relative_to(ROOT).as_posix()]=sha(event_port.read_bytes())
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    for name in NAMES:
        p=DEST/(name+'.cs');p.write_text(convert(name,(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n');meta(p)
    p=DEST/(NS+'.asmdef');p.write_text(json.dumps(dict(name=NS,autoReferenced=False,references=['Zjcs.Official.MapCharacterViews','Zjcs.Official.EntityViews','Zjcs.Official.EntityLifecycle','Zjcs.Official.StoryPlayables','Zjcs.Official.ProfessionUI']),indent=2)+'\n','utf8',newline='\n');meta(p)
    NATIVE.mkdir(parents=True,exist_ok=True);meta(NATIVE);meta(NATIVE/'NativeMapCharacterManagerBindings.cs')
    p=NATIVE/'Zjcs.Offline.World.NativeMapCharacterRegistry.asmdef';p.write_text(json.dumps(dict(name='Zjcs.Offline.World.NativeMapCharacterRegistry',autoReferenced=False,references=[NS,'Zjcs.Official.MapCharacterViews','Zjcs.Official.EntityLifecycle','Zjcs.Official.EntityRadar','Zjcs.Official.MapCharacterExtenders','Zjcs.Official.StoryPlayables','Zjcs.Official.World.NativeTerrain']),indent=2)+'\n','utf8',newline='\n');meta(p)
    for relative in ('scripts/prepare_current_map_character_registry.py','scripts/prepare_current_map_character_registry_validation.py','scripts/fixtures/map_character_registry_checks.cs','unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionImageResourceBridge.cs'):
        inputs[relative]=sha((ROOT/relative).read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for folder in (DEST,NATIVE) for p in [Path(str(folder)+'.meta'),*folder.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original map character registry and proxy, preserving nonpositive ID filtering, duplicate rejection, dictionary enumeration, initializing/main-controller state, event order, unconditional remove notification, manager replacement and proxy disposal. Existing current GAction arities are verified against full source. Context is supplied by the owning map; formal scene and dependent manager integration remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
