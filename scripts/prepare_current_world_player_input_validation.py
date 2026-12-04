"""Exercise player input against the live original character view fixture."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_player_weapon_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_character(work)
    project=work.resolve()/'world-unity'
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{
        'Zjcs.Official.WorldPlayerInput','Zjcs.Offline.World.NativeWorldPlayerInput'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';definition=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(definition.read_text('utf8'));data['references']=sorted(set(data['references'])|selected|{'UniTask','Unity.ugui'})
    definition.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/world_player_input_checks.cs',folder/'WorldPlayerInputChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    replacements={
        'var target = new Target();':'var target = new Zjcs.Offline.World.NativeWorldPlayerInput.NativeWorldPlayerInputTargets(world.Assemblies);',
        'target.Original = original; return target;':'return target.Project(original);',
        'MonoBehaviour, IMapCharacterIcon':'MonoBehaviour, IMapCharacterIcon, Zjcs.Official.WorldPlayerInput.IMapPlayerInputIcons',
        'public readonly List<string> Events = new List<string>();':'public PlayerInfoUI MeInfoUI { get; set; }\n    public PlayerInfoUI OtherInfoUI { get; set; }\n    public readonly List<string> Events = new List<string>();',
        '((IECView)view).Unload();':'if (iteration == 0) yield return WorldPlayerInputChecks.Verify(world, player, view, icon);\n            ((IECView)view).Unload();',
    }
    for before,after in replacements.items():
        if text.count(before)!=1:raise ValueError('Review player input character fixture anchor: '+before)
        text=text.replace(before,after)
    path.write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
