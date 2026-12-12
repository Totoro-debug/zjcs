"""Restore the full current chat emoji item and four original renderers."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/ChatEmoji'
RECEIPT=ROOT/'assets/reference/official-map/current-chat-emoji-source-manifest.json'
NAMES=('ChatEmojiUIBase','ChatEmojiItem','ChatEmojiUIStaticTMP','ChatEmojiUIStaticImg','ChatEmojiUIDynamic','ChatEmojiUIDynamicGif')

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    originals=[code/'client-source'/(name+'.cs') for name in (*NAMES,'ChatOperUtils','UIUtils','CustomScaleByLanguageType')]
    originals.extend(code/'common-source/Common'/(name+'.cs') for name in ('ChatEmojiInfo','ChatEmojiPackageInfo','LanguageUtils','ChatEmojiInfoParser','ChatEmojiPackageInfoParser','TbChatEmojiInfo','TbChatEmojiPackageInfo'))
    originals.append(code/'framework-firstpass-source/ResourceLoaderExtensions.cs')
    originals.append(code/'framework-firstpass-source/Framework/LanguageType.cs')
    originals.append(code/'framework-firstpass-source/FontAssetFontService.cs')
    originals.extend(code/'launch-source'/p for p in ('Launch/TextMeshProResourceLoader.cs','LaunchContainerInstaller.cs'))
    inputs=source.verify_code_files(originals);outputs={}
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    assembly=DEST/'Zjcs.Official.ChatEmoji.asmdef'
    assembly.write_text(json.dumps(dict(name='Zjcs.Official.ChatEmoji',references=['Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.World.NativeLabelUI','spine-unity','Unity.TextMeshPro','Unity.ugui'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    header='''// Complete current original class; see current-chat-emoji receipt.
namespace Zjcs.Official.ChatEmoji
{
using Object=UnityEngine.Object;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using ImageProxy=Zjcs.Official.ProfessionUI.ImageProxy;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureTextArg=Zjcs.Official.World.NativeLabelUI.Framework.CultureTextArg;
using ChatEmojiInfo=Zjcs.Official.ChatEmoji.IChatEmojiInfo;
using ChatEmojiPackageInfo=Zjcs.Official.ChatEmoji.IChatEmojiPackageInfo;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;
using Zjcs.Official.ProfessionUI;
'''
    for name in NAMES:
        text=(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^using (?:Common|R3|Framework[^;]*);\n','',text)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        if name in ('ChatEmojiUIBase','ChatEmojiItem'):
            text=re.sub(r'\t\[Inject\]\n\tprotected [^\n]+ \{ get; set; \}\n','',text)
            anchor='\tpublic void Init('
            at=text.index(anchor)
            port='''    protected IChatEmojiServices Services { get; private set; }
    public void Configure(IChatEmojiServices services)
    {
        if(_Inited)throw new System.InvalidOperationException("Bind original emoji services before initialization.");
        Services=services??throw new System.ArgumentNullException(nameof(services));
    }

'''
            text=text[:at]+port+text[at:]
        text=text.replace('LanguageTypeService.CurrentLanguage','Services.CurrentLanguage').replace('ChatSettings.Value.EmojiMaskColor','Services.EmojiMaskColor')
        text=text.replace('Parsers.Instance.ChatEmojiInfoParser.Get','Services.Emoji')
        text=text.replace('ResourceLoader.LoadPrefab','Services.LoadPrefab').replace('ResourceLoader.LoadAsset','Services.Resources.LoadAsset')
        text=re.sub(r'AssetOperationHandle<([^>]+)>',r'IProfessionAssetOperation<\1>',text)
        text=text.replace('UIUtils.Instantiate<ChatEmojiUIBase>','Services.Instantiate<ChatEmojiUIBase>')
        text=text.replace('ChatOperUtils.GetEmojiStr(mInfo,','ChatEmojiText.GetEmojiStr(Services, mInfo,').replace('ChatOperUtils.GetEmojiStr(mInfo)','ChatEmojiText.GetEmojiStr(Services, mInfo)')
        text=text.replace('LanguageUtils.GetEmojiTxtKey','ChatEmojiText.GetEmojiTxtKey')
        if any(token in text for token in ('[Inject]','Parsers.Instance','ResourceLoader.','ChatSettings.Value','UIUtils.','LanguageUtils.','ChatOperUtils.')):raise ValueError('Unbound emoji service '+name)
        target=DEST/(name+'.cs');target.write_text(header+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
    emoji=method((code/'client-source/ChatOperUtils.cs').read_text('utf-8-sig'),'public static string GetEmojiStr(ChatEmojiInfo info, Color? color = null)')
    emoji=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',emoji).replace('GetEmojiStr(ChatEmojiInfo info','GetEmojiStr(IChatEmojiServices services, ChatEmojiInfo info').replace('Parsers.Instance.ChatEmojiPackageInfoParser.Get','services.Package')
    key=method((code/'common-source/Common/LanguageUtils.cs').read_text('utf-8-sig'),'public static string GetEmojiTxtKey')
    target=DEST/'ChatEmojiText.cs';target.write_text(header+'using UnityEngine;\npublic static class ChatEmojiText\n{\n'+emoji+'\n'+key+'\n}\n}\n','utf8',newline='\n');meta(target)
    meta(DEST/'ChatEmojiServices.cs')
    for p in [Path(str(DEST)+'.meta'),*sorted(DEST.iterdir())]:
        if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    text=(code/'client-source/CustomScaleByLanguageType.cs').read_text('utf-8-sig')
    text=re.sub(r'(?m)^using Framework[^;]*;\n','',text);text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('\t[Inject]\n\tprotected ILanguageTypeService LanguageTypeService { get; set; }','''    protected ILanguageTypeService LanguageTypeService { get; set; }
    public void Configure(ILanguageTypeService language)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind original layout language before Awake.");
        LanguageTypeService=language??throw new System.ArgumentNullException(nameof(language));
    }''').replace('Vector2.op_Implicit(value)','(Vector3)value')
    target=ROOT/'unity/Assets/Game/Runtime/Official/LanguageGraphics/CustomScaleByLanguageType.cs'
    target.write_text('// Complete current original layout class; see current-chat-emoji receipt.\nnamespace Zjcs.Official.LanguageGraphics\n{\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.World.NativeLabelUI.Framework;\nusing Zjcs.Official.World.NativeMap13Labels;\n'+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    tables=source.prepared_path/'all-tables-source-manifest.json';proof=json.loads(tables.read_bytes());current=json.loads((source.prepared_path/'code-manifest.json').read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or not proof['completed'] or current['metadata_sha256']!=proof['metadata_sha256'] or sha((code/'global-metadata.dat').read_bytes())!=proof['metadata_sha256']:raise ValueError('Original current emoji table schema differs')
    inputs[tables.relative_to(ROOT).as_posix()]=sha(tables.read_bytes())
    folder=ROOT/'unity/Assets/Official/World/Shared/ChatEmojiConfigCurrent/Resources/ChatEmoji/Config';folder.mkdir(parents=True,exist_ok=True);entries=[]
    for config,name in (('ChatEmojiInfo','chat_emoji'),('ChatEmojiPackageInfo','chat_emoji_package')):
        path=source.prepared_path/'official-data'/(name+'.g.bytes');row,=[r for r in proof['inputs'] if ROOT/r['path']==path]
        if sha(path.read_bytes())!=row['sha256']:raise ValueError('Changed original emoji table '+name)
        inputs[path.relative_to(ROOT).as_posix()]=row['sha256'];target=folder/(name+'.bytes');target.write_bytes(path.read_bytes());meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        entries.append(dict(Config=config,Resource='ChatEmoji/Config/'+name,Sha256=row['sha256']))
    target=folder/'catalog.json';target.write_text(json.dumps(dict(Manifest=source.version,Entries=entries),indent=2)+'\n','utf8',newline='\n');meta(target)
    for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    parent=folder
    while parent!=ROOT/'unity/Assets/Official/World/Shared':
        meta(parent);p=Path(str(parent)+'.meta');outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes());parent=parent.parent
    platform=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeChatEmoji';meta(platform)
    for p in [Path(str(platform)+'.meta'),*sorted(platform.iterdir())]:
        if p.is_file() and not p.name.endswith('.meta'):meta(p)
    for p in [Path(str(platform)+'.meta'),*sorted(platform.iterdir())]:
        if p.is_file():outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/chat_emoji_checks.cs',ROOT/'scripts/fixtures/chat_emoji_native_checks.cs',ROOT/'scripts/prepare_current_chat_emoji_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original emoji item, initialization lifecycle, TMP/image/Spine/GIF renderers, emoji sprite tag and language-key methods. Shared parsers read both original tables; native projections invoke original language selection. Native prefab, subresource, localization, mask configuration and scene injection closure is tracked separately.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Restored complete current emoji renderer source',len(outputs))

if __name__=='__main__':prepare()
