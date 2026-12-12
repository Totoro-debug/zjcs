"""Stage full status bubble state and coroutine checks on the native player project."""
from official_source import current_version
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_world_to_ui_followers_validation import prepare as prepare_followers
from validation_assemblies import stage_runtime_modules
from native_spine_assets import sha

def prepare(work):
    prepare_followers(work)
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.PlayerBubbles','Zjcs.Offline.World.NativePlayerBubbles'})
    source=ROOT/'unity/Assets/StreamingAssets/Cooking/cooking.json'
    target=project/'Assets/StreamingAssets/Cooking/cooking.json';target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    proof=json.loads((work/'current-player-bubble-behaviour-assets-source-manifest.json').read_text('utf8'))
    if proof['manifest']!=current_version():raise ValueError('Pinned current native status assets required')
    for relative,digest in proof['staged_outputs'].items():
        source=work/'player-bubble-behaviour-assets'/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed staged original bubble asset '+relative)
        target=project/'Assets/Official/PlayerBubbles'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_text('utf8'));data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/player_bubble_behaviour_checks.cs',folder/'PlayerBubbleBehaviourChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='world.StartClient(player, 23, 22);'
    if text.count(anchor)!=1:raise ValueError('Review source native character startup')
    path.write_text(text.replace(anchor,anchor+'\n        yield return PlayerBubbleBehaviourChecks.Verify(world.Assemblies);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
