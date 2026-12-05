"""Validate saved wardrobe restoration on the actual shared player runtime."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.MainlinePlayerState','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents'})
    folder=project/'Assets/Editor/SharedPlayerAppearanceValidation';folder.mkdir(parents=True,exist_ok=True)
    (folder/'Zjcs.Validation.SharedPlayerAppearance.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.SharedPlayerAppearance',references=sorted(modules),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/shared_player_appearance_checks.cs',folder/'SharedPlayerAppearanceChecks.cs')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeSharedPlayerAppearanceValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_SHARED_PLAYER_APPEARANCE_PASSED')
    anchor='        var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => points);'
    if text.count(anchor)!=1:raise ValueError('Review detached player fixture anchor')
    text=text.replace(anchor,'        SharedPlayerAppearanceChecks.Verify(world,save,_=>points);\n'+anchor)
    (folder/'NativeSharedPlayerAppearanceValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
