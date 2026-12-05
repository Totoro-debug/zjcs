"""Stage current original chat emoji configuration and native renderer checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_ui_tips_validation import prepare as prepare_tips
from validation_assemblies import stage_runtime_modules
from native_spine_assets import sha

def prepare(work):
    prepare_tips(work);stage_emoji(work)

def stage_emoji(work):
    project=work.resolve()/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.World.NativeChatEmoji','Zjcs.Official.LanguageGraphics'})
    source=ROOT/'unity/Assets/Official/World/Shared/ChatEmojiConfigCurrent'
    shutil.copytree(source,project/'Assets/Official/ChatEmojiConfig',dirs_exist_ok=True)
    proof=json.loads((work/'current-chat-emoji-assets-source-manifest.json').read_bytes())
    for relative,digest in proof['staged_outputs'].items():
        source=work/'chat-emoji-assets'/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed original staged emoji asset '+relative)
        target=project/'Assets/Official/ChatEmojiNative'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    folder=project/'Assets/Editor/IslandNpcViewsValidation';path=folder/'Zjcs.Validation.IslandNpcViews.asmdef';data=json.loads(path.read_bytes());data['references']=sorted(set(data['references'])|modules);path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/chat_emoji_checks.cs',folder/'ChatEmojiChecks.cs')
    shutil.copy2(ROOT/'scripts/fixtures/chat_emoji_native_checks.cs',folder/'ChatEmojiNativeChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return UiTipsChecks.Verify();'
    if 'yield return ChatEmojiChecks.Verify(world);' not in text:
        if text.count(anchor)!=1:raise ValueError('Review original emoji validation anchor')
        path.write_text(text.replace(anchor,anchor+'\n        yield return ChatEmojiChecks.Verify(world);'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
