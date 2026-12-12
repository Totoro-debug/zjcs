"""Port current official hosting selection, timing and confirmation controls."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_current_map_tracking_providers import replace_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapTracking'
NAMES = ('MapAutoInteractionHandler', 'MapAutoInteractionHandlerConfig', 'AutoInteractionDialog',
    'AutoInteractionTouchItemDialog', 'AutoInteractionKillMonsterDialog', 'CountRedDotBase', 'CountRedDotImage',
    'MapPlayerInteractionTracker', 'MapPlayerInteractionTrackerConfig')


def base(text):
    text, _ = logging_adapter(text)
    text = re.sub(r'(?m)^using (?:AStar|Common|Framework[^;]*|GameFramework|MessagePipe|R3);\n', '', text)
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    text = re.sub(r'(?m)^\s*\[(?:Inject|ScriptableObjectConfig|UIWindow\([^\n]*)\]\n', '', text)
    for source, target in {'AutoInteractionBaseSupporter':'IAutoInteractionSupporter',
        'AutoInteractionTouchSupporter':'IAutoTouchSupporter', 'AutoInteractionKillMonsterSupporter':'IAutoKillSupporter',
        'EcEntity':'TrackingWorldEntity', 'DisposableBag':'TrackingDisposableBag',
        'ItemProgress':'WorldItemProgress', 'MultiLanguageText':'WorldMultiLanguageText'}.items():
        text = re.sub(r'\b' + source + r'\b', target, text)
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    return text


def handler(raw):
    text = base(raw)
    text = re.sub(r'public class MapAutoInteractionHandler[^\n]*', 'public class MapAutoInteractionHandler : IMapAutoInteractionHandler, System.IDisposable', text)
    text = text.replace('private MyPlayable mMyPlayable;', 'private ITrackingAutoPlayable mMyPlayable;')
    text = re.sub(r'(?m)^\s*private (?:IMapRootManagerProxy|IScriptableObjectConfig<MapAutoInteractionHandlerConfig>|IPublisher<AutoInteractionStatesUpdatedEventData>|IMapInputSupportHandlerProxy|IMyPlayableManager|IMapEntityCollectionByClass|IMapMyCharacterManagerProxy|IMyMapPositionHandlerProxy) [^\n]*\n', '', text)
    text = text.replace('private HashSet<int> mTargetEntityClassId;', '''public IMapAutoInteractionWorld World { get; set; }
    public MapAutoInteractionHandlerConfig Config { get; set; }
    public System.Action<AutoInteractionStatesUpdatedEventData> StateUpdated { get; set; }
    private HashSet<int> mTargetEntityClassId;''')
    text = text.replace('private WorldStageComponent mTargetWorldStageComponent;', '')
    text = text.replace('private TrackingWorldEntity mClickTargetEntity;', 'private TrackingWorldEntity mClickTargetEntity;\n\tpublic TrackingWorldEntity CurrentTarget => mClickTargetEntity;')
    text = text.replace('mTargetWorldStageComponent = null;', '')
    text = text.replace('Config.Value.', 'Config.')
    text = text.replace('mAutoInteractionStatesUpdatedPublisher.Publish(', 'StateUpdated?.Invoke(')
    text = text.replace('GameObject gameObject = MapMyCharacterManager.MyMeUiCharacter.GameObject;\n\t\t\tmMyPlayable = MyPlayableManager.Play(Config.AutoInteractionPlayable, gameObject, gameObject);', 'mMyPlayable = World.Play(Config.AutoInteractionPlayable);')
    text = text.replace('(Object)(object)mMyPlayable != (Object)null', 'mMyPlayable != null')
    events = '''World.EntityStarted {op} OnEntityStarted;
        World.EntityRemoved {op} OnEntityRemoved;
        World.StageInteracted {op} OnStageInteractive;
        World.ManualMoveClick {op} OnClickSuccessForMove;
        World.ManualEntityClick {op} OnClickSuccessEntity;
        World.ActionStarted {op} OnActionStarted;
        World.ActionEnded {op} OnActionEnded;'''
    text = replace_method(text, 'private void AddListener()', 'private void AddListener() { ' + events.format(op='+=') + ' }')
    text = replace_method(text, 'private void RemoveListener()', 'private void RemoveListener() { ' + events.format(op='-=') + ' }')
    start = 'void IActionAgentStartEventReceiver.ActionAgent_OnStart('
    text = replace_method(text, start, '''private void OnActionStarted(MapAutoActionType actionType, bool autoRouting)
    {
        switch (actionType)
        {
            case MapAutoActionType.Move: mIsMoving = true; return;
            case MapAutoActionType.Interaction:
            case MapAutoActionType.WorldBattleReadyShow: mIsInteracting = true; return;
        }
        if (actionType == MapAutoActionType.WorldTransfer)
        {
            if (autoRouting) mIsTransfering = true;
            else ((IMapAutoInteractionHandler)this).Stop();
        }
    }''')
    text = text.replace('void IActionAgentEndEventReceiver.ActionAgent_OnEnd(ActionAgentComponent actionAgent, ActionComponent actionComp)', 'private void OnActionEnded(MapAutoActionType actionType)').replace('switch (actionComp.ActionType)', 'switch (actionType)').replace('case ActionType.', 'case MapAutoActionType.')
    text = text.replace('void IUpdatable.Update()', 'public void Update()').replace('protected override void Dispose()', 'public void Dispose()')
    text = text.replace('MapEntityCollectionByClass.GetEntitiesByClassId', 'World.GetEntitiesByClassId').replace('ecEntities.Values', 'ecEntities')
    text = text.replace('MapMyCharacterManager.MyMeUiCharacter.GridPos', 'World.PlayerGrid').replace('MyMapPositionHandler.QueryArea', 'World.QueryArea')
    text = re.sub(r'(?m)^\s*(?:IMyMapController myMeUiCharacter = MapMyCharacterManager.MyMeUiCharacter;|long id = MeManager.MainPlayer.Id;|_ = MapMyCharacterManager.MyMeUiCharacter;|_ = MeManager.MainPlayer.Id;)\n', '', text)
    text = text.replace('CheckCanClick(value, myMeUiCharacter, id)', 'World.CanClick(value)').replace('CheckCanClick(ecEntity, myMeUiCharacter, id)', 'World.CanClick(ecEntity)')
    text = text.replace('private void OnClickSuccessForMove(Pos2d pos, bool isLogicClick)', 'private void OnClickSuccessForMove()')
    text = text.replace('private void OnClickSuccessEntity(TrackingWorldEntity entity, Pos2d pos, bool isLogicClick)', 'private void OnClickSuccessEntity(TrackingWorldEntity entity)')
    text = text.replace('entity.GetComponent<CharacterComponent>() == null', '!World.IsCharacter(entity)')
    text = replace_method(text, 'private void OnStageInteractive(', '''private void OnStageInteractive(TrackingWorldEntity stage)
    {
        mNextInteractionTime = Time.time + Config.IntervalTime;
        mNextInteractionTime += World.InteractionDuration(stage, mClickTargetEntity.ClassId);
        UpdateNextSafeTime();
        mAutonInteractionSupporter.TouchTimesSuccess();
    }''')
    text = text.replace('Parsers.Instance.MapEntityFunctionDisableInfoParser.MapEntityFunctionIsDisable(MeManager.MainPlayer, item)', 'World.FunctionDisabled(item)')
    text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("AutoInteraction_Entity_FunctionDisable_Tip"))', 'World.Broadcast("AutoInteraction_Entity_FunctionDisable_Tip")')
    text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("autoInteraction_lack_of_tili"))', 'World.Broadcast("autoInteraction_lack_of_tili")')
    text = text.replace('MeManager.MainPlayer == null', '!World.HasPlayer')
    text = text.replace('MapInput.ClickStage(ecEntity.GetComponent<WorldStageComponent>(), pos, isLogicClick: false)', 'World.ClickStage(ecEntity)')
    text = replace_method(text, 'private bool CheckCanClick(', '')
    text = replace_method(text, 'private bool CheckInInteractionRange(', '')
    text = replace_method(text, 'private bool CheckCost(', 'private bool CheckCost(TrackingWorldEntity entity) => World.CheckCosts(entity);')
    text = text.replace('void IEcContainerStartEntityEventReceiver.Container_OnEntityStart(TrackingWorldEntity entity, bool newEntity)', 'private void OnEntityStarted(TrackingWorldEntity entity)')
    text = text.replace('void IEcContainerRemoveEntityEventReceiver.Container_OnEntityRemove(TrackingWorldEntity entity, MySerializable data)', 'private void OnEntityRemoved(TrackingWorldEntity entity)')
    text = text.replace('(Object)(object)MapRootManagerProxy.MyContainer == (Object)null', '!World.HasContainer')
    text = text.replace('ecEntity.GridTransform.Pos', 'ecEntity.Grid').replace('targetOtherEntity.GridTransform.Pos', 'targetOtherEntity.Grid').replace('entityA.GridTransform.Pos', 'entityA.Grid').replace('entityB.GridTransform.Pos', 'entityB.Grid').replace('entity.GridTransform.Pos', 'entity.Grid')
    text = text.replace('EntitySourceComponent component = ecEntity.GetComponent<EntitySourceComponent>();\n\t\tif (component != null && component.EntitySourceType == EcEntitySourceType.ActivityRefresh)', 'if (World.IsActivityRefresh(ecEntity))')
    return text


def ui(name, raw):
    text = base(raw)
    text = text.replace('private IMapAutoInteractionHandler MapAutoInteractionHandler', 'public IMapAutoInteractionHandler MapAutoInteractionHandler')
    text = text.replace('private IItemIconManager ItemIconManager', 'public ITrackingItemIcons ItemIconManager')
    text = text.replace('private IResourceLoader ResourceLoader', 'public ITrackingResources ResourceLoader')
    text = text.replace('private ISubscriber<AutoInteractionStatesUpdatedEventData> mAutoInteractionStatesUpdatedSubscriber { get; set; }', '')
    text = text.replace('MeManager.MainPlayer', 'Services.Player').replace('Parsers.GameSettings.TiliId', 'Services.TiliId')
    text = text.replace('PlayerItemDataWrap itemDataWrap, long preCount, AwardSourceData awardSourceData', 'TrackingPlayerItem itemDataWrap, long preCount, object awardSourceData')
    text = text.replace('private void Awake()', 'public IMapAutoInteractionUiServices Services { get; set; }\n\tprivate void Awake()')
    text = re.sub(r'Disposable.AddTo<IDisposable>\(SubscriberExtensions.Subscribe<AutoInteractionStatesUpdatedEventData>[^\n]*\);', 'mEventDisposable.Add(Services.SubscribeAutoState(Instance_OnAutoInteractionStatesUpdated));', text)
    text = text.replace('MathUtils.Clamp(', 'TrackingAutoMath.Clamp(')
    text = text.replace('WindowManager.Instance.Close(', 'Services.Close(')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(mAutoInteractionSupporter.GetIconPath()), ref mDisposableBag)', 'TrackingResources.AddSprite(ResourceLoader, mAutoInteractionSupporter.GetIconPath(), ref mDisposableBag)')
    text = text.replace('Services.Player.GetTaskData(mAutoInteractionSupporter.TaskId).GetProgress(Services.Player)', 'Services.Player.GetTaskData(mAutoInteractionSupporter.TaskId).GetProgress()')
    text = text.replace('LanguageUtils.TextKeyArgWrap textKeyArg = new LanguageUtils.TextKeyArgWrap("{0}", CultureNumberArg.Compact(itemAmount));', '')
    text = text.replace('mTargetProgess.Init(textKeyArg, null);', 'mTargetProgess.Init("{0}", new object[] { CultureNumberArg.Compact(itemAmount) }, null);')
    text = text.replace('LanguageUtils.GetTipNumberWithPlus(count, 99L)', '(count > 99 ? string.Format(mCountLanguage.Localizer("ui_common_count_plus"), 99L) : count.ToString())')
    return text


def tracker(raw):
    text=base(raw)
    text=text.replace('SceneScopeBackgroundServiceBase, IMapScopeBackgroundService, IMapPlayerInteractionTracker','MapTrackingService')
    text=re.sub(r'(?m)^\s*private (?:IMapRootManagerProxy|IMapAutoInteractionHandler|IScriptableObjectConfig<MapPlayerInteractionTrackerConfig>|IMapInputSupportHandlerProxy|IMyMapPositionHandlerProxy) [^\n]*\n','',text)
    text=text.replace('private IDirectionGuiderDataManager DirectionGuiderDataManger','public IDirectionGuiderDataManager DirectionGuiderDataManger')
    text=text.replace('private int mTargetItem = -1;','public IMapPlayerInteractionTrackerWorld World {get;set;}\n\tpublic MapPlayerInteractionTrackerConfig Config {get;set;}\n\tprivate int mTargetItem = -1;')
    text=text.replace('Config.Value.','Config.').replace('MapRootManagerProxy.CurrentMapClassId','World.MapClassId')
    text=text.replace('MapInput.OnStageInteractive.AddListener(Instance_OnClickSuccessEntity);','World.StageInteracted += Instance_OnClickSuccessEntity;')
    text=text.replace('if (MapInput != null)','if (World != null)').replace('MapInput.OnStageInteractive.RemoveListener(Instance_OnClickSuccessEntity);','World.StageInteracted -= Instance_OnClickSuccessEntity;')
    text=text.replace('Instance_OnClickSuccessEntity(WorldStageComponent myWorldStage)','Instance_OnClickSuccessEntity(TrackingWorldEntity myWorldStage)')
    text=text.replace('UpdateRecord(WorldStageComponent myWorldStage)','UpdateRecord(TrackingWorldEntity myWorldStage)')
    text=text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.MapAutoInteraction) || MapAutoInteractionHandler == null || MapAutoInteractionHandler.IsStart','World.Player.AutoInteractionLimited || World.IsHosting')
    text=text.replace('EntitySourceComponent component = myWorldStage.GetComponent<EntitySourceComponent>();\n\t\tif (component == null || component.EntitySourceType != EcEntitySourceType.ActivityRefresh)','if (!World.IsActivityRefresh(myWorldStage))')
    text=text.replace('myWorldStage.Entity','myWorldStage').replace('myWorldStage.GridTransform.Pos','myWorldStage.Grid')
    text=text.replace('MyMapPositionHandler.QueryRegionStatus','World.QueryRegionStatus').replace('MyMapPositionHandler.QueryArea','World.QueryArea')
    text=text.replace('Parsers.GameSettings.PublicMonsterEntities.Contains(myWorldStage.ClassId)','World.IsPublicMonsterEntity(myWorldStage.ClassId)')
    a=text.index('\t\tItemEntityLocationInfo infoByEntityClassId');b=text.index('\n\t}\n',a)
    text=text[:a]+'''\t\tint item = World.InteractionItem(myWorldStage.ClassId);
        if (item > 0) UpdateInteractionItemRecord(myWorldStage, item);'''+text[b:]
    text=text.replace('myEntity.GridTransform.Pos','myEntity.Grid')
    a=text.index('\t\tItemMapLocationData locationInfos');b=text.index('\n\t\t{',a)
    text=text[:a]+'''\t\tif (World.TryMaxPublicAreas(mTargetItem, out var result))'''+text[b:]
    text=text.replace('RequireCount = 0L','Facts = World.Facts,\n\t\t\t\t\tRequireCount = 0L')
    text=text.replace('MeManager.MainPlayer.GetItemAmount','World.Player.GetItemAmount')
    text=text.replace('mapEntityGuiderTaskMonsterData.TaskData.GetProgress(MeManager.MainPlayer)','mapEntityGuiderTaskMonsterData.TaskData.GetProgress()')
    a=text.index('\t\tIStageBehStageMonsterData component');b=text.index('\n\t\t_ = obj.MonsterId;',a)
    text=text[:a]+'''\t\tif (!World.HasStageMonsterData(monsterEntity)) return false;
        World.EvaluateStageMainMonster(monsterEntity);'''+text[b:]
    return text


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned source required')
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (n + '.cs') for n in NAMES])
    for name in NAMES:
        raw = (code / (name + '.cs')).read_text('utf-8-sig')
        text = handler(raw) if name == 'MapAutoInteractionHandler' else tracker(raw) if name == 'MapPlayerInteractionTracker' else base(raw) if name.endswith('Config') else ui(name, raw)
        prefix = '''using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
'''
        path = DEST / (name + '.cs'); path.write_text(prefix + 'namespace Zjcs.Official.MapTracking\n{\nusing Object = UnityEngine.Object;\n' + text + '\n}\n', 'utf8'); meta(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    files = [DEST / (n + '.cs') for n in NAMES] + [DEST / 'AutoInteractionBindings.cs']
    (ROOT / 'assets/reference/official-map/current-map-auto-code-source-manifest.json').write_text(json.dumps(
        dict(manifest=source.version, inputs=inputs, outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files}), ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__': prepare()
