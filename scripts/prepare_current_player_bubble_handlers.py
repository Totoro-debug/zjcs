"""Restore complete current player bubble lifecycle and behaviour handlers."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/PlayerBubbles'
RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-handlers-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    originals=[code/'client-source'/(name+'.cs') for name in ('PlayerBubbleHandler','PlayerBubbleHandlerBehaviour')]
    originals.extend(code/'common-source/Common'/(name+'.cs') for name in ('ChatChannelType','PlayerChatStatusData','CharacterComponent','CharacterLiteStatusInfo','PlayerBehaviourStatusInfo','ChatChannelInfo','Player','LubanParserHelper','LubanKeyCsvParser','PlayerBehaviourStatusInfoParser','ChatChannelInfoParser','TbPlayerBehaviourStatusInfo','TbChatChannelInfo'))
    originals.extend((code/'common-source/MeManager.cs',code/'common-source/Parsers.cs',code/'client-source/CharacterLiteStatusInfoManager.cs'))
    originals.extend(code/'game-framework-source/GameFramework'/(name+'.cs') for name in ('SceneType','SceneData'))
    inputs=source.verify_code_files(originals);outputs={}
    expected=method(originals[-2].read_text('utf-8-sig'),'public enum SceneType')
    actual=method((ROOT/'unity/Assets/Game/Runtime/Official/HomeCamera/SceneType.cs').read_text('utf8'),'public enum SceneType')
    if re.sub(r'\s+','',expected)!=re.sub(r'\s+','',actual):raise ValueError('Shared current scene enum differs')
    for original in originals[:2]+[code/'common-source/Common/ChatChannelType.cs']:
        text=original.read_text('utf-8-sig').replace('namespace Common;\n','')
        text=re.sub(r'(?m)^using (?:Common|GameFramework|Framework[^;]*);\n','',text)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        if original.stem=='PlayerBubbleHandler':
            a='\tprivate void Awake()'
            port='''    protected IPlayerBubbleSceneManager SceneManager { get; private set; }
    protected IPlayerBubbleRobotState RobotState { get; private set; }
    protected IPlayerBubbleHandlerSession HandlerSession { get; private set; }
    public void Configure(IPlayerBubbleSceneManager scenes,IPlayerBubbleRobotState robot,IPlayerBubbleHandlerSession session)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original bubble handler before Awake.");
        SceneManager=scenes??throw new ArgumentNullException(nameof(scenes));
        RobotState=robot??throw new ArgumentNullException(nameof(robot));
        HandlerSession=session??throw new ArgumentNullException(nameof(session));
    }

'''
            text=text.replace(a,port+a).replace('MySceneManager.Instance','SceneManager')
            text=text.replace('mMyCharacter.Component.OnPlayerRobotStateUpdate','RobotState.OnPlayerRobotStateUpdate').replace('mMyCharacter.Component.IsRobot','RobotState.IsRobot')
            text=text.replace('MeManager.Instance != null && MeManager.Instance.GameData.IsGamePlayback','HandlerSession.HasMeManager && HandlerSession.IsGamePlayback')
            text=text.replace('Object.op_Implicit((Object)(object)mEntityComp)','mEntityComp')
        elif original.stem=='PlayerBubbleHandlerBehaviour':
            text=text.replace('ICharacterLiteStatusInfoManager','IPlayerBubbleLiteStatusInfoManager')
            text=text.replace('\t[Inject]\n\tprivate IPlayerBubbleLiteStatusInfoManager CharacterLiteStatusInfoManager { get; set; }','''    private IPlayerBubbleLiteStatusInfoManager CharacterLiteStatusInfoManager { get; set; }
    private IPlayerBubbleStatusRules StatusRules { get; set; }
    public void ConfigureStatus(IPlayerBubbleLiteStatusInfoManager statuses,IPlayerBubbleStatusRules rules)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original status handler.");
        CharacterLiteStatusInfoManager=statuses??throw new ArgumentNullException(nameof(statuses));
        StatusRules=rules??throw new ArgumentNullException(nameof(rules));
    }''')
            text=text.replace('mMyCharacter.Component.IsRobot','RobotState.IsRobot')
            text=text.replace('Parsers.Instance.PlayerBehaviourStatusInfoParser.Get','StatusRules.Behaviour').replace('Parsers.Instance.ChatChannelInfoParser.Get','StatusRules.ChatChannel')
            text=text.replace('MeManager.MainPlayer','HandlerSession.MainPlayer')
        if any(token in text for token in ('[Inject]','Parsers.Instance','MeManager.','MySceneManager.')):raise ValueError('Unbound current handler dependency '+original.stem)
        header='''// Complete current original class; see player-bubble-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;
using SceneType=Zjcs.Official.HomeCamera.SceneType;
using SceneData=Zjcs.Official.PlayerBubbles.IPlayerBubbleSceneData;
using CharacterLiteStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleLiteStatusInfo;
using PlayerBehaviourStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourData;
using PlayerChatStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleChatStatusData;
using PlayerBehaviourStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourRule;
'''
        target=DEST/original.name;target.write_text(header+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    ports=DEST/'PlayerBubbleHandlerServices.cs';meta(ports)
    for p in (ports,Path(str(ports)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    platform=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativePlayerBubbles'
    for name in ('NativePlayerBubbleHandlerBindings','NativePlayerBubbleLocalStatuses','NativePlayerBubbleStatusConfiguration'):
        path=platform/(name+'.cs');meta(path)
        for p in (path,Path(str(path)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    tables=source.prepared_path/'all-tables-source-manifest.json';proof=json.loads(tables.read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or not proof['completed']:raise ValueError('Current complete table recovery required')
    code_receipt=json.loads((source.prepared_path/'code-manifest.json').read_bytes())
    # The extraction receipt can be rewritten while retaining the same pinned
    # APK and metadata. Schema identity is the original metadata payload.
    if code_receipt['manifest']!=source.version or code_receipt['apk_sha256']!=source.apk_sha256 or code_receipt['metadata_sha256']!=proof['metadata_sha256'] or proof['metadata_sha256']!=sha((code/'global-metadata.dat').read_bytes()):raise ValueError('Current bubble table schema recovery differs')
    inputs[tables.relative_to(ROOT).as_posix()]=sha(tables.read_bytes())
    folder=ROOT/'unity/Assets/Official/World/Shared/PlayerBubbleHandlerConfigCurrent/Resources/PlayerBubbles/Status';folder.mkdir(parents=True,exist_ok=True);entries=[]
    for config,name in (('PlayerBehaviourStatusInfo','player_behaviour_status'),('ChatChannelInfo','chat_channel')):
        path=source.prepared_path/'official-data'/(name+'.g.bytes')
        row,=[r for r in proof['inputs'] if ROOT/r['path']==path]
        if sha(path.read_bytes())!=row['sha256']:raise ValueError('Changed current original bubble table '+name)
        inputs[path.relative_to(ROOT).as_posix()]=row['sha256'];target=folder/(name+'.bytes');target.write_bytes(path.read_bytes());meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        entries.append(dict(Config=config,Resource='PlayerBubbles/Status/'+name,Sha256=row['sha256']))
    target=folder/'catalog.json';target.write_text(json.dumps(dict(Manifest=source.version,Entries=entries),indent=2)+'\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    parent=folder
    while parent!=ROOT/'unity/Assets/Official/World/Shared':
        meta(parent);p=Path(str(parent)+'.meta');outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes());parent=parent.parent
    for p in (Path(__file__),ROOT/'scripts/fixtures/player_bubble_handler_checks.cs',ROOT/'scripts/prepare_current_player_bubble_handlers_validation.py',ROOT/'unity/Assets/Game/Runtime/Official/HomeCamera/SceneType.cs',ROOT/'unity/Assets/Game/Runtime/Official/SharedConfig/FileLoader.cs',ROOT/'unity/Assets/Game/Runtime/Official/SharedConfig/IFileLoader.cs',ROOT/'unity/Assets/Game/Runtime/Official/SharedConfig/ConfigManager.Jobs.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        scope='Complete original player bubble base and behaviour handlers with explicit scene, original robot state, session, status subscription and parser ports. Preserves lifecycle and callback ordering, active-scene/robot/playback gates, add-before-remove status set differences, null dictionaries, configured trigger selection and original chat channel predicates. Native bindings read the same original shared character and player; local initial callbacks are scheduled by the host and later changes forward original Player events. Both current raw configuration tables use original parsers within the existing configuration scope, restoring the previous loader and path bindings. Chat handlers, scene ownership and full player integration are separate boundaries.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
