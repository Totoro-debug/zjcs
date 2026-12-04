"""Stage complete map HP effect checks on the isolated native character project."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_icon_status_validation import prepare as prepare_status
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_status(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.BattleUnitUI'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_hp_slider_effect_checks.cs',folder/'MapHpSliderEffectChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='yield return PlayerIconStatusChecks.Verify(world.Assemblies);'
    if text.count(anchor)!=1:raise ValueError('Review source native character startup')
    path.write_text(text.replace(anchor,anchor+'\n        yield return MapHpSliderEffectChecks.Verify();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
