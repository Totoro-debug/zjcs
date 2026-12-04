"""Stage actual attachment pooling, projection, culling and render checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_bubble_core_validation import prepare as prepare_core
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_core(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.WorldToUI'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/world_to_ui_followers_checks.cs',folder/'WorldToUiFollowersChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return PlayerBubbleCoreChecks.Verify();'
    if text.count(anchor)!=1:raise ValueError('Review source bubble core checks')
    path.write_text(text.replace(anchor,anchor+'\n        yield return WorldToUiFollowersChecks.Verify();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
