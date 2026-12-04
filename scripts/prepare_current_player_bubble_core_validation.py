"""Stage priority and lifecycle checks for complete original player bubble classes."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_player_low_hp_validation import prepare as prepare_hp
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_hp(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.PlayerBubbles'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/player_bubble_core_checks.cs',folder/'PlayerBubbleCoreChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='world.StartClient(player, 23, 22);'
    if text.count(anchor)!=1:raise ValueError('Review source native character startup')
    path.write_text(text.replace(anchor,'yield return PlayerBubbleCoreChecks.Verify();\n        '+anchor),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
