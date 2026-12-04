"""Stage source weapon follow/fade checks in the isolated character fixture."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_equipment_shared_validation import prepare as prepare_equipment
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_equipment(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.MapPlayerWeaponViews'})
    # The original fade class consumes the same Spine SDK as the native renderer.
    shutil.copytree(ROOT/'unity/Assets/Spine/Runtime',project/'Assets/Spine/Runtime',dirs_exist_ok=True)
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules|{'spine-unity','spine-csharp'})
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_player_weapon_checks.cs',folder/'MapPlayerWeaponChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return MapCharacterEquipmentChecks.Verify();'
    if text.count(anchor)!=1:raise ValueError('Review original equipment fixture entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return MapPlayerWeaponChecks.Verify();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
