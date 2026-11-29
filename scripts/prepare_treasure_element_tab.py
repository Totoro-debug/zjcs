"""Migrate the complete original element-tab lifecycle and shared rectangle intersection utility."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT,OfficialSource
from prepare_pet_score_chest_preview import original_method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/TreasurePanelUI'
RECEIPT=ROOT/'assets/reference/treasure-element-tab-source-manifest.json'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def prepare(check=False):
    source=OfficialSource();code=source.prepared_path/'official-code'
    paths={name:code/relative for name,relative in dict(loader='framework-firstpass-source/ResourceLoaderExtensions.cs',tab='client-source/TreasureElementTab.cs',
        rect='client-source/RectTransformUtils.cs',scroll='client-source/LoopScrollRectUtil.cs',dot='client-source/TreasureElementRedDotItem.cs',toggle='client-source/TreasureCatalogToggle.cs',transition='client-source/UnityEngine.UI.Ext/TabAnimationTransition.cs',catalog='common-source/Common/TreasureUtils.cs',
        enum='common-source/Common/EnumExt.cs',function='common-source/Common/FunctionType.cs').items()}
    inputs=source.verify_code_files(list(paths.values()))
    text=paths['tab'].read_text('utf-8-sig');original=text
    start=text.index('\n\t[StructLayout(');end=text.index('\n\tpublic MultiLayerItemPanel',start)
    machine=text[start:end]
    delay='UniTask.Delay((int)(treasureElementTab.mJumpToTipTime * 1000f), false, (PlayerLoopTiming)8, token, false)'
    if delay not in machine:raise ValueError('Review changed original jump delay state machine')
    text=text[:start]+text[end:]
    async_method=original_method(text,'private UniTaskVoid OnJumpToTargetEnd(')
    text=text.replace('[AsyncStateMachine(typeof(_003COnJumpToTargetEnd_003Ed__43))]\n\t','')
    text=text.replace(async_method,'''private async UniTaskVoid OnJumpToTargetEnd(CancellationToken token)
    {
        await UniTask.Delay((int)(mJumpToTipTime * 1000f), false, (PlayerLoopTiming)8, token, false);
        CheckShowJumpToTip();
    }''')
    text=re.sub(r'^using (?:Common|Framework(?:\.[\w.]+)?|R3|Cysharp.Threading.Tasks.CompilerServices|System.Diagnostics|System.Runtime.CompilerServices|System.Runtime.InteropServices);\s*$', '',text,flags=re.M)
    text=re.sub(r'^\s*//IL_.*$', '',text,flags=re.M)
    text=re.sub(r'\n\t\[Inject\]\n\tprivate [^\n]+ \{ get; set; \}\n','\n',text)
    text=text.replace(': ITreasureTab, IShowMultiLayerSourceOperation',': ITreasureTab, IShowMultiLayerSourceOperation, ITreasureElementTabActor')
    insert=text.index('\n{',text.index('public class'))+2
    text=text[:insert]+'''
    private ITreasureElementTabServices elementServices;
    private TreasureElementList elementList;
    private ITreasureElementTabServices ElementServices=>elementServices??throw new InvalidOperationException("Bind the original element page before activation.");
    public void ConfigureElement(ITreasureElementTabServices value)
    {elementServices=value??throw new ArgumentNullException(nameof(value));elementList=new TreasureElementList(value.List);}
'''+text[insert:]
    text=text.replace('\n\tprivate TreasureComparer mTreasureComparer;','')
    text=text.replace(original_method(text,'private TreasureComparer GetTreasureComparer()'),'')
    for signature in ('private LanguageUtils.TextKeyArgWrap PropKeySelector(', 'private void SetupDataSources('):
        text=text.replace(original_method(text,signature),'')
    delegates={
        'public List<ShowMultiLayerItemInfo> GetSources()':'''public List<ShowMultiLayerItemInfo> GetSources()
        {elementList.CurrentElement=(int)mCurrentElementType;return elementList.GetSources();}''',
        'public List<ShowMultiLayerItemInfo> SortResult(':'''public List<ShowMultiLayerItemInfo> SortResult(List<ShowMultiLayerItemInfo> sources)
        {elementList.SortType=mSortType;elementList.IsReverse=mIsReverse;return elementList.SortResult(sources);}''',
        'public List<ShowMultiLayerItemInfo> SelectResult(':'''public List<ShowMultiLayerItemInfo> SelectResult(List<ShowMultiLayerItemInfo> sources,Dictionary<CommonFilterType,HashSet<object>> filterInfos)
        =>elementList.SelectResult(sources,filterInfos);''',
        'public ShowMultiLayerItemInfoResultInfo OnRefreshContent(':'''public ShowMultiLayerItemInfoResultInfo OnRefreshContent(List<ShowMultiLayerItemInfo> sources)
        {elementList.SortType=mSortType;return elementList.OnRefreshContent(sources);}''',
        'public void OnResetFilterSort()':'''public void OnResetFilterSort()
        {elementList.DefaultSortType=mDefaultSortType;elementList.OnResetFilterSort();mSortType=elementList.SortType;}'''}
    for signature,body in delegates.items():text=text.replace(original_method(text,signature),body)
    text=text.replace('private DisposableBag mDisposable;', 'private ProfessionResourceOperationBag mDisposable;')
    text=text.replace('mDisposable = default;', 'mDisposable = new ProfessionResourceOperationBag();')
    text=text.replace('MultiLanguageText','WorldMultiLanguageText').replace('StateSwitcher<','WorldStateSwitcher<')
    text=text.replace('PlayerItemDataWrap','IProfessionItemData')
    for name in ('OnTreasureRefresh',):text=text.replace('MeManager.MainPlayer.'+name,'ElementServices.Icons.'+name)
    for name in ('OnTreasureActive','OnTreasurePiecesRefresh','OnSetupTreasureSlot'):
        text=text.replace('MeManager.MainPlayer.'+name,'ElementServices.'+name)
    text=text.replace('MeManager.MainPlayer != null','ElementServices.Icons.PlayerAvailable')
    text=text.replace('MeManager.MainPlayer.GetItemById(', 'ElementServices.Icons.GetItemById(')
    text=text.replace('itemById.Info.ItemType == ItemType.TreasurePiece','ElementServices.List.GetItemType(itemById.Info.ClassId) == 306')
    text=text.replace('itemById.Info.ItemType == ItemType.Treasure','ElementServices.List.GetItemType(itemById.Info.ClassId) == 305')
    text=text.replace('Formula.GetTreasureIdByPieceId(', 'ElementServices.List.GetTreasureIdByPieceId(')
    text=text.replace('Formula.GetPieceIdByTreasureId(', 'ElementServices.GetPieceIdByTreasureId(')
    text=re.sub(r'TreasureHelper.CanMergeTreasure\((ElementServices.List.GetTreasureIdByPieceId\(itemId\)), MeManager.MainPlayer\)', r'ElementServices.CanMergeTreasure(\1)',text)
    text=text.replace('PersistentState.State.AutoMergeWhenLevelUp','ElementServices.AutoMergeWhenLevelUp')
    text=text.replace('MeManager.MainPlayer.TreasureSlotData.AwakeAutoMergeEnable','ElementServices.AwakeAutoMergeEnable')
    text=text.replace('MeManager.MainPlayer.TreasureRedDot(', 'ElementServices.TreasureRedDot(')
    text=text.replace('MeManager.MainPlayer.TreasurePieceRedDot(', 'ElementServices.TreasurePieceRedDot(')
    text=text.replace('mCurrentElementType, mActiveTypeList','(int)mCurrentElementType, mActiveTypeList').replace('mCurrentElementType, mUpgradeTypeList','(int)mCurrentElementType, mUpgradeTypeList')
    text=text.replace('TreasurePieceRedDot(mCurrentElementType)', 'TreasurePieceRedDot((int)mCurrentElementType)')
    text=text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.', 'ElementServices.IsFunctionLimit(TreasureElementFunction.')
    for signature,operation in (('private void OnFastActive()', 'FastActivate'),('private void OnFastPromotion()', 'FastPromotion')):
        text=text.replace(original_method(text,signature),signature+' { ElementServices.'+operation+'((int)mCurrentElementType); }')
    text=text.replace(original_method(text,'private void OnGotoBtnClick()'),'''private void OnGotoBtnClick()
    {
        if(ElementServices.IsFunctionLimit(TreasureElementFunction.ChestGacha)){ElementServices.ShowError(1145);return;}
        if(ElementServices.SkillGachaDisabled){ElementServices.ShowError(53816);return;}
        ElementServices.OpenGacha();
    }''')
    text=text.replace('catalog.ToElementType()', 'TreasureElementTabRules.ToElementType(catalog)')
    text=text.replace('LanguageUtils.GetEnumName(mCurrentElementType)', 'ElementServices.GetElementName((int)mCurrentElementType)')
    text=text.replace('LanguageUtils.GetEnumKey(mSortType)', '"TreasureSortType."+mSortType')
    text=text.replace('RectTransformUtils.IntersectsAABB(', 'WorldRectTransformUtils.IntersectsAABB(')
    text=text.replace('Parsers.Instance.TreasureInfoParser.GetTreasureCount(mCurrentElementType)', 'ElementServices.GetTreasureCount((int)mCurrentElementType)')
    text=text.replace('MeManager.MainPlayer.TreasureElementCount.TryGetValue(mCurrentElementType, out var value);', 'int value=ElementServices.GetOwnedTreasureCount((int)mCurrentElementType);')
    text=text.replace('mCurrentElementType.ToElementFriendPropType()', 'TreasureElementTabRules.ToElementFriendPropType(mCurrentElementType)')
    text=text.replace('BattleFormula.Instance.GetRawProp(MeManager.MainPlayer.BattlePropsOutFight, item)', 'ElementServices.GetRawProp((int)item)')
    text=text.replace('BattleFormula.Instance.GetRawProp(MeManager.MainPlayer.BattlePropsOutFight, item2)', 'ElementServices.GetRawProp((int)item2)')
    text=text.replace('new LanguageUtils.PropValue(', 'new TreasureViewLanguage.PropValue(')
    text=text.replace('TreasureViewLanguage.PropValue(item,','TreasureViewLanguage.PropValue((int)item,').replace('TreasureViewLanguage.PropValue(item2,','TreasureViewLanguage.PropValue((int)item2,')
    text=text.replace('PropCfgInfo propCfgInfo = Parsers.Instance.PropCfgInfoParser.Get(item);', '')
    text=text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(propCfgInfo.SmallIcon), ref mDisposable).Result',
        'mDisposable.Add(ElementServices.Images.LoadAsset<Sprite>("Assets/Image/"+ElementServices.GetSmallIcon((int)item))).Result')
    text=text.replace('PlayerTreasureElementSlotsDataWrap treasureElementSlotData = MeManager.MainPlayer.GetTreasureElementSlotData(mCurrentElementType);', '')
    text=text.replace('(treasureElementSlotData?.TreasureSlots.Count ?? 0)', 'ElementServices.GetSlotCount((int)mCurrentElementType)')
    unbound=[key for key in ('MeManager.','Parsers.','Formula.','[Inject]','LanguageUtils.','ServiceProxy','WindowManager','ResourceLoader.','GLogger') if key in text]
    if re.search(r'\bDisposable\.',text):unbound.append('Disposable')
    if unbound:raise ValueError('Unbound original element-tab dependencies: '+repr(unbound))
    header='''using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
using PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;
'''
    outputs={DEST/'TreasureElementTab.cs':('// Original element page; recovered original UniTask method and composed original list operations.\n'+header+'namespace Zjcs.Official.TreasurePanelUI\n{\n'+text+'\n}\n').encode()}
    template=ROOT/'scripts/templates/treasure_panel/ITreasureElementTabServices.cs';outputs[DEST/template.name]=template.read_bytes()
    catalog=original_method(paths['catalog'].read_text('utf-8-sig'),'public static ElementType ToElementType(')
    catalog=re.sub(r'\t\t\tGLoggerErrorInterpolatedStringHandler.*?\n\t\t\treturn ElementType.None;',
        '\t\t\tUnityEngine.Debug.LogError("未知的宝具标签类型！TreasureTabCatalog: "+catalog);\n\t\t\treturn ElementType.None;',catalog,flags=re.S)
    props=original_method(paths['enum'].read_text('utf-8-sig'),'public static (PropType addPercentProp, PropType reducePercentProp) ToElementFriendPropType(')
    enum_text=paths['function'].read_text('utf-8-sig');values={name:int(re.search(r'\b'+name+r'\s*=\s*(\d+)',enum_text)[1]) for name in ('ChestGacha','TreasureFastActive','TreasureFastPromotion')}
    outputs[DEST/'TreasureElementTabRules.cs']=('using ElementType=Zjcs.Official.TreasureSlots.ElementType;\nusing PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;\nnamespace Zjcs.Official.TreasurePanelUI\n{\npublic static class TreasureElementTabRules\n{\n'+catalog+'\n'+props+'\n}\npublic enum TreasureElementFunction\n{'+','.join(name+'='+str(value) for name,value in values.items())+'}\n}\n').encode()
    rect=paths['rect'].read_text('utf-8-sig').replace('class RectTransformUtils','class WorldRectTransformUtils')
    rect=re.sub(r'^\s*//IL_.*$','',rect,flags=re.M)
    rect=rect.replace('Object.op_Implicit((Object)(object)a)','(bool)a').replace('Object.op_Implicit((Object)(object)b)','(bool)b')
    outputs[DEST.parent/'WorldUI/WorldRectTransformUtils.cs']=('namespace Zjcs.Official.WorldUI\n{\n'+rect+'\n}\n').encode()
    scroll=original_method(paths['scroll'].read_text('utf-8-sig'),'public static GameObject GetItemByIndex(')
    outputs[DEST.parent/'WorldUI/WorldLoopScrollRectUtil.cs']=('using UnityEngine;\nusing UnityEngine.UI;\nnamespace Zjcs.Official.WorldUI\n{public static class WorldLoopScrollRectUtil\n{\n'+scroll+'\n}\n}\n').encode()
    transition=paths['transition'].read_text('utf-8-sig').replace('namespace UnityEngine.UI.Ext;', 'using UnityEngine;\nnamespace Zjcs.Official.WorldUI\n{')
    transition=transition.replace('TabAnimationTransition : TabTransition','WorldTabAnimationTransition : WorldTabTransition')
    transition=re.sub(r'^\s*//IL_.*$','',transition,flags=re.M)
    outputs[DEST.parent/'WorldUI/WorldTabAnimationTransition.cs']=(transition+'\n}\n').encode()
    toggle=paths['toggle'].read_text('utf-8-sig').replace('using Common;','').replace('[Rename("分类")]','[UnityEngine.Header("分类")]')
    outputs[DEST/'TreasureCatalogToggle.cs']=('namespace Zjcs.Official.TreasurePanelUI\n{\n'+toggle+'\n}\n').encode()
    dot=paths['dot'].read_text('utf-8-sig')
    dot=re.sub(r'^using (?:Common|Framework\.[\w.]+|MessagePipe|R3);\s*','',dot,flags=re.M)
    dot=re.sub(r'^\s*//IL_.*$','',dot,flags=re.M)
    dot=re.sub(r'\s*\[Inject\]\s*private [^\n]+\{ get; set; \}', '',dot)
    dot=dot.replace(': RedDotItemBase', ': TreasurePlayerRedDotItemBase, ITreasureElementTabActor')
    at=dot.index('\n{',dot.index('class '))+2
    dot=dot[:at]+'''\n    private ITreasureElementTabServices ElementServices;
    public void ConfigureElement(ITreasureElementTabServices services)=>ElementServices=services??throw new ArgumentNullException(nameof(services));
'''+dot[at:]
    dot=dot.replace('DisposableBag mDisposableBag','ProfessionResourceOperationBag mDisposableBag').replace('mDisposableBag = default','mDisposableBag = new ProfessionResourceOperationBag()')
    dot=dot.replace('MeManager.MainPlayer.OnTreasureRefresh','ElementServices.Icons.OnTreasureRefresh').replace('MeManager.MainPlayer.OnItemCountUpdate','ElementServices.Icons.OnItemCountUpdate')
    dot=dot.replace('MeManager.MainPlayer != null','ElementServices.Icons.PlayerAvailable')
    dot=re.sub(r'Disposable.AddTo<IDisposable>\(SubscriberExtensions.Subscribe<TreasureClientSetting>.*?ref mDisposableBag\);',
        'mDisposableBag.Add(ElementServices.Icons.SubscribeSettings(OnSettingUpdate));',dot)
    dot=dot.replace('MeManager.MainPlayer.TreasureRedDot(mElementType, mRedDots, PersistentState.State.AutoMergeWhenLevelUp, MeManager.MainPlayer.TreasureSlotData.AwakeAutoMergeEnable)',
        'ElementServices.ShowElementTip((int)mElementType,mRedDots,ElementServices.AutoMergeWhenLevelUp,ElementServices.AwakeAutoMergeEnable)')
    dot=dot.replace('PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData','IProfessionItemData itemData, long preCount, object sourceData').replace('PlayerItemDataWrap itemData, bool isNew','IProfessionItemData itemData, bool isNew')
    dot=dot.replace('TreasureHelper.IsItemEffectTreasurePromote(itemData)','ElementServices.Icons.IsPromotionItem(itemData)').replace('OnSettingUpdate(TreasureClientSetting settings)','OnSettingUpdate()')
    if any(token in dot for token in ('MeManager','Subscriber','TreasureClientSetting','PersistentState')):raise ValueError('Unbound original element red-dot service')
    outputs[DEST/'TreasureElementRedDotItem.cs']=('using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.TreasureCultivation;\nusing Zjcs.Official.TreasureUI;\nusing ElementType=Zjcs.Official.TreasureSlots.ElementType;\nnamespace Zjcs.Official.TreasurePanelUI\n{\n'+dot+'\n}\n').encode()
    for path in list(outputs):outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(('zjcs:treasure-element-tab:'+path.name).encode()).hexdigest()+'\nMonoImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__),template,ROOT/'unity/Packages/com.cysharp.unitask/Runtime/UniTask.Delay.cs',ROOT/'unity/Packages/com.cysharp.unitask/Runtime/PlayerLoopHelper.cs'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    record=dict(manifest=source.version,inputs=inputs,outputs={path.relative_to(ROOT).as_posix():sha(raw) for path,raw in outputs.items()},
        recovered_async_state_machine_sha256=sha(machine.encode()),functions=values,
        adaptations=['Preserve all page fields, lifecycle, player refresh ordering, empty state, original jump search and tip priorities.',
            'Recover the source async body from its state machine and retain exact UniTask delay arguments/cancellation.',
            'Compose the already migrated original list operations; route requests, raw properties and resources to their existing local owners.',
            'Share the complete original AABB/SAT rectangle utility and existing resource-disposal bag.'])
    prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {};outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    for path,raw in outputs.items():
        if path.is_file() and path.read_bytes()==raw:continue
        if check:raise ValueError('Original element page differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):raise ValueError('Preserve another element-page edit: '+str(path))
    if not check:
        work=ROOT/'output/validation'/('treasure-element-tab-write-'+uuid.uuid4().hex);work.mkdir(parents=True)
        (work/'.zjcs-validation.json').write_text(json.dumps(dict(format=1,repository=str(ROOT))),'utf8')
        for path,raw in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified complete original element page, recovered async method and shared rectangle utility',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');prepare(parser.parse_args().check)
