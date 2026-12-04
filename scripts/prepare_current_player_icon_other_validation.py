"""Stage complete source player-icon checks with native character regression."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_uniform_float_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_character(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.TeamUI'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/player_icon_other_checks.cs',folder/'PlayerIconOtherChecks.cs')
    for name in ('ProfessionPlayerInfoValidation','ProfessionValidationWorkspace'):
        shutil.copy2(ROOT/'unity/Assets/Game/Editor/ProfessionUI'/(name+'.cs'),folder/(name+'.cs'))
    shutil.copy2(ROOT/'unity/Assets/Game/Editor/OfficialMap12PlayModeAcceptance.TeamIcons.cs',folder/'OfficialMap12PlayModeAcceptance.TeamIcons.cs')
    shutil.copy2(ROOT/'scripts/fixtures/legacy_player_icon_regression.cs',folder/'LegacyPlayerIconRegression.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='yield return MapPlayerWeaponChecks.Verify();'
    if text.count(anchor)!=1:raise ValueError('Review source weapon check entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return PlayerIconOtherChecks.Verify();\n        yield return Zjcs.Editor.OfficialMap12PlayModeAcceptance.VerifyCurrentIconRegression();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
