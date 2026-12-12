"""Port the selected official map-root views without replacing their state machines."""
from official_source import current_version
import hashlib
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_unity_story_playable_requests import method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapRootViews'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-root-views-source-manifest.json'
NAMESPACE = 'Zjcs.Official.MapRootViews'


def meta(path):
    token = hashlib.md5(('zjcs:current-map-root-view:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
    importer = ('MonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n  defaultReferences: []\n'
                '  executionOrder: 0\n  icon: {instanceID: 0}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n') if path.suffix == '.cs' else 'AssemblyDefinitionImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'
    if path.is_dir(): importer = 'folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'
    target = Path(str(path) + '.meta')
    if target.exists():
        text = target.read_text('utf8')
        if 'guid: ' + token + '\n' not in text: raise ValueError('Existing map-root metadata identity differs: ' + str(target))
    else: text = 'fileFormatVersion: 2\nguid: ' + token + '\n' + importer
    target.write_text('\n'.join(line.rstrip() for line in text.splitlines()) + '\n', 'utf8', newline='\n')


def convert(name, raw):
    text, _ = logging_adapter(raw)
    text = re.sub(r'(?m)^using (?:Common|Framework[^;]*|Microsoft.Extensions.DependencyInjection);\n', '', text)
    text = text.replace(', IEventReceiver', '')
    text = re.sub(r'\[Inject\]\n\t(private|protected) ([\w<>]+) (\w+) \{ get; set; \}', r'public \2 \3 { get; set; }', text)
    if name == 'ECMapView':
        text = text.replace('IMapRootManagerProxy', 'IMapRootViewContext').replace('IMyMapController', 'object')
        text = text.replace('ECMapCharacterBaseView eCView = entity.GetECView<ECMapCharacterBaseView>();',
                            'object eCView = MapRootManagerProxy.GetMapCharacterView(entity);')
    elif name == 'ECGridVisibilityAgentView':
        text = text.replace('IMapRootManagerProxy', 'IMapRootViewContext')
        text = re.sub(r'\n\tpublic IMapMyCharacterManagerProxy MapMyCharacterManager \{ get; set; \}\n',
                      '\n\tpublic IFogVisibilityPlayer Player { get; set; }\n', text)
        for before, after in {'GridVisibilityAgentComponent': 'FogVisibilityAgentData',
                'GridGroundComponentInfo': 'FogGroundInfo', 'GridGroundComponent': 'FogGroundData'}.items():
            text = re.sub(r'\b' + before + r'\b', after, text)
        text = text.replace('mGridGroundComponent = GetComponent<FogGroundData>();',
                            'mGridGroundComponent = mGridVisibilityAgent.GetComponent<FogGroundData>();')
        text = text.replace('CharacterComponent character = MeManager.Instance.MapData.MapCharacter.Character;', 'FogCharacterData character = Player.Character;')
        text = text.replace('character.GetComponent<ActionAgentComponent>().FindAction(ActionType.WorldTransfer)', 'character.FindWorldTransferAction()')
        text = text.replace('MyActionTransfer component = ((Component)entity).GetComponent<MyActionTransfer>();', 'IFogTransferClient component = Player.GetTransferClient(entity);')
        text = text.replace('(Object)(object)component != (Object)null &&', 'component != null &&')
        text = text.replace('MapMyCharacterManager.MyMeUiCharacter?.GridPos ?? character.GridTransform.Pos', 'Player.MyMeUiGridPos ?? character.GridPos')
    elif name == 'MapInput':
        text = text.replace('IMapInputSupportHandlerProxy', 'IMapRootInputSupport')
        text = re.sub(r'(TryGetComponent<[^>]+>\()ref ', r'\1out ', text)
    elif name == 'MyGridVisibilityAgent':
        text = text.replace('MyComponent<GridVisibilityAgentComponent, GridVisibilityAgentComponentInfo>',
                            'MyComponent<FogVisibilityAgentData, object>')
    elif name == 'CharacterRegionLightHandler':
        text = text.replace(' : IGridTransformPosUpdatedEventReceiver', '')
        text = text.replace('GridTransformComponent', 'IRootLightGrid').replace('IMapRootManagerProxy', 'IRootRegionLightContext')
        text = text.replace('private IRootRegionLightContext mMapRootMgr;', 'public IRootRegionLightContext Context { get; set; }\n\n\tprivate IRootRegionLightContext mMapRootMgr;')
        text = text.replace('ServiceProviderServiceExtensions.GetService<IRootRegionLightContext>(((Component)(object)mLight).GetSceneContainer())', 'Context')
        text = text.replace('MeManager.MainPlayer', 'Context.MainPlayer')
        text = text.replace('mMyEntity.Entity.GetComponent<IRootLightGrid>()', 'Context.GetGrid(mMyEntity.Entity)')
        text = text.replace('mMyEntity.Entity.GridTransform', 'Context.GetGrid(mMyEntity.Entity)')
        text = text.replace('mMyEntity.Entity.GetComponent<CharacterComponent>().PlayerId', 'Context.GetPlayerId(mMyEntity.Entity)')
        text = text.replace('PosUpdatedEvent -= (IGridTransformPosUpdatedEventReceiver)this', 'PosUpdatedEvent -= GridTransform_OnPosUpdated')
        text = text.replace('PosUpdatedEvent += (IGridTransformPosUpdatedEventReceiver)this', 'PosUpdatedEvent += GridTransform_OnPosUpdated')
        text = text.replace('gridTrans?.Container == null', 'gridTrans == null || !gridTrans.HasContainer')
        text = text.replace('gridTrans.Container.ClassId', 'gridTrans.ContainerClassId')
        text = text.replace('MapUtils.GridToRegion(classId, gridTrans.Pos)', 'mMapRootMgr.GridToRegion(classId, gridTrans.Pos)')
        text = text.replace('MapMyEntityUtils.GetMapStatusInTeam(mMapRootMgr, classId, num)', 'mMapRootMgr.GetMapStatusInTeam(classId, num)')
    using = ('using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\n'
             'using Zjcs.Official.StoryPlayables;\n'
             'using IMyEntityStartEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartEventReceiver;\n'
             'using IMyEntityRemoveEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemoveEventReceiver;\n'
             'using Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.EntityContainers;\n'
             'using MyContainer = Zjcs.Official.EntityContainers.MyContainer;\n'
             'using Zjcs.Official.EntityWorldInput;\nusing Zjcs.Official.HomeSceneInput;\n'
             'using Zjcs.Official.HomeMainUiControls;\nusing Zjcs.Official.MapRootVisibility;\n'
             'using Zjcs.Official.MapRootFog;\nusing Zjcs.Official.World.NativeTerrain.Common;\n')
    start = re.search(r'(?m)^(?:\[Serializable\]\n)?public (?:class|struct)', text).start()
    return ('// Migrated complete selected official class; consumed state/services use explicit host boundaries.\n'
            + using + text[:start] + '\nnamespace ' + NAMESPACE + '\n{\n' + text[start:] + '\n}\n')


PORTS = '''using System;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;

namespace Zjcs.Official.MapRootViews
{
    // Original view identities and live state are provided by the owning map.
    public interface IMapRootViewContext
    {
        MyContainer MyContainer { get; }
        object GetMapCharacterView(MyEntity entity);
    }
    public interface IMapRootInputSupport { void ClickPos(Vector2 position, bool isLogicClick); }
    public interface IRootLightPlayer
    {
        long Id { get; }
        event Action<int, int, MapRegionStatus, MapRegionStatus> OnMapStatusUpdate;
    }
    public interface IRootLightGrid
    {
        bool HasContainer { get; }
        int ContainerClassId { get; }
        Pos2d Pos { get; }
        event Action<IRootLightGrid, Pos2d> PosUpdatedEvent;
    }
    public interface IRootRegionLightContext
    {
        IRootLightPlayer MainPlayer { get; }
        long GetPlayerId(ECViewEntityData entity);
        IRootLightGrid GetGrid(ECViewEntityData entity);
        int GridToRegion(int mapClassId, Pos2d position);
        MapRegionStatus GetMapStatusInTeam(int mapClassId, int region);
    }
}
'''


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Review changed official map root source')
    code = source.prepared_path / 'official-code/client-source'
    names = ('ECMapView', 'ECMapCharacterSpawnerView', 'ECGridVisibilityAgentView', 'MapInput',
             'ColliderEntityInputRedirectSupporter', 'MeMapCharacterExtendSupport', 'CharacterRegionLightHandler',
             'MyGridVisibilityAgent')
    # Prove the original enum, rather than inferring its values from branch names.
    enum = (source.prepared_path / 'official-code/common-source/Common/MapRegionStatus.cs').read_text('utf-8-sig')
    DEST.mkdir(exist_ok=True); meta(DEST)
    enum_target = DEST / 'MapRegionStatus.cs'
    # Unity's project language version uses block namespaces.
    enum_target.write_text('namespace ' + NAMESPACE + '\n{\n' + enum.split('namespace Common;')[1].strip() + '\n}\n', 'utf8', newline='\n')
    meta(enum_target)
    inputs = source.verify_code_files([code / (name + '.cs') for name in names])
    enum_path = source.prepared_path / 'official-code/common-source/Common/MapRegionStatus.cs'
    inputs.update(source.verify_code_files([enum_path]))
    cloud_source = code / 'CloudController2.cs'
    cloud_port = ROOT / 'unity/Assets/Game/Runtime/Official/MapRootFog/CloudController2.cs'
    original = method(cloud_source.read_text('utf-8-sig'), 'public class CloudController2')
    installed = method(cloud_port.read_text('utf-8-sig'), 'public class CloudController2')
    for before, after in {'GridGroundComponent': 'FogGroundData', 'GridVisibilityAgentComponent': 'FogVisibilityData'}.items():
        original = re.sub(r'\b' + before + r'\b', after, original)
    for before, after in {
        'MapCameraManager.Instance.MapCamera': 'Platform.MapCamera',
        'MySceneManager.Instance.ActiveScene.SceneType != SceneType.Map': '!Platform.IsMapScene',
        'Vector2.op_Implicit(mGridGround.GridToPos(playerPos.X, playerPos.Y))': '(Vector2)mGridGround.GridToPos(playerPos.X, playerPos.Y)',
        'RenderTargetIdentifier.op_Implicit((Texture)(object)mRenderTexture)': 'new RenderTargetIdentifier((Texture)mRenderTexture)',
    }.items(): original = original.replace(before, after)
    installed = installed.replace('public IRootFogPlatform Platform {get;set;}', '')
    def tokens(text): return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))
    if tokens(original) != tokens(installed): raise ValueError('Migrate changed selected original cloud controller before reuse')
    inputs.update(source.verify_code_files([cloud_source]))
    inputs[cloud_port.relative_to(ROOT).as_posix()] = sha(cloud_port.read_bytes())
    shared_bodies = [dict(type='CloudController2', original=cloud_source.relative_to(ROOT).as_posix(),
        installed=cloud_port.relative_to(ROOT).as_posix(), adapted_body_tokens_sha256=sha(tokens(installed).encode()))]
    for name in names:
        path = DEST / (name + '.cs')
        path.write_text(convert(name, (code / (name + '.cs')).read_text('utf-8-sig')), 'utf8', newline='\n'); meta(path)
    ports = DEST / 'MapRootViewBindings.cs'; ports.write_text(PORTS, 'utf8', newline='\n'); meta(ports)
    definition = dict(name=NAMESPACE, autoReferenced=False, references=[
        'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityContainers',
        'Zjcs.Official.World.Map13EntityEvents', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.EntityWorldInput', 'Zjcs.Official.HomeSceneInput', 'Zjcs.Official.HomeMainUiControls',
        'Zjcs.Official.MapRootFog', 'Zjcs.Official.MapRootVisibility', 'Zjcs.Official.World.NativeTerrain',
        'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime'])
    assembly = DEST / (NAMESPACE + '.asmdef'); assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n'); meta(assembly)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'), *DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs, shared_bodies=shared_bodies,
        scope='Complete original map-root view, input and character-region light classes. '
              'Host boundaries retain original entity, fog, input and player identities; full native root/character integration remains required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': prepare()
