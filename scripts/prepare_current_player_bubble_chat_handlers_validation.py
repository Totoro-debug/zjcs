"""Stage original chat-handler lifecycle checks into the existing Player fixture."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_current_chat_tips_validation import stage_chat

def prepare(work):
    stage_chat(work);project=work/'world-unity'
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativePlayerBubbles','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.NativeMap14SharedViews'})
    runtime=project/'Assets/ChatTipValidation';asm=runtime/'Zjcs.Validation.ChatTips.asmdef';data=json.loads(asm.read_bytes());data['references']=sorted(set(data['references'])|modules);asm.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/player_bubble_chat_handler_checks.cs',runtime/'PlayerBubbleChatHandlerChecks.cs')
    path=runtime/'ChatTipChecks.cs';text=path.read_text('utf8');anchor='Need(followers.Recycled==5&&tip.FollowerAttachment.Follower==null,'
    if text.count(anchor)!=1:raise ValueError('Review chat handler fixture insertion point')
    index=text.index('Object.Destroy(owner);',text.index(anchor))
    text=text[:index]+'yield return VerifyChatHandlers(world,content,instantiation,native,system,owner);'+text[index:]
    path.write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
