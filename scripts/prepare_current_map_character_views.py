"""Port complete current world-map character views and their consumed boundaries."""
from official_source import current_version
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_unity_story_playable_requests import method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapCharacterViews'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-character-views-source-manifest.json'
NAMESPACE = 'Zjcs.Official.MapCharacterViews'
NAMES = ('ECMapCharacterBaseView', 'ECWorldMapCharacterView', 'MyMapCharacterDataSupporter',
         'MapCharacterOverlayHandler', 'MyMapCharacterGridOverlaySupporter',
         'MyMapMainCharacterAgent', 'PlayerDirectionGuiderItemProvider', 'IMyMapController',
         'ECViewExtensions', 'MyMapCharacterStatusType', 'DirectionGuiderItemType',
         'DirectionGuiderItemPriority', 'IDirectionGuiderItemProvider',
         'MyMapCharacterBase', 'MyWorldMapCharacter')


def convert(name, raw):
    text, _ = logging_adapter(raw)
    if name in ('ECMapCharacterBaseView','ECWorldMapCharacterView'):
        text=re.sub(r'(public (?:abstract )?class '+name+r'\b)',r'[System.Serializable]\n\1',text)
    text = re.sub(r'(?m)^using (?:Common|AppearanceSystem|Framework[^;]*);\n', '', text)
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    text = text.replace('[Inject]\n\tprivate ', 'public ').replace('[Inject]\n\tpublic ', 'public ')
    text = text.replace(', IEventReceiver', '')
    for before, after in {'GridMoverComponent': 'GridMoverComponentData',
                          'ActionAgentComponent': 'ActionAgentComponentData',
                          'ActorTargetData': 'IProfessionInfoTarget',
                          'PlayerIcon': 'IMapCharacterIcon'}.items():
        text = re.sub(r'\b' + before + r'\b', after, text)
    text = text.replace('ActionAgentComponentData ActionAgentComponentData', 'ActionAgentComponentData ActionAgentComponent')
    text = text.replace('Object.op_Implicit((Object)(object)mData.PlayerAppearance)', '(bool)mData.PlayerAppearance')
    text = text.replace('MeManager.MainPlayer.Id', 'MapMyCharacterManager.Context.MainPlayerId')
    if name == 'MyMapCharacterDataSupporter':
        # Preserve the original serialized object reference. The original icon
        # implementation must implement this consumed contract before activation.
        text = text.replace('private IMapCharacterIcon mMyIcon;', 'private Component mMyIcon;')
        text = text.replace('IMapCharacterIcon MyIcon => mMyIcon;', 'IMapCharacterIcon MyIcon => (IMapCharacterIcon)mMyIcon;')
    elif name == 'ECWorldMapCharacterView':
        text = text.replace('MyContainer myContainer = myEntity.myContainer;', 'MyContainer myContainer = (MyContainer)myEntity.myContainer;')
        text = text.replace('IMapRootManagerProxy', 'IMapCharacterRootContext')
        text = text.replace('MeManager.MainTeam?.TeamLeaderId', 'MapMyCharacterManager.Context.TeamLeaderId')
        text = text.replace('MeManager.Instance.OnTeamUpdate.AddListener(InitTeamMemberItem)',
                            'MapMyCharacterManager.Context.TeamUpdated += InitTeamMemberItem')
        text = text.replace('MeManager.Instance?.OnTeamUpdate.RemoveListener(InitTeamMemberItem)',
                            'MapMyCharacterManager.Context.TeamUpdated -= InitTeamMemberItem')
        text = text.replace('ServiceProviderExtensions.Instantiate<MeMapCharacterExtendSupport>(mOwner.GetSceneContainer(), meMapCharacterExtendSupportPrefab, mData.MeSupportSlot, false)',
                            'MapRootManagerProxy.Instantiate(meMapCharacterExtendSupportPrefab, mData.MeSupportSlot, false)')
    elif name == 'MyMapMainCharacterAgent':
        text = text.replace(' : IGridTransformPosUpdatedEventReceiver', '')
        text = text.replace('MapCameraManager.CameraType', 'MapCharacterCameraType')
        text = text.replace('MeManager.MainTeam != null && MeManager.MainTeam.TeamLeaderId != MapMyCharacterManager.Context.MainPlayerId',
                            'mMapMyCharacterManager.Context.TeamLeaderId.HasValue && mMapMyCharacterManager.Context.TeamLeaderId != mMapMyCharacterManager.Context.MainPlayerId')
        text = text.replace('MapCameraManager.Instance.SetCameraType(cameraType)', 'mMapMyCharacterManager.Context.SetCameraType(cameraType)')
        text = text.replace('PosUpdatedEvent += (IGridTransformPosUpdatedEventReceiver)this', 'PosUpdatedEvent += GridTransform_OnPosUpdated')
        text = text.replace('PosUpdatedEvent -= (IGridTransformPosUpdatedEventReceiver)this', 'PosUpdatedEvent -= GridTransform_OnPosUpdated')
        text = text.replace('void IGridTransformPosUpdatedEventReceiver.GridTransform_OnPosUpdated(GridTransformComponent transform, Pos2d prePos)',
                            'private void GridTransform_OnPosUpdated(IMapCharacterGrid transform, Pos2d prePos)')
        text = text.replace('EcContainer container', 'IMapCharacterContainer container')
        text = text.replace('MapInfoManager.Instance.GetMapInfo(classId).MapType', 'mMapMyCharacterManager.Context.GetMapType(classId)')
        text = text.replace('container.RootEntity.GetComponent<AreaAgentComponent>().GridToRegion(container.ClassId, pos)',
                            'container.GridToRegion(container.ClassId, pos)')
        text = text.replace('MeManager.MainPlayer.GetMapRegionStatus(classId, num)', 'mMapMyCharacterManager.Context.GetMapRegionStatus(classId, num)')
        text = text.replace('MapRegionProgressManager.Instance.GetRegionMaxProgress(classId, num)', 'mMapMyCharacterManager.Context.GetRegionMaxProgress(classId, num)')
        text = text.replace('ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerUnlockRegionForNoInteraction(new PlayerUnlockRegionForNoInteractionRequest\n\t\t\t\t{\n\t\t\t\t\tMapClassId = classId\n\t\t\t\t})',
                            'mMapMyCharacterManager.Context.UnlockRegionForNoInteraction(classId)')
    elif name == 'PlayerDirectionGuiderItemProvider' or name == 'IDirectionGuiderItemProvider':
        text = text.replace('ADirectionGuiderItemUIBase', 'Component')
        text = text.replace('DirectionGuiderDisplayConfig.ConfigData', 'MapDirectionGuiderConfig')
    elif name == 'MyMapCharacterBase':
        text = text.replace('EcComponentInfoEmpty', 'object')
        text = text.replace(' where T : EcComponent where TInfo : EcComponentInfo', '')
        text = text.replace(' where T : EcComponent', '')
    elif name == 'MyWorldMapCharacter':
        text = text.replace('WorldMapCharacterComponent, WorldMapCharacterComponentInfo', 'IMapCharacter, object')
    using = '''using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
'''
    # Usings remain outside the namespace, including sources with no using.
    lines = text.splitlines()
    imports = []
    while lines and (lines[0].startswith('using ') or not lines[0].strip()):
        imports.append(lines.pop(0))
    return ('// Complete selected official source; platform state and services are explicit.\n'
            + using + '\n'.join(imports) + '\nnamespace ' + NAMESPACE + '\n{\n'
            + '\n'.join(line.rstrip() for line in lines) + '\n}\n')


PORTS = '''using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Official.MapCharacterViews
{
    // These are consumed projections of existing original components, never
    // replacement implementations of their rules or local player policy.
    public interface IMapCharacterIcon
    {
        void Init(IProfessionInfoTarget target, bool keepUpdate = true, bool forceShowStatus = false);
        void ResetInitState();
    }
    public interface IMapCharacterIdentity
    {
        long PlayerId { get; }
        IProfessionInfoTarget TargetData { get; }
    }
    public interface IMapCharacterGrid
    {
        Pos2d Pos { get; }
        event Action<IMapCharacterGrid, Pos2d> PosUpdatedEvent;
    }
    public interface IMapCharacterContainer
    {
        int ClassId { get; }
        int GridToRegion(int mapClassId, Pos2d position);
    }
    public interface IMapCharacter : IEntityComponentInfoSource
    {
        ECViewEntityData Entity { get; }
        IMapCharacterIdentity Character { get; }
        IMapCharacterGrid GridTransform { get; }
        IMapCharacterContainer Container { get; }
        PlayerStatus PlayerStatus { get; }
        PlayerStatus GetMeTeamStatus();
        bool TryGetTeamAllMembers(ref List<IMapCharacter> members);
        event Action<PlayerStatus, PlayerStatus> OnPlayerStatusUpdate;
    }
    public interface IMapCharacterContext
    {
        long MainPlayerId { get; }
        long? TeamLeaderId { get; }
        event Action TeamUpdated;
        void SetCameraType(MapCharacterCameraType type);
        MapType GetMapType(int mapClassId);
        MapRegionStatus GetMapRegionStatus(int mapClassId, int region);
        int GetRegionMaxProgress(int mapClassId, int region);
        void UnlockRegionForNoInteraction(int mapClassId);
    }
    public interface IMapMyCharacterManagerProxy
    {
        IMapCharacterContext Context { get; }
        void NotifyMeCharacterIniting(IMyMapController controller);
        void NotifyMeCharacterInited(IMyMapController controller);
        void AddCharacter(long playerId, IMyMapController controller);
        bool TryGetCharacter(long playerId, out IMyMapController controller);
        void RemoveCharacter(long playerId);
    }
    public interface IMapScreenPlayerOptimizer { void DirtyGrid(Pos2d position); }
    public interface IMapCharacterRootContext
    {
        T GetEcView<T>() where T : class, IECView;
        MeMapCharacterExtendSupport Instantiate(MeMapCharacterExtendSupport prefab, Transform parent, bool worldPositionStays);
    }
    public sealed class MapDirectionGuiderConfig { public Component[] ItemUIList; }
    public interface IDirectionGuiderDisplayManager
    {
        void Add(IDirectionGuiderItemProvider provider);
        void Remove(IDirectionGuiderItemProvider provider);
        MapDirectionGuiderConfig GetConfigData(DirectionGuiderItemType type);
        T BorrowItemUI<T>(IDirectionGuiderItemProvider provider, Component prefab) where T : Component;
        void ReturnItemUI(Component item);
    }
}
'''


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Review changed official character source')
    code = source.prepared_path / 'official-code/client-source'
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs = source.verify_code_files([code / (name + '.cs') for name in NAMES]
                                     + [common / (name + '.cs') for name in ('PlayerStatus', 'MapType')]
                                     + [code / 'MapCameraManager.cs'])
    DEST.mkdir(exist_ok=True); meta(DEST)
    for name in NAMES:
        target = DEST / (name + '.cs')
        target.write_text(convert(name, (code / (name + '.cs')).read_text('utf-8-sig')), 'utf8', newline='\n'); meta(target)
    for name in ('PlayerStatus', 'MapType'):
        raw = (common / (name + '.cs')).read_text('utf-8-sig').split('namespace Common;')[1].strip()
        target = DEST / (name + '.cs')
        target.write_text('namespace ' + NAMESPACE + '\n{\n' + raw + '\n}\n', 'utf8', newline='\n'); meta(target)
    camera = method((code / 'MapCameraManager.cs').read_text('utf-8-sig'), 'public enum CameraType')
    target = DEST / 'MapCharacterCameraType.cs'
    target.write_text('namespace ' + NAMESPACE + '\n{\n' + camera.replace('CameraType', 'MapCharacterCameraType') + '\n}\n', 'utf8', newline='\n'); meta(target)
    target = DEST / 'MapCharacterViewBindings.cs'; target.write_text(PORTS, 'utf8', newline='\n'); meta(target)
    definition = dict(name=NAMESPACE, autoReferenced=False, references=[
        'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityClientComponents',
        'Zjcs.Official.EntityContainers', 'Zjcs.Official.StorySourceFade', 'Zjcs.Official.StoryAnimation',
        'Zjcs.Official.EntityTransformViews', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.MapRootViews', 'Zjcs.Official.World.NativeTerrain'])
    target = DEST / (NAMESPACE + '.asmdef'); target.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n'); meta(target)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    platform = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMapCharacterPresentation'
    meta(platform)
    for path in platform.iterdir():
        if path.suffix in ('.cs', '.asmdef'): meta(path)
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'), *DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs,
        scope='Complete original map-character base/world views, lifecycle, status mapping, overlay and player direction provider. '
              'State/services are required consumed contracts. The full 3001 native hierarchy and formal map entry still require integration.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': prepare()
