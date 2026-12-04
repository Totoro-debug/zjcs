"""Stage actual HP endpoint and inherited player subscription lifecycle checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_hp_slider_effect_validation import prepare as prepare_effect
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_effect(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.HomePlayerPanelUI'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_player_hp_subscription_checks.cs',folder/'MapPlayerHpSubscriptionChecks.cs')
    path=folder/'MapHpSliderEffectChecks.cs';text=path.read_text('utf8')
    anchor='effect.WhenMapFront=true;ports.Root=root;ports.Available=true;ports.Front=false;'
    if text.count(anchor)!=1:raise ValueError('Review source map HP fixture ownership')
    path.write_text(text.replace(anchor,'yield return MapPlayerHpSubscriptionChecks.Verify(effect);\n        '+anchor),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
