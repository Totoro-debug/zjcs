"""Stage original character waiting-icon parser and native lifecycle checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from native_spine_assets import sha

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeMapCharacterWaiting','Zjcs.Offline.ProfessionUI','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.MainlinePlayerState'})
    shutil.copytree(ROOT/'unity/Assets/Official/World/Shared/MapCharacterWaitingConfigCurrent',project/'Assets/Official/MapCharacterWaitingConfig',dirs_exist_ok=True)
    proof=work/'current-map-character-waiting-assets-source-manifest.json'
    if proof.is_file():
        for relative,h in json.loads(proof.read_bytes())['staged_outputs'].items():
            p=work/'map-character-waiting-assets'/relative
            if sha(p.read_bytes())!=h:raise ValueError('Changed native waiting-icon payload '+relative)
            target=project/'Assets/Official/MapCharacterWaitingNative'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    folder=project/'Assets/Editor/MapCharacterWaitingValidation';folder.mkdir(parents=True,exist_ok=True)
    (folder/'Zjcs.Validation.MapCharacterWaiting.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterWaiting',references=sorted(modules),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_character_waiting_checks.cs',folder/'MapCharacterWaitingChecks.cs')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeMapCharacterWaitingValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_MAP_CHARACTER_WAITING_PASSED')
    anchor='        bindings.Bind(viewData); bindings.Bind(viewData);'
    if text.count(anchor)!=1:raise ValueError('Review native character fixture anchor')
    text=text.replace(anchor,anchor+'\n        yield return MapCharacterWaitingChecks.Verify(world,viewData);')
    (folder/'NativeMapCharacterWaitingValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
