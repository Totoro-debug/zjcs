"""Keep original tracking provider selection and event order across typed map services."""
import re

NAMES = ('PlayerDirectionGuiderItemProvider', 'MapItemDirectionGuiderItemProvider',
    'MapMonsterDirectionGuiderItemProvider', 'MapPosListDirectionGuiderItemProvider',
    'MapEntityInteractionDirectionGuiderItemProvider')


def replace_method(text, signature, replacement):
    start = text.index(signature); opening = text.index('{', start); end = opening + 1; depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}'); end += 1
    return text[:start] + replacement + text[end:]


def adapt(name, text):
    if name not in NAMES: return text
    text = text.replace(', IMyContainerAddEntityEventReceiver, IEventReceiver, IMyContainerRemoveEntityEventReceiver', '')
    text = text.replace(', IEcContainerDestroyEntityEventReceiver, IEventReceiver', '')
    text = re.sub(r'(?m)^\s*private (?:IMapRootManagerProxy|IMyMapPositionHandlerProxy|IWorldStageEntityHandler|IMapMyCharacterManagerProxy|IMapInputSupportHandlerProxy) \w+ \{ get; set; \}\n', '', text)
    text = text.replace('private IDirectionGuiderDataManager DirectionGuiderDataManager', 'public IDirectionGuiderDataManager DirectionGuiderDataManager')
    text = text.replace('private IDirectionGuiderDisplayManager DirectionGuiderDisplayManager', 'public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager')
    if name != 'PlayerDirectionGuiderItemProvider':
        opening = text.index('{', text.index('public class '))
        text = text[:opening + 1] + '\n\tpublic ITrackingMapWorld World { get; set; }\n\tpublic ShowMapRequire Panels { get; set; }' + text[opening + 1:]
    text = text.replace('IMyMapController', 'ITrackingMapWorld')
    text = text.replace('ShowMapRequire.Instance', 'Panels')
    text = text.replace('MeManager.MainPlayer', 'World.Player')
    text = text.replace('Parsers.GameSettings.MapItemDirectionGuiderTriggerItemTypes', 'World.ItemDirectionTriggerTypes')
    text = text.replace('PlayerItemDataWrap', 'TrackingPlayerItem').replace('AwardSourceData', 'object')
    text = text.replace('ItemInfo mItemInfo', 'TrackingItemInfo mItemInfo')
    text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'World.Facts.Item(')
    text = text.replace('MapRootManagerProxy.Minimap.ResourcePointManager', 'World.ResourcePoints')
    text = text.replace('MapMyCharacterManager.MyMeUiCharacter.GridPos', 'World.PlayerGrid')
    text = text.replace('MyMapPositionHandlerProxy.GridToPos(', 'World.GridToPos(')
    text = text.replace('DirectionGuiderUtils.GetCenterPos(area, mMapEntityGuiderItemData.MapClassId, mMapEntityGuiderItemData.ItemId)', 'World.ItemRegionCenter(area, mMapEntityGuiderItemData.MapClassId, mMapEntityGuiderItemData.ItemId)')
    text = text.replace('MapRootManagerProxy.GridGround.GetCenterTopPos(mGuiderData.PosList)', 'DirectionGuiderUtils.GetCenterTopWorldPos(World.GridToPos, mGuiderData.PosList)')
    if name == 'MapMonsterDirectionGuiderItemProvider':
        text = text.replace('MapRootManagerProxy.MyContainer.EntityAddEvent += (IMyContainerAddEntityEventReceiver)this;', 'World.EntityAdded += MyContainer_OnEntityAdd;')
        text = text.replace('MapRootManagerProxy.MyContainer.EntityRemoveEvent += (IMyContainerRemoveEntityEventReceiver)this;', 'World.EntityRemoved += MyContainer_OnEntityRemove;')
        text = text.replace('if ((Object)(object)MapRootManagerProxy.MyContainer != (Object)null)', 'if (World != null)')
        text = text.replace('MapRootManagerProxy.MyContainer.EntityAddEvent -= (IMyContainerAddEntityEventReceiver)this;', 'World.EntityAdded -= MyContainer_OnEntityAdd;')
        text = text.replace('MapRootManagerProxy.MyContainer.EntityRemoveEvent -= (IMyContainerRemoveEntityEventReceiver)this;', 'World.EntityRemoved -= MyContainer_OnEntityRemove;')
        text = text.replace('void IMyContainerAddEntityEventReceiver.MyContainer_OnEntityAdd(MyEntity myEntity)', 'private void MyContainer_OnEntityAdd(TrackingWorldEntity myEntity)')
        text = text.replace('void IMyContainerRemoveEntityEventReceiver.MyContainer_OnEntityRemove(MyEntity myEntity)', 'private void MyContainer_OnEntityRemove(TrackingWorldEntity myEntity)')
        text = text.replace('MyEntity mTargetEntity', 'TrackingWorldEntity mTargetEntity')
        text = text.replace('((Object)(object)mTargetEntity != (Object)null)', '(mTargetEntity != null)').replace('((Object)(object)mTargetEntity == (Object)null)', '(mTargetEntity == null)')
        text = text.replace('MapRootManagerProxy.MyContainer.MyRootEntity.Entity.GetComponent<AreaAgentComponent>().Info.AreaInfos[area].PosList', 'World.RegionPositions(area)')
        text = text.replace('MonsterType monsterType = Parsers.Instance.MonsterInfoParser.Get(mMonsterData.MonsterId).MonsterType;\n\t\t\tif (monsterType != MonsterType.Normal)', 'if (!World.IsNormalMonster(mMonsterData.MonsterId))')
        text = text.replace('MapEntityWorldStageType type = monsterType.ToMapEntityWorldStageType();\n\t\t\t\tif (!WorldStageEntityHandler.TryGetMyEntities(type, out var entities))', 'if (!World.TryMonsterEntities(mMonsterData.MonsterId, out var entities))')
        text = replace_method(text, 'private List<Pos2d> GetMinDistanceEntityPosList(', '''private List<Pos2d> GetMinDistanceEntityPosList(int area, IEnumerable<TrackingWorldEntity> entities)
    {
        Pos2d gridPos = World.PlayerGrid;
        int num = int.MaxValue;
        TrackingWorldEntity ecEntity = null;
        mTargetEntity = null;
        foreach (TrackingWorldEntity entity in entities)
        {
            if (entity.Area == area)
            {
                int num2 = Pos2d.Distance(gridPos, entity.Grid);
                if (num2 < num) { num = num2; ecEntity = entity; }
            }
        }
        if (ecEntity == null) return null;
        mTargetEntity = World.FindEntity(ecEntity.Id);
        List<Pos2d> list = new List<Pos2d>();
        foreach (Pos2d item in ecEntity.BodyOffsets) list.Add(ecEntity.Grid + item);
        return list;
    }''')
    if name == 'MapEntityInteractionDirectionGuiderItemProvider':
        text = text.replace('if (MapInput != null)', 'if (World != null)')
        text = text.replace('MapInput.OnStageInteractive.AddListener(Instance_OnStageInteractive);', 'World.StageInteracted += Instance_OnStageInteractive;')
        text = text.replace('MapInput.OnStageInteractive.RemoveListener(Instance_OnStageInteractive);', 'World.StageInteracted -= Instance_OnStageInteractive;')
        text = text.replace('MeManager.Instance.MapData.DestroyEntityEvent += (IEcContainerDestroyEntityEventReceiver)this;', 'World.EntityDestroyed += Container_OnEntityDestroy;')
        text = text.replace('MeManager.Instance.MapData.DestroyEntityEvent -= (IEcContainerDestroyEntityEventReceiver)this;', 'World.EntityDestroyed -= Container_OnEntityDestroy;')
        text = re.sub(r'IMapGuiderEntityClassIdData mapGuiderEntityClassIdData = [^;]+;\s*BroadcastManager.ShowErrText\([^;]+;', 'World.InvalidTarget(mGuiderData);', text)
        text = text.replace('WorldStageComponent worldStage', 'TrackingWorldEntity worldStage').replace('mGuiderData.IsTargetEntity(worldStage.Entity)', 'mGuiderData.IsTargetEntity(worldStage)')
        text = text.replace('EcEntity entity, MySerializable data', 'TrackingWorldEntity entity')
    return text
