"""Stage original tip lifecycle checks using the native ChatMsgTip legacy clip."""
from official_source import current_version
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_bubble_handlers_validation import prepare as prepare_handlers
from validation_assemblies import stage_runtime_modules
from native_spine_assets import sha

def prepare(work):
    prepare_handlers(work);stage_tips(work)

def stage_tips(work):
    project=work.resolve()/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.UiTips'})
    proof=json.loads((work/'current-ui-tips-source-manifest.json').read_bytes())
    if proof['manifest']!=current_version():raise ValueError('Pinned current tip source required')
    for relative,digest in proof['staged_outputs'].items():
        source=work/'ui-tips-assets'/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed staged native tip clip')
        target=project/'Assets/Official/UiTips'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    runtime=project/'Assets/UiTipsValidation';runtime.mkdir(parents=True,exist_ok=True)
    (runtime/'Zjcs.Validation.UiTips.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.UiTips',references=['Zjcs.Official.UiTips'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    (runtime/'OriginalUiTipsProbe.cs').write_text('using Zjcs.Official.UiTips;\npublic sealed class OriginalUiTipsProbe:ITips\n{\n public void Bind(AnimationFinishedEvent animation,float duration){myAnimation=animation;myAnimationTime=duration;}\n}\n','utf8',newline='\n')
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef';data=json.loads(path.read_bytes());data['references']=sorted(set(data['references'])|modules|{'Zjcs.Validation.UiTips'});path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/ui_tips_checks.cs',folder/'UiTipsChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return PlayerBubbleBehaviourChecks.VerifyHandlers(world, viewData, player);'
    if text.count(anchor)!=1:raise ValueError('Review native handler validation anchor')
    path.write_text(text.replace(anchor,anchor+'\n        yield return UiTipsChecks.Verify();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
