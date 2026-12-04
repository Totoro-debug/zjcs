"""Exercise the source float view with the original client character fixture."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_world_player_input_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_character(work)
    project=work.resolve()/'world-unity'
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{
        'Zjcs.Official.MapUniformFloat','Zjcs.Offline.World.NativeMapUniformFloat'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';definition=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(definition.read_text('utf8'));data['references']=sorted(set(data['references'])|selected)
    definition.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_uniform_float_checks.cs',folder/'MapUniformFloatChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='if (iteration == 0) yield return WorldPlayerInputChecks.Verify(world, player, view, icon);'
    if text.count(anchor)!=1:raise ValueError('Review float validation character entry')
    path.write_text(text.replace(anchor,anchor+'\n            if (iteration == 0) yield return MapUniformFloatChecks.Verify(world, view);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
