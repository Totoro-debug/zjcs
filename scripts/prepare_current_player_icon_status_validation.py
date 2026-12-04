"""Stage source status/slider checks against the actual shared Console data."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_icon_self_validation import prepare as prepare_self
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_self(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativePlayerIconStatus'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/player_icon_status_checks.cs',folder/'PlayerIconStatusChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='world.StartClient(player, 23, 22);'
    if text.count(anchor)!=1:raise ValueError('Review source native character startup')
    path.write_text(text.replace(anchor,anchor+'\n        yield return PlayerIconStatusChecks.Verify(world.Assemblies);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
