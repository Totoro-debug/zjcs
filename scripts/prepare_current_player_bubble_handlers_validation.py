"""Stage full native handler lifecycle against the actual local player and parsers."""
import argparse,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_bubble_behaviour_validation import prepare as prepare_behaviour

def prepare(work):
    prepare_behaviour(work);stage_handlers(work)

def stage_handlers(work):
    project=work.resolve()/'world-unity'
    source=ROOT/'unity/Assets/Official/World/Shared/PlayerBubbleHandlerConfigCurrent'
    shutil.copytree(source,project/'Assets/Official/PlayerBubbleHandlerConfigCurrent',dirs_exist_ok=True)
    folder=project/'Assets/Editor/IslandNpcViewsValidation';shutil.copy2(ROOT/'scripts/fixtures/player_bubble_handler_checks.cs',folder/'PlayerBubbleHandlerChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='var clients = new NativeMap14ClientComponentBindings(world.Assemblies); clients.Bind(viewData);'
    if text.count(anchor)!=1:raise ValueError('Review source native character binding anchor')
    path.write_text(text.replace(anchor,anchor+'\n        yield return PlayerBubbleBehaviourChecks.VerifyHandlers(world, viewData, player);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
