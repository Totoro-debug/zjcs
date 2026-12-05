"""Stage native managed-reference import checks for the current player bindings."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.MapCharacterViews','Zjcs.Official.MapCharacterEffects','Zjcs.Official.PartnersUI','Zjcs.Official.World.Map13MiniMapWindows','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.MainlinePlayerState'})
    runtime=project/'Assets/PlayerManagedSerializationValidation';runtime.mkdir(parents=True,exist_ok=True)
    (runtime/'Zjcs.Validation.PlayerManagedSerialization.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.PlayerManagedSerialization',references=sorted(modules),autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/island_player_managed_serialization_probe.cs',runtime/'IslandPlayerManagedSerializationProbe.cs')
    editor=runtime/'Editor';editor.mkdir(exist_ok=True)
    (editor/'Zjcs.Validation.PlayerManagedSerialization.Editor.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.PlayerManagedSerialization.Editor',references=sorted(modules|{'Zjcs.Validation.PlayerManagedSerialization'}),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/island_player_managed_serialization_validation.cs',editor/'IslandPlayerManagedSerializationValidation.cs')
    regression=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeMapCharacterSerializationRegression').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_MAP_CHARACTER_SERIALIZATION_REGRESSION_PASSED')
    (editor/'NativeMapCharacterSerializationRegression.cs').write_text(regression,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
