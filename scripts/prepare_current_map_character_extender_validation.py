"""Stage original sliding arrows against an isolated real shared-world character."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.MapCharacterExtenders','Zjcs.Official.World.Map13MiniMapWindows','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.MainlinePlayerState'})
    proof=json.loads((work/'current-map-character-extender-assets-source-manifest.json').read_bytes())
    for relative,digest in proof['staged_outputs'].items():
        source=work/'character-extender-assets'/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed staged arrow asset '+relative)
        target=project/'Assets/Official/World/Shared/NativeCharacterExtendersCurrent'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    folder=project/'Assets/MapCharacterExtenderValidation';folder.mkdir(exist_ok=True)
    (folder/'Zjcs.Validation.MapCharacterExtenders.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterExtenders',references=sorted(modules),autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_character_extender_checks.cs',folder/'MapCharacterExtenderChecks.cs')
    editor=folder/'Editor';editor.mkdir(exist_ok=True)
    (editor/'Zjcs.Validation.MapCharacterExtenders.Editor.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterExtenders.Editor',references=sorted(modules|{'Zjcs.Validation.MapCharacterExtenders'}),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeMapCharacterExtendersValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_MAP_CHARACTER_EXTENDERS_PASSED')
    needle='            Need(view.GetCharacterRegionLightHandler() != null && slot.transform.childCount == 1, "Original local extension prefab and region-light reference");'
    if text.count(needle)!=1:raise ValueError('Original world-character fixture anchor changed')
    text=text.replace(needle,needle+'\n            if(iteration==0)yield return MapCharacterExtenderChecks.Verify(view);')
    (editor/'NativeMapCharacterExtendersValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
