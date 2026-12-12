"""Port the current direction display, target identity and native tracking UI."""
from official_source import current_version
import json
import re
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_current_map_tracking_providers import NAMES as PROVIDERS, adapt as adapt_provider

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapTracking'
NS = 'Zjcs.Official.MapTracking'
BASE = ('DirectionGuiderItemType', 'DirectionGuiderItemPriority', 'DirectionGuiderDataType',
    'IDirectionGuiderWayProvider', 'IDirectionGuiderItemProvider', 'IDirectionGuiderTargetKeyProvider',
    'IDirectionGuiderViewportSource', 'IDirectionGuiderDisplayManager', 'DirectionGuiderTargetKey',
    'DirectionGuiderDisplayConfig', 'ADirectionGuiderItemUIBase', 'DirectionGuiderDisplayManager',
    'PlayerDirectionGuiderItemUI')
DATA = ('MapEntityGuiderType', 'MapEntityGuiderData', 'MapEntityGuiderItemData',
    'MapEntityGuiderMonsterData', 'MapEntityGuiderTaskMonsterData', 'MapBasePosListGuiderData',
    'MapFixedPosListGuiderData', 'MapPosListGuiderData', 'IDirectionGuiderData', 'IDirectionGuiderDataManager')
VIEWS = ('MapEntityGuider', 'AMapPosListDirectionGuiderItem', 'MapPosListDirectionGuiderItemUI',
    'MapRegionEntityDirectionGuiderItemUI', 'MapMonsterDirectionGuiderItemUI',
    'MapItemDirectionGuiderItemUI', 'EntityInteractionDirectionGuiderItemUI', 'GoddessDialogIcon')
PANELS = ('ShowMapRequireItemCount', 'ShowMapRequireTaskProcess', 'IShowMapRequire', 'ShowMapRequire', 'DirectionGuiderWorldWayProvider', 'DirectionGuiderDataHandler', 'IDirectionGuiderDataHandler')


def convert(name, raw):
    raw = raw.replace('GLoggerDebugInterpolatedStringHandler', 'GLoggerWarnInterpolatedStringHandler').replace('Log.Debug(', 'Log.Warn(')
    text, _ = logging_adapter(raw)
    text = re.sub(r'(?m)^using (?:Common|Framework[^;]*|GameFramework|MessagePipe|R3);\n', '', text)
    text = text.replace('using Spine;\n', '')
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    while 'Vector2.op_Implicit(' in text:
        start = text.index('Vector2.op_Implicit('); opening = start + len('Vector2.op_Implicit'); end = opening + 1; depth = 1
        while depth:
            depth += (text[end] == '(') - (text[end] == ')'); end += 1
        text = text[:start] + '(Vector2)(' + text[opening + 1:end - 1] + ')' + text[end:]
    text = re.sub(r'(?m)^\s*\[(?:Inject|ScriptableObjectConfig|Rename\([^\n]*)\]\n', '', text)
    text = re.sub(r'\bSceneScopeBackgroundServiceBase\b', 'MapTrackingService', text)
    text = text.replace(', IMapScopeBackgroundService', '').replace(', ILateUpdatable', '')
    text = text.replace('void ILateUpdatable.LateUpdate()', 'public void LateUpdate()')
    text = text.replace('private ICameraControlManager CameraControlManager', 'public ITrackingCamera CameraControlManager')
    text = text.replace('private ICameraControlManager mCameraControlManager', 'public ITrackingCamera mCameraControlManager')
    text = text.replace('private IResourceLoader ResourceLoader', 'public ITrackingResources ResourceLoader')
    text = text.replace('protected IResourceLoader ResourceLoader', 'public ITrackingResources ResourceLoader')
    if name == 'DirectionGuiderDisplayManager':
        text = text.replace('private Transform mItemUiPoolRoot;', 'private Transform mItemUiPoolRoot;\n\tpublic System.Action<ADirectionGuiderItemUIBase> BindItem { get; set; }\n\tpublic System.Action<GameObject> PoolRootCreated { get; set; }')
        text = text.replace('mItemUiPoolRoot = val.transform;', 'mItemUiPoolRoot = val.transform;\n\t\tPoolRootCreated?.Invoke(val);')
        text = text.replace('aDirectionGuiderItemUIBase.Init(provider);', 'BindItem?.Invoke(aDirectionGuiderItemUIBase);\n\t\taDirectionGuiderItemUIBase.Init(provider);')
        text = text.replace('private IMapRootManagerProxy mMapRootManagerProxy { get; set; }', 'public GameObject MapRoot { get; set; }')
        text = text.replace('private IScriptableObjectConfig<DirectionGuiderDisplayConfig> mConfig { get; set; }', 'public DirectionGuiderDisplayConfig Config { get; set; }')
        text = text.replace('mConfig.Value', 'Config').replace('mConfig == null || ', '')
        text = re.sub(r'private IPublisher<ActiveDirectionGuiderDisplayManagerInfo> mActiveDirectionGuiderDisplayManagerPublisher \{ get; set; \}', 'public System.Action<DirectionGuiderDisplayManager> Activated { get; set; }', text)
        text = re.sub(r'private IPublisher<InactiveDirectionGuiderDisplayManagerInfo> mInactiveDirectionGuiderDisplayManagerPublisher \{ get; set; \}', 'public System.Action<DirectionGuiderDisplayManager> Deactivated { get; set; }', text)
        text = re.sub(r'mActiveDirectionGuiderDisplayManagerPublisher.Publish\(new ActiveDirectionGuiderDisplayManagerInfo\s*\{\s*DirectionGuiderDisplayManager = this\s*\}\);', 'Activated?.Invoke(this);', text)
        text = re.sub(r'mInactiveDirectionGuiderDisplayManagerPublisher.Publish\(new InactiveDirectionGuiderDisplayManagerInfo\s*\{\s*DirectionGuiderDisplayManager = this\s*\}\);', 'Deactivated?.Invoke(this);', text)
        text = text.replace('((Component)mMapRootManagerProxy.MapRoot).transform', 'MapRoot.transform')
        text = text.replace('UIUtils.WorldToUIPos(', 'TrackingCanvas.WorldToUIPos(')
    if name == 'ADirectionGuiderItemUIBase':
        text = text.replace('CameraControlManager.ControlBrain.SetViewPos(', 'CameraControlManager.SetViewPos(')
    text = text.replace('mCameraControlManager.ControlBrain.GetViewPos()', 'mCameraControlManager.GetViewPos()')
    if name in VIEWS:
        text = text.replace('MapDialogIconPreviewSlot', 'TrackingHeadSlot')
        text = re.sub(r'\bDisposableBag\b', 'TrackingDisposableBag', text)
        text = re.sub(r'\[MapDialogIconsPath\([^\n]*\)\]\n', '', text)
        text = text.replace('IResourceLoader', 'ITrackingResources')
        text = text.replace('private IItemIconManager ItemIconManager', 'public ITrackingItemIcons ItemIconManager')
        text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(', 'TrackingResources.AddSprite(ResourceLoader, ')
        text = text.replace('), ref mDisposableBag)', ', ref mDisposableBag)')
        text = text.replace('Disposable.AddTo<AssetOperationHandle<GameObject>>(ResourceLoader.LoadPrefab(', 'TrackingResources.AddPrefab(ResourceLoader, ')
        text = text.replace('LanguageUtils.GetMonsterIcon(monsterId)', 'Facts.MonsterIcon(monsterId)')
        text = text.replace('public class MapMonsterDirectionGuiderItemUI : ADirectionGuiderItemUIBase', 'public class MapMonsterDirectionGuiderItemUI : ADirectionGuiderItemUIBase\n')
        text = text.replace('mSpineSlot.PreviewSlot.DestroyActivedChildren();', 'TrackingHead.DestroyActiveChildren(mSpineSlot.PreviewSlot);')
        text = text.replace('mSpineSlot.PreviewSlot.DestroyChildren();', 'TrackingHead.DestroyChildren(mSpineSlot.PreviewSlot);')
        text = text.replace('MapEntityGuideHelper.InstantiateHeadUI(ResourceLoader, mSpineSlot, ref mDisposableBag)', 'TrackingHead.Create(ResourceLoader, Facts.DefaultHeadPath, mSpineSlot, ref mDisposableBag)')
        text = text.replace('MapEntityGuideHelper.InstantiateHeadUI(ResourceLoader, mapClassId, logicEntityId, mSpineSlot, ref mDisposableBag)', 'TrackingHead.Create(ResourceLoader, Facts.EntityHeadPath(mapClassId, logicEntityId), mSpineSlot, ref mDisposableBag)')
    if name in ('MapEntityGuider', 'ADirectionGuiderItemUIBase'):
        text = text.replace('public class MapEntityGuider : MonoBehaviour', 'public class MapEntityGuider : MonoBehaviour')
        marker = 'public class MapEntityGuider : MonoBehaviour\n{' if name == 'MapEntityGuider' else 'public abstract class ADirectionGuiderItemUIBase : UIBase, IGameObjectPoolItem\n{'
        text = text.replace(marker, marker + '\n\tpublic ITrackingFacts Facts { get; set; }')
    if name == 'MapEntityGuiderData':
        text = text.replace('public int MapClassId;', 'public ITrackingFacts Facts { get; set; }\n\tpublic int MapClassId;')
    if name == 'MapEntityGuiderItemData':
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(ItemId).Icon', 'Facts.Item(ItemId).Icon')
    if name in ('MapEntityGuiderMonsterData', 'MapEntityGuiderTaskMonsterData'):
        text = text.replace('LanguageUtils.GetMonsterIcon(Parsers.Instance.MonsterInfoParser.Get(MonsterId).IconId)', 'Facts.MonsterIcon(MonsterId)')
        text = text.replace('PlayerTask TaskData', 'ITrackingTask TaskData')
    if name in ('MapBasePosListGuiderData', 'MapFixedPosListGuiderData', 'MapPosListGuiderData'):
        text = text.replace('IResourceLoader', 'ITrackingResources').replace('MapDialogIconPreviewSlot', 'TrackingHeadSlot').replace('DisposableBag', 'TrackingDisposableBag').replace('EcEntity ecEntity', 'ITrackingEntity ecEntity')
        text = text.replace('MapEntityGuideHelper.GetWorldEntityDefaultHeadUIPrefabPath()', 'Facts.DefaultHeadPath')
    if name == 'MapPosListGuiderData':
        text = '''public class MapPosListGuiderData : MapBasePosListGuiderData
{
    public int LogicEntityId;
    public override MapEntityGuiderType GuiderType => MapEntityGuiderType.PosList;
    public override System.Collections.Generic.List<Pos2d> PosList => Facts.EntityBody(MapClassId, LogicEntityId);
    public override string Icon => Facts.EntityIcon(MapClassId, LogicEntityId);
    public int GetMapClassId() => MapClassId;
    public override UnityEngine.GameObject GetSpineHead(ITrackingResources resourceLoader, TrackingHeadSlot slot, ref TrackingDisposableBag disposableBag)
        => TrackingHead.Create(resourceLoader, Facts.EntityHeadPath(MapClassId, LogicEntityId), slot, ref disposableBag);
    public override bool IsTargetEntity(ITrackingEntity entity) => LogicEntityId == entity.PlacementId;
}'''
    if name in PANELS:
        text = text.replace('internal interface IShowMapRequire', 'public interface IShowMapRequire')
        text = re.sub(r'\bDisposableBag\b', 'TrackingDisposableBag', text)
        text = text.replace('PlayerItemDataWrap', 'TrackingPlayerItem').replace('AwardSourceData', 'object').replace('PlayerTaskDataWrap', 'ITrackingTask')
        text = text.replace('MeManager.MainPlayer', 'Services.Player')
        text = text.replace('Services.Player.IsFunctionLimit(FunctionType.MapAutoInteraction)', 'Services.Player.AutoInteractionLimited')
        text = text.replace('.GetProgress(Services.Player)', '.GetProgress()')
        text = text.replace('Parsers.GameSettings.PublicMonsterEntities', 'Services.PublicMonsterEntities')
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.Facts.Item(').replace('ItemInfo itemInfo', 'TrackingItemInfo itemInfo')
        text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(', 'TrackingResources.AddSprite(ResourceLoader, ').replace('), ref mDisposableBag)', ', ref mDisposableBag)')
        text = text.replace('ItemIconConfig.Value.GetQualityBgImage(itemInfo.Quality)', 'Services.ItemIconConfig.GetQualityBgImage((Quality)itemInfo.Quality)')
        text = re.sub(r'\s*private IMapRootManagerProxy MapRootManagerProxy \{ get; set; \}', '', text)
        text = re.sub(r'\s*private IScriptableObjectConfig<ItemIconConfig> ItemIconConfig \{ get; set; \}', '', text)
        text = re.sub(r'\s*private ISubscriber<AutoInteractionStatesUpdatedEventData> mAutoInteractionStatesUpdatedSubscriber \{ get; set; \}', '', text)
        text = text.replace('private IMapAutoInteractionHandler MapAutoInteractionHandler { get; set; }', 'private ITrackingAutoInteraction MapAutoInteractionHandler => Services.AutoInteraction;')
        text = text.replace('private IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }', 'public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }')
        text = text.replace('private IResourceLoader ResourceLoader { get; set; }', 'public ITrackingResources ResourceLoader { get; set; }')
        text = re.sub(r'Disposable.AddTo<IDisposable>\(SubscriberExtensions[^\n]+;', 'mDisposableBag.Add(Services.SubscribeAutoState(Instance_OnAutoInteractionStatesUpdated));', text)
        text = text.replace('private ItemEntityLocationInfo mAutoInteractionItemEntityLocationInfo;', 'private TrackingItemLocation mAutoInteractionItemEntityLocationInfo;')
        text = text.replace('Parsers.Instance.ItemEntityLocationInfoParser.Get(mItemId)', 'Services.ItemLocation(mItemId)')
        text = text.replace('HashSetExtensions.AddAll<int>(mAutoInteractionTargetSet, mAutoInteractionItemEntityLocationInfo.EntityIds.ToArray());', 'mAutoInteractionTargetSet.UnionWith(mAutoInteractionItemEntityLocationInfo.EntityIds);')
        text = text.replace('AutoInteractionTouchSupporter', 'TrackingAutoTouchRequest').replace('AutoInteractionKillMonsterSupporter', 'TrackingAutoKillRequest')
        # Preserve the original request construction and popup boundary without
        # introducing server calls into a view. The map owns the actual dialog.
        text = re.sub(r'WindowManager.Instance.Popup\(\(AutoInteractionTouchItemDialog dialog\) =>\s*\{\s*dialog.Init\(mRequireCount\);\s*\}\);', 'Services.AutoInteraction.OpenTouchDialog(null, mRequireCount);', text)
        text = re.sub(r'WindowManager.Instance.Popup\(\(AutoInteractionTouchItemDialog dialog\) =>\s*\{\s*dialog.Init\(mTrackingAutoTouchRequest, mRequireCount\);\s*\}\);', 'Services.AutoInteraction.OpenTouchDialog(mTrackingAutoTouchRequest, mRequireCount);', text)
        text = re.sub(r'WindowManager.Instance.Popup\(\(AutoInteractionKillMonsterDialog dialog\) =>\s*\{\s*dialog.Init\(\);\s*\}\);', 'Services.AutoInteraction.OpenKillDialog(null);', text)
        text = re.sub(r'WindowManager.Instance.Popup\(\(AutoInteractionKillMonsterDialog dialog\) =>\s*\{\s*dialog.Init\(mTrackingAutoKillRequest\);\s*\}\);', 'Services.AutoInteraction.OpenKillDialog(mTrackingAutoKillRequest);', text)
        text = text.replace('new AutoInteractionMonsterDropItemSupporter(MapRootManagerProxy, mAutoInteractionTargetSet, requireCount, mItemId, area)', 'new TrackingAutoTouchRequest(mAutoInteractionTargetSet, requireCount, mItemId, area, true)')
        text = text.replace('new TrackingAutoTouchRequest(MapRootManagerProxy, mAutoInteractionTargetSet, requireCount, mItemId, area)', 'new TrackingAutoTouchRequest(mAutoInteractionTargetSet, requireCount, mItemId, area, false)')
        if name != 'IShowMapRequire':
            marker = 'public class ' + name + (' : MonoBehaviour\n{' if name == 'ShowMapRequire' else ' : UIBase, IShowMapRequire\n{')
            text = text.replace(marker, marker + '\n\tpublic ITrackingPanelServices Services { get; set; }')
    if name == 'DirectionGuiderWorldWayProvider':
        text = text.replace('MapUIBase,', 'UIBase,')
        text = text.replace('private IDirectionGuiderDisplayManager DirectionGuiderDisplayManager', 'public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager')
        text = text.replace('private Camera mCamera;', 'private Camera mCamera;\n\tpublic Camera CameraOverride { get; set; }\n\tpublic RectTransform SafeAreaRect { get; set; }')
        text = text.replace('mCamera = Camera.main;', 'mCamera = CameraOverride != null ? CameraOverride : Camera.main;')
        text = text.replace('mSafeAreaRectTransform = ((Component)((Component)this).GetComponentInParent<SafeArea>()).gameObject.GetComponent<RectTransform>();', 'mSafeAreaRectTransform = SafeAreaRect ?? throw new System.InvalidOperationException("Bind the original canvas safe area before activating tracking.");')
        text = text.replace('private void Awake()', 'public void BindAndInitialize()')
        text = text.replace('public (float width, float height) GetSafeAreaWidthAndHeight()', 'public void Init() => InitWrapper(null);\n\n\tpublic (float width, float height) GetSafeAreaWidthAndHeight()')
    if name == 'ShowMapRequire':
        text = text.replace('private HashSet<MapEntityGuiderType> mShowTypes', '''public void BindPanels(GameObject track, GameObject item, GameObject task)
    {
        TrackGo = track;
        mDict = new MonoDictionary<MapEntityGuiderType, GameObject>();
        mDict.Add(MapEntityGuiderType.Item, item);
        mDict.Add(MapEntityGuiderType.TaskMonster, task);
        mDict.Add(MapEntityGuiderType.PosList, task);
    }
    private HashSet<MapEntityGuiderType> mShowTypes''')
    if name == 'DirectionGuiderDataHandler':
        from prepare_current_map_tracking_providers import replace_method
        text = re.sub(r'\s*private IMapRootManagerProxy MapRootManagerProxy \{ get; set; \}', '', text)
        text = re.sub(r'\s*private ISubscriber<DirectionGuiderDataUpdateInfo> DirectionGuiderDataUpdateSubscriber \{ get; set; \}', '', text)
        text = text.replace('public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }', 'public DirectionGuiderDataManager DirectionGuiderDataManager { get; set; }\n\tpublic int MapClassId { get; set; }')
        text = text.replace('private IServiceProvider ServiceProvider { get; set; }', 'public Func<DirectionGuiderDataType, IDirectionGuiderData> CreateProvider { get; set; }')
        text = text.replace('MapRootManagerProxy.CurrentMapClassId', 'MapClassId')
        text = replace_method(text, 'protected override void Initialize()', 'protected override void Initialize() { DoInit(); }')
        text = replace_method(text, 'protected override void Dispose()', 'protected override void Dispose() { DirectionGuiderDataManager.Updated -= OnDirectionGuiderDataUpdate; HideContent(); }')
        text = replace_method(text, 'private void DoInit()', 'private void DoInit() { DirectionGuiderDataManager.Updated += OnDirectionGuiderDataUpdate; InitDict(); ShowContent(); }')
        text = re.sub(r'(?m)^\s*private TrackingDisposableBag mEventDisposable;\n', '', text)
        text = re.sub(r'ServiceProvider.CreateInstance<\w+>\(Array.Empty<object>\(\)\)', lambda m: 'CreateProvider(DirectionGuiderDataType.' + {'MapItemDirectionGuiderItemProvider':'MapItemGuiderData', 'MapMonsterDirectionGuiderItemProvider':'MapMonsterGuiderData', 'MapPosListDirectionGuiderItemProvider':'MapPosListGuiderData', 'MapEntityInteractionDirectionGuiderItemProvider':'MapEntityInteractionGuiderData', 'MapDemonInvadeDirectionGuiderItemProvider':'MapDemonInvadeGuiderData'}[re.search(r'<(\w+)>',m[0])[1]] + ')', text)
        text = re.sub(r'(?m)^\s*mDict.Add\(DirectionGuiderDataType.MapDemonInvadeGuiderData[^\n]*\n', '', text)
    if name in PROVIDERS:
        text = 'using Zjcs.Official.World.Map13MiniMap;\n' + text
    text = text.replace('StateSwitcher<', 'Zjcs.Official.WorldUI.WorldStateSwitcher<')
    return ('using Object = UnityEngine.Object;\nusing Zjcs.Official.ProfessionUI;\n'
        'using Zjcs.Official.World.NativeLabelUI;\n'
        'using Zjcs.Official.World.NativeLabelUI.Framework;\nusing MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;\n'
        'using Zjcs.Official.World.NativeTerrain.Common;\nusing EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;\n'
        'namespace ' + NS + '\n{\nusing Object = UnityEngine.Object;\n' + text + '\n}\n')


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned source required')
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in BASE + DATA + VIEWS + PANELS + PROVIDERS + ('DirectionGuiderUtils', 'UIUtils', 'MapEntityGuideHelper', 'DirectionGuiderDataManager', 'DirectionGuiderDataUpdateInfo')])
    DEST.mkdir(parents=True, exist_ok=True); meta(DEST)
    for name in BASE + DATA + VIEWS + PANELS + PROVIDERS:
        path = DEST / (name + '.cs')
        path.write_text(adapt_provider(name, convert(name, (code / (name + '.cs')).read_text('utf-8-sig'))), 'utf8', newline='\n'); meta(path)
    raw = (code / 'DirectionGuiderUtils.cs').read_text('utf-8-sig')
    def method(signature):
        start = raw.index(signature); opening = raw.index('{', start); end = opening + 1; depth = 1
        while depth:
            depth += (raw[end] == '{') - (raw[end] == '}'); end += 1
        return re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', raw[start:end])
    path = DEST / 'DirectionGuiderUtils.cs'
    world_center = method('public static Vector3 GetCenterTopPos(this GridGroundComponent')
    world_center = world_center.replace('GetCenterTopPos(this GridGroundComponent gridGround,', 'GetCenterTopWorldPos(System.Func<Pos2d, Vector3> gridToPos,').replace('gridGround.GridToPos(', 'gridToPos(')
    path.write_text('using System.Collections.Generic;\nusing UnityEngine;\nusing Zjcs.Official.World.NativeTerrain.Common;\nnamespace ' + NS + '\n{\npublic static class DirectionGuiderUtils\n{\n' + '\n'.join(method(signature) for signature in (
        'public static Vector2 GetGuiderPosition(', 'public static Pos2d GetCenterPos(List<Pos2d>', 'public static Pos2d GetCenterTopPos(List<Pos2d>')) + '\n' + world_center + '\n}\n}\n', 'utf8'); meta(path)
    path = DEST / (NS + '.asmdef')
    path.write_text(json.dumps(dict(name=NS, references=['Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.StoryPlayables', 'Zjcs.Official.World.NativeTerrain', 'Zjcs.Official.World.NativeLabelUI', 'Zjcs.Official.World.NativeMap13Labels', 'Zjcs.Official.World.Map13MiniMapResourcePoints', 'Zjcs.Official.HomeCountControlsUI', 'Unity.TextMeshPro', 'Unity.ugui']), indent=2) + '\n', 'utf8'); meta(path)
    for name in ('scripts/prepare_current_map_tracking.py', 'scripts/prepare_current_map_tracking_providers.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    for path in DEST.glob('*.cs'): meta(path)
    receipt = dict(manifest=source.version, inputs=inputs,
        outputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in DEST.iterdir() if p.is_file()})
    (ROOT / 'assets/reference/official-map/current-map-tracking-code-source-manifest.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf8')


if __name__ == '__main__': prepare()
