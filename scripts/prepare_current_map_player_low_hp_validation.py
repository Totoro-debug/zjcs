"""Stage low-HP visibility checks with the original shared character identity."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_player_hp_subscription_validation import prepare as prepare_hp
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_hp(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.HomePlayerPanelUI','Zjcs.Offline.HomePlayerHealthUI'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    resources=project/'Assets/Game/Resources/Home';resources.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'unity/Assets/Game/Resources/Home/player-health-ui.json',resources/'player-health-ui.json')
    shutil.copy2(ROOT/'scripts/fixtures/map_player_low_hp_checks.cs',folder/'MapPlayerLowHpChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='var clients = new NativeMap14ClientComponentBindings(world.Assemblies); clients.Bind(viewData);'
    if text.count(anchor)!=1:raise ValueError('Review source native character binding')
    path.write_text(text.replace(anchor,anchor+'\n        yield return MapPlayerLowHpChecks.Verify(viewData.GetComponent<Zjcs.Official.EntityClientComponents.CharacterComponentData>(),731);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
