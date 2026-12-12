"""Restore current complete chat tip, message strategies and player chat bubble."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/ChatTips'
RECEIPT=ROOT/'assets/reference/official-map/current-chat-tips-source-manifest.json'
NAMES=('ChatMsgTip','IChatMsgProvider','ChatHyperLinkClickListener','ChatHyperLinkClickHandler','SimpleContentStrategy','SimpleContentStrategyDialog','SimpleContentStrategyEmoji','SimpleContentStrategySendRedPacket','SimpleContentStrategySystem')
ENUMS=('ChatMsgType','ChatContentType','ChatHyperLinkType','ChatSystemMsgRuleType')

def clean(text):
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*);\n','',text)
    return re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)

HEADER='''// Complete current original class; see current-chat-tips receipt.
namespace Zjcs.Official.ChatTips
{
using Object=UnityEngine.Object;
using IWindowOperator=Zjcs.Official.ProfessionUI.IWindowOperator;
using UITouchPass=Zjcs.Official.PartnersUI.UITouchPass;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataDialog=Zjcs.Official.ChatTips.IChatContentDataDialog;
using ChatContentDataEmoji=Zjcs.Official.ChatTips.IChatContentDataEmoji;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatContentDataSendRedPacket=Zjcs.Official.ChatTips.IChatContentDataSendRedPacket;
using ChatHyperLinkData=Zjcs.Official.ChatTips.IChatHyperLinkData;
using SystemMsgDetailDataStrategy=Zjcs.Official.ChatTips.IChatSystemDetailStrategy;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using AutoAlignForSingleMultiLineText=Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;
using Zjcs.Official.UiTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.WorldToUI;
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    originals=[code/'client-source'/(n+'.cs') for n in (*NAMES,'PlayerBubbleChat','ChatOperUtils','AutoAlignForSingleMultiLineText','ChatHyperLinkClickHandlerFactory')]
    originals.extend(code/'common-source/Common'/(n+'.cs') for n in (*ENUMS,'ChatInfo','ChatContentData','ChatContentDataDialog','ChatContentDataEmoji','ChatContentDataSystem','ChatContentDataSendRedPacket','ChatSystemMsgDetailData','ChatHyperLinkData','ChatSystemMsgRuleInfo','ChatSystemMsgRuleInfoParser','TbChatSystemMsgRuleInfo','LanguageUtils'))
    inputs=source.verify_code_files(originals);outputs={};DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    safe_original=code/'framework-firstpass-source/Framework/SafeAction.cs';inputs.update(source.verify_code_files([safe_original]))
    callback=method(safe_original.read_text('utf-8-sig'),'public class SafeAction\n')
    callback=re.sub(r'GLoggerErrorInterpolatedStringHandler message =.*?Log.Error\(exception, ref message,[^\n]*;','UnityEngine.Debug.LogException(exception);',callback,flags=re.S)
    formal=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/SafeAction.cs';actual=method(formal.read_text('utf8'),'public class SafeAction\n')
    norm=lambda s:re.sub(r'\s+','',s)
    if norm(callback)!=norm(actual):raise ValueError('Current shared callback implementation differs from original full class')
    inputs[formal.relative_to(ROOT).as_posix()]=sha(formal.read_bytes())
    target=ROOT/'unity/Assets/Game/Runtime/Official/HomeCamera/SafeAction0.cs';target.write_text('// Complete current zero-argument sibling of the shared callback class.\nusing System;\nusing System.Collections.Generic;\nnamespace Zjcs.Official.HomeCamera\n{\n'+callback+'\n}\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    ui_asm=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/Zjcs.Official.WorldUI.asmdef';data=json.loads(ui_asm.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.HomeCamera'});ui_asm.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    align=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldAutoAlignForSingleMultiLineText.cs'
    for p in (align,ui_asm):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    assembly=DEST/'Zjcs.Official.ChatTips.asmdef';assembly.write_text(json.dumps(dict(name='Zjcs.Official.ChatTips',references=['Zjcs.Official.UiTips','Zjcs.Official.ChatEmoji','Zjcs.Official.WorldUI','Zjcs.Official.WorldToUI','Zjcs.Official.ProfessionUI','Zjcs.Official.PartnerDialoguePlaybackUI','Unity.TextMeshPro','Unity.ugui'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    for name in NAMES:
        text=clean((code/'client-source'/(name+'.cs')).read_text('utf-8-sig'))
        text=re.sub(r'\t\[Inject\]\n\tprivate [^\n]+ \{ get; set; \}\n','',text)
        if name=='ChatMsgTip':
            text=text.replace('\tpublic void Show(ChatInfo msg)','''    private IChatContentServices Services { get; set; }
    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IChatContentServices services,IWorldToUIManager followers)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind original chat tip before Awake.");
        Services=services??throw new ArgumentNullException(nameof(services));
        WorldToUIManager=followers??throw new ArgumentNullException(nameof(followers));
    }

\tpublic void Show(ChatInfo msg)''')
            text=text.replace('ChatOperUtils.GetSimpleContentStrategy(ChatMsg, ServiceProvider)','ChatSimpleContentFactory.GetSimpleContentStrategy(ChatMsg, Services)').replace('Parsers.Instance.ChatSystemMsgRuleInfoParser.Get','Services.Rule')
        elif name=='ChatHyperLinkClickListener':
            text=text.replace('\tprivate void Awake()','''    private IChatContentServices Services { get; set; }
    public void Configure(IChatContentServices services)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind original chat link listener before Awake.");
        Services=services??throw new ArgumentNullException(nameof(services));
    }

\tprivate void Awake()''').replace('Object.op_Implicit((Object)(object)mUiTouchPass)','mUiTouchPass')
            text=text.replace('ChatHyperLinkClickHandlerFactory.GetHyperLinkClickHandler(mServiceProvider, value.Type)','Services.CreateHyperLinkHandler(value.Type)')
        elif name=='SimpleContentStrategy':
            text=text.replace('\tprotected Action<long, string> mCallback;','''\tprotected Action<long, string> mCallback;
    protected IChatContentServices Services { get; private set; }
    public void Configure(IChatContentServices services){Services=services??throw new ArgumentNullException(nameof(services));}''')
        elif name=='SimpleContentStrategyDialog':
            text=text.replace('ChatOperUtils.TranslateInputStr(chatContentDataDialog.Dialog, msg.HyperLinkInfos, msg.MentionedPlayers, GlobalColors.Value, ChatSettings.Value, ServiceProvider)','ChatTextFormatting.TranslateInputStr(chatContentDataDialog.Dialog, msg.HyperLinkInfos, msg.MentionedPlayers, Services)')
        elif name in ('SimpleContentStrategyEmoji','SimpleContentStrategySendRedPacket'):
            text=text.replace('LanguageManager.Instance.GetText','Services.Text').replace('LanguageUtils.GetEmojiNameKey','ChatTextFormatting.GetEmojiNameKey')
        elif name=='SimpleContentStrategySystem':
            text=text.replace('Parsers.Instance.ChatSystemMsgRuleInfoParser.Get','Services.Rule').replace('SystemMsgDetailDataFactory.CreateStrategy(chatContentDataSystem.Data, ServiceProvider)','Services.CreateSystemDetail(chatContentDataSystem.Data)')
        if any(t in text for t in ('[Inject]','ServiceProvider','Parsers.Instance','GlobalColors.Value','ChatSettings.Value')):raise ValueError('Unbound chat dependency '+name)
        p=DEST/(name+'.cs');p.write_text(HEADER+text.rstrip()+'\n}\n','utf8',newline='\n');meta(p)
    for name in ENUMS:
        text=clean((code/'common-source/Common'/(name+'.cs')).read_text('utf-8-sig')).replace('namespace Common;\n','')
        p=DEST/(name+'.cs');p.write_text(HEADER+text.rstrip()+'\n}\n','utf8',newline='\n');meta(p)
    utils=(code/'client-source/ChatOperUtils.cs').read_text('utf-8-sig')
    text=method(utils,'public static SimpleContentStrategy GetSimpleContentStrategy').replace('IServiceProvider serviceProvider','IChatContentServices services')
    text=re.sub(r'serviceProvider.CreateInstance<(SimpleContentStrategy\w+)>\(Array.Empty<object>\(\)\)',r'Create<\1>(services)',text)
    text=re.sub(r'GLoggerErrorInterpolatedStringHandler message =.*?Log.Error\(ref message,[^\n]*;', 'UnityEngine.Debug.LogError("GetSimpleContentStrategy no support type:"+msg.ContentType);',text,flags=re.S)
    p=DEST/'ChatSimpleContentFactory.cs';p.write_text(HEADER+'using System;\npublic static class ChatSimpleContentFactory\n{\nstatic T Create<T>(IChatContentServices services) where T:SimpleContentStrategy,new(){var result=new T();result.Configure(services);return result;}\n'+text+'\n}\n}\n','utf8',newline='\n');meta(p)
    regexes='\n'.join(re.search(r'public static readonly Regex '+name+r' = [^\n]+',utils)[0] for name in ('EmojiRegex','HyperLinkRegex','MentionRegex','RichTextSymbolRegex'))
    full=method(utils,'public static string TranslateInputStr(string input, Dictionary<int, ChatHyperLinkData>')
    full=full.replace('GlobalColors globalColors, ChatSettings chatSettings, IServiceProvider serviceProvider','IChatContentServices services').replace('TranslateInputStr(input)','TranslateInputStr(input, services)')
    full=full.replace('ChatHyperLinkDisplayDataBase hyperLinkDisplayData = ChatHyperLinkDisplayHelper.GetHyperLinkDisplayData(value.Type, serviceProvider);','').replace('value.GetHyperLinkStr(result, detail: true, hyperLinkDisplayData, globalColors)','services.HyperLinkText(value, result, true)').replace('chatSettings.ChatMentionColor','services.ChatMentionColor')
    plain=method(utils,'public static string TranslateInputStr(string input)')
    plain=plain.replace('TranslateInputStr(string input)','TranslateInputStr(string input, IChatContentServices services)').replace('Parsers.Instance.ChatEmojiInfoParser.Get','services.Emoji.Emoji').replace('Parsers.Instance.ChatEmojiPackageInfoParser.Get','services.Emoji.Package').replace('!chatEmojiPackageInfo.IsSmallEmoji','string.IsNullOrEmpty(chatEmojiPackageInfo.AssetName)').replace('GetEmojiStr(chatEmojiInfo)','ChatEmojiText.GetEmojiStr(services.Emoji, chatEmojiInfo)')
    names=method((code/'common-source/Common/LanguageUtils.cs').read_text('utf-8-sig'),'public static string GetEmojiNameKey')
    text='\n'.join(line.rstrip() for line in clean(regexes+'\n'+full+'\n'+plain+'\n'+names).splitlines())
    p=DEST/'ChatTextFormatting.cs';p.write_text(HEADER+'using System;\nusing System.Collections.Generic;\nusing System.Text.RegularExpressions;\nusing UnityEngine;\nusing ChatEmojiInfo=Zjcs.Official.ChatEmoji.IChatEmojiInfo;\nusing ChatEmojiPackageInfo=Zjcs.Official.ChatEmoji.IChatEmojiPackageInfo;\npublic static class ChatTextFormatting\n{\n'+text+'\n}\n}\n','utf8',newline='\n');meta(p)
    meta(DEST/'ChatTipServices.cs')
    for p in [Path(str(DEST)+'.meta'),*sorted(DEST.iterdir())]:
        if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    target=ROOT/'unity/Assets/Game/Runtime/Official/PlayerBubbles/PlayerBubbleChat.cs';text=clean((code/'client-source/PlayerBubbleChat.cs').read_text('utf-8-sig'))
    text=text.replace('\tpublic override void Play()','''    private IChatTipInstantiation Instantiation { get; set; }
    public void Configure(IChatTipInstantiation instantiation){Instantiation=instantiation??throw new ArgumentNullException(nameof(instantiation));}

\tpublic override void Play()''').replace('UIUtils.Instantiate<ChatMsgTip>(ChatTips, ((Component)this).transform, EUIInstantiateFlag.AutoActive)','Instantiation.Instantiate(ChatTips, ((Component)this).transform)')
    target.write_text('// Complete current original bubble; see current-chat-tips receipt.\nnamespace Zjcs.Official.PlayerBubbles\n{\nusing Object=UnityEngine.Object;\nusing ChatInfo=Zjcs.Official.ChatTips.IChatInfo;\nusing Zjcs.Official.ChatTips;\n'+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    asm=target.parent/'Zjcs.Official.PlayerBubbles.asmdef';data=json.loads(asm.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.ChatTips','Zjcs.Official.UiTips'});asm.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n');outputs[asm.relative_to(ROOT).as_posix()]=sha(asm.read_bytes())
    tables=source.prepared_path/'all-tables-source-manifest.json';proof=json.loads(tables.read_bytes());current=json.loads((source.prepared_path/'code-manifest.json').read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or not proof['completed'] or current['metadata_sha256']!=proof['metadata_sha256'] or sha((code/'global-metadata.dat').read_bytes())!=proof['metadata_sha256']:raise ValueError('Current original chat table schema differs')
    inputs[tables.relative_to(ROOT).as_posix()]=sha(tables.read_bytes());folder=ROOT/'unity/Assets/Official/World/Shared/ChatTipsConfigCurrent/Resources/ChatTips/Config';folder.mkdir(parents=True,exist_ok=True)
    path=source.prepared_path/'official-data/chat_systemmsg_rule.g.bytes';row,=[r for r in proof['inputs'] if ROOT/r['path']==path]
    if sha(path.read_bytes())!=row['sha256']:raise ValueError('Changed original system-message rule table')
    inputs[path.relative_to(ROOT).as_posix()]=row['sha256'];target=folder/'chat_system_msg_rule.bytes';target.write_bytes(path.read_bytes());meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    target=folder/'catalog.json';target.write_text(json.dumps(dict(Manifest=source.version,Entries=[dict(Config='ChatSystemMsgRuleInfo',Resource='ChatTips/Config/chat_system_msg_rule',Sha256=row['sha256'])]),indent=2)+'\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    parent=folder
    while parent!=ROOT/'unity/Assets/Official/World/Shared':
        meta(parent);p=Path(str(parent)+'.meta');outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes());parent=parent.parent
    platform=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeChatTips';meta(platform)
    for p in sorted(platform.iterdir()):
        if p.is_file() and not p.name.endswith('.meta'):meta(p)
    for p in [Path(str(platform)+'.meta'),*sorted(platform.iterdir())]:
        if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/chat_tip_checks.cs',ROOT/'scripts/fixtures/chat_tip_player_runner.cs',ROOT/'scripts/fixtures/chat_tip_player_build.cs',ROOT/'scripts/prepare_current_chat_tips_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original chat tip, player chat bubble, hyperlink listener/base, four simple content strategies, factory, consumed dialog formatting methods and message enums with explicit shared-data, resource, following, content and interaction ports. Real-player chat is excluded by the single-player policy; scene ownership, native bindings and original full player integration remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Restored complete current chat tip classes',len(outputs))

if __name__=='__main__':prepare()
