"""Stage native source chat-tip and player chat-bubble runtime checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_current_chat_emoji_validation import prepare as prepare_emoji
from native_spine_assets import sha

def prepare(work):
    prepare_emoji(work);stage_chat(work)

def stage_chat(work):
    project=work.resolve()/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.World.NativeChatTips','Zjcs.Official.PlayerBubbles','Zjcs.World.NativeChatEmoji','Zjcs.Official.LanguageGraphics','Zjcs.Offline.World.MainlinePlayerState'})
    shutil.copytree(ROOT/'unity/Assets/Official/World/Shared/ChatTipsConfigCurrent',project/'Assets/Official/ChatTipsConfig',dirs_exist_ok=True)
    proof=json.loads((work/'current-chat-tip-assets-source-manifest.json').read_bytes())
    for relative,digest in proof['staged_outputs'].items():
        source=work/'chat-tip-assets'/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed staged original chat-tip resource '+relative)
        target=project/'Assets/Official/ChatTipsNative'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    runtime=project/'Assets/ChatTipValidation';runtime.mkdir(parents=True,exist_ok=True)
    (runtime/'Zjcs.Validation.ChatTips.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.ChatTips',references=sorted(modules|{'Config','Unity.TextMeshPro','Unity.ugui'}),autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/chat_tip_checks.cs',runtime/'ChatTipChecks.cs');shutil.copy2(ROOT/'scripts/fixtures/chat_tip_player_runner.cs',runtime/'ChatTipPlayerValidationRunner.cs')
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef';data=json.loads(path.read_bytes());data['references']=sorted(set(data['references'])|modules|{'Zjcs.Validation.ChatTips'});path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    previous=folder/'ChatTipChecks.cs'
    if previous.exists():previous.unlink()
    if Path(str(previous)+'.meta').exists():Path(str(previous)+'.meta').unlink()
    shutil.copy2(ROOT/'scripts/fixtures/chat_tip_player_build.cs',folder/'ChatTipPlayerBuildValidation.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return ChatEmojiChecks.Verify(world);'
    text=text.replace('yield return PlayerBubbleBehaviourChecks.VerifyChatTips(world);','yield return ChatTipChecks.Verify(world);')
    if 'yield return ChatTipChecks.Verify(world);' not in text:
        if text.count(anchor)!=1:raise ValueError('Review original chat tip validation anchor')
        text=text.replace(anchor,anchor+'\n        yield return ChatTipChecks.Verify(world);')
    path.write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
