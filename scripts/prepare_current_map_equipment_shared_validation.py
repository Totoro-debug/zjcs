"""Stage live original equipment checks with the existing character fixture."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_character_equipment_validation import prepare as prepare_equipment
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_equipment(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeMapEquipmentPresentation'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';definition=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(definition.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    definition.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    source=ROOT/'unity/Assets/Official/World/Shared/SharedEquipmentConfiguration'
    target=project/'Assets/Official/World/Shared/SharedEquipmentConfiguration'
    shutil.copytree(source,target,dirs_exist_ok=True);shutil.copy2(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
    shutil.copy2(ROOT/'scripts/fixtures/map_equipment_shared_checks.cs',folder/'MapEquipmentSharedChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='var native = world.ClientCharacter;'
    if text.count(anchor)!=1:raise ValueError('Review original character fixture shared entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return MapEquipmentSharedChecks.Verify(world);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
