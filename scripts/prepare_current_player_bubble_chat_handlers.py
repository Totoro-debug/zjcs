"""Restore full current chat bubble handlers without online chat substitutes."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/PlayerBubbles'
RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-chat-handlers-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    names=('PlayerBubbleHandlerChat','PlayerBubbleHandlerChatMap')
    originals=[code/'client-source'/(n+'.cs') for n in (*names,'IMapMyCharacterManagerProxy','IMyMapController')]
    originals.extend(code/'common-source/Common'/(n+'.cs') for n in ('Player','Pos2d','GridTransformComponent','ChatInfo','ChatSystemMsgRuleInfo'))
    originals.extend((code/'common-source/MeManager.cs',code/'framework-firstpass-source/Framework/GAction.cs'))
    inputs=source.verify_code_files(originals);outputs={}
    pos=ROOT/'unity/Assets/Game/Runtime/Official/World/NativeTerrain/Common/Pos2d.cs'
    # Reuse the existing public metric, including its original subtraction and
    # integer overflow behavior; do not introduce a second distance formula.
    original=(code/'common-source/Common/Pos2d.cs').read_text('utf-8-sig');actual=pos.read_text('utf8')
    for signature in ('public static int Distance','public int Magnitude','public static Pos2d operator -'):
        if re.sub(r'\s+','',method(original,signature))!=re.sub(r'\s+','',method(actual,signature)):raise ValueError('Shared current position metric differs: '+signature)
    inputs[pos.relative_to(ROOT).as_posix()]=sha(pos.read_bytes())
    for name in names:
        text=(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^using (?:Common|Framework[^;]*);\n','',text)
        if name=='PlayerBubbleHandlerChat':
            text=text.replace('\tpublic override void MyEntity_OnStart','''    private IPlayerBubbleChatSession ChatSession { get; set; }
    private IChatContentServices ChatContent { get; set; }
    public void ConfigureChat(IPlayerBubbleChatSession session,IChatContentServices content)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original chat handler.");
        ChatSession=session??throw new ArgumentNullException(nameof(session));
        ChatContent=content??throw new ArgumentNullException(nameof(content));
    }

\tpublic override void MyEntity_OnStart''')
            text=text.replace('MeManager.MainPlayer','ChatSession.MainPlayer').replace('mMyCharacter.Component.IsRobot','RobotState.IsRobot')
            text=text.replace('ChannelTypeList.Contains(msg.ChannelType)','ChannelTypeList.Contains((ChatChannelType)msg.ChannelType)')
            text=text.replace('Parsers.Instance.ChatSystemMsgRuleInfoParser.Get','ChatContent.Rule')
        else:
            text=text.replace('\t[Inject]\n\tprivate IMapMyCharacterManagerProxy MapMyCharacterManager { get; set; }','''    private IPlayerBubbleMapCharacters MapMyCharacterManager { get; set; }
    public void ConfigureChatMap(IPlayerBubbleMapCharacters characters)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original map chat handler.");
        MapMyCharacterManager=characters??throw new System.ArgumentNullException(nameof(characters));
    }''')
            text=text.replace('MyEntity.Entity.GridTransform','MyEntity.Entity.GetComponent<GridTransformComponent>()')
        if any(v in text for v in ('[Inject]','MeManager.','Parsers.Instance','IMapMyCharacterManagerProxy')):raise ValueError('Unbound original chat handler '+name)
        target=DEST/(name+'.cs');target.write_text('''// Complete current original class; see player-bubble-chat-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ChatTips;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using GridTransformComponent=Zjcs.Official.EntityTransformViews.ECGridTransformData;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;
'''+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (DEST/'PlayerBubbleChatHandlerServices.cs',ROOT/'unity/Assets/Game/Runtime/Offline/World/NativePlayerBubbles/NativePlayerBubbleChatSession.cs'):
        meta(p)
        for q in (p,Path(str(p)+'.meta')):outputs[q.relative_to(ROOT).as_posix()]=sha(q.read_bytes())
    asm=DEST/'Zjcs.Official.PlayerBubbles.asmdef';data=json.loads(asm.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.MapCharacterViews','Zjcs.Official.EntityViews','Zjcs.Official.EntityTransformViews','Zjcs.Official.World.NativeTerrain'});asm.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n');outputs[asm.relative_to(ROOT).as_posix()]=sha(asm.read_bytes())
    asm=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativePlayerBubbles/Zjcs.Offline.World.NativePlayerBubbles.asmdef';data=json.loads(asm.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.ChatTips','Zjcs.World.NativeChatTips','Zjcs.Official.MapCharacterViews'});asm.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n');outputs[asm.relative_to(ROOT).as_posix()]=sha(asm.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/player_bubble_chat_handler_checks.cs',ROOT/'scripts/prepare_current_player_bubble_chat_handlers_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original chat and map chat handlers; original source order for lifecycle, sender/channel/robot gates, shared grid distance, ChangeSkill rule, priority replacement, close/deactivation and recycling. Main-player messages forward the existing original GAction directly. No online messaging or simulated player service; scene ownership and complete native player integration remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Restored complete current chat handlers',len(outputs))

if __name__=='__main__':prepare()
