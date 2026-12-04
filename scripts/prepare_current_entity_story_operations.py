"""Port current original conditional world-stage providers and story operations."""
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT, Apk
from official_source import OfficialSource
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/EntityStoryOperations'
RECEIPT = ROOT / 'assets/reference/official-map/current-entity-story-operations-source-manifest.json'
CLIENT = ('ECWorldStageCfgConditionProvider', 'ECWorldStageInteractionOperationStoryBase',
          'ECWorldStageInteractionOperationOnlyStory', 'IStoryInputParams', 'StoryNationShopParam',
          'IDialogInitiator', 'IDialogInitiatorActionParam')
COMMON = ('MapTalkScenario', 'DialogInitiatorActionType')

CONTRACTS = '''using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;
namespace Zjcs.Official.EntityStoryOperations
{
    public sealed class MapEntityBehaviorMatchInfo { public string Tag; public int ConditionId; }
    public interface IEntityMapCondition { bool IsMet(object player); }
    public interface IEntityBehaviorParser { MapEntityBehaviorMatchInfo Get(int id); }
    public interface IEntityConditionParser { IEntityMapCondition GetCondition(int id); }
    public interface IEntityMapConditionContext
    {
        int CurrentMapClassId { get; }
        object MainPlayer { get; }
        int ResolveLogicEntityId(EcEntityIdentifier id);
        string GetEntityTag(ECViewEntityData entity);
        IEntityBehaviorParser MapEntityBehMatchInfoParser { get; }
        IEntityConditionParser ConditionInfoParser { get; }
    }
    public interface IEntityStoryDataHub { void SupplyMapClassId(int mapClassId); }
    public interface IEntityStoryExtraData { bool TryGetShopLevelGroupId(out int value); }
    public interface IEntityStoryMapRoot
    {
        int CurrentMapClassId { get; }
        ClientContainer MyContainer { get; }
        IEntityStoryDataHub CreateDataHub();
        IDisposable SubscribeHookMapInput(EcEntityIdentifier id);
    }
    public interface IEntityStoryFocus
    {
        void SetEntityFocusPlayer();
        void RemoveEntityFocusPlayer();
    }
    public interface IEntityStoryPerformance
    {
        MyEntity FindMyEntityByEcEntity(ECViewEntityData entity);
        IEntityStoryFocus GetFocusView(MyEntity entity);
    }
    public interface IEntityStoryPlayback
    {
        UniTask Play(ECViewEntityData entity, MapTalkScenario scenario, IEntityStoryDataHub dataHub,
            Action initialize, IServiceProvider provider, CancellationToken token,
            IStoryInputParams storyParam, IDialogInitiator initiator);
    }
}
'''


def convert(text, name):
    text = text.replace('namespace Common;\n', '')
    text = re.sub(r'(?m)^using (?:Common|Framework(?:\.[\w.]+)?|Microsoft\.Extensions\.DependencyInjection);\n', '', text)
    text, _ = logging_adapter(text)
    text = re.sub(r'(?m)^\s*(?:GLogger\w+InterpolatedStringHandler message|bool enabled);\n', '', text)
    text = text.replace('WorldStageComponent', 'ECWorldStageStateData')
    text = text.replace('IMapRootManagerProxy', 'IEntityStoryMapRoot' if name.endswith('StoryBase') else 'IEntityMapConditionContext')
    text = re.sub(r'ServiceProviderServiceExtensions.GetService<(\w+)>\((\w+)\)', r'(\1)\2.GetService(typeof(\1))', text)
    text = text.replace('EcEntity entity', 'ECViewEntityData entity').replace('private EcEntity ', 'private ECViewEntityData ')
    text = text.replace('worldStageComponet.Entity', 'WorldStageOperationServices.State(worldStageComponet).Entity')
    text = text.replace('eCWorldStageInteractionOperationStoryBase.mECWorldStageStateData.Entity',
        'WorldStageOperationServices.State(eCWorldStageInteractionOperationStoryBase.mECWorldStageStateData).Entity')
    text = text.replace('mECWorldStageStateData.Entity', 'WorldStageOperationServices.State(mECWorldStageStateData).Entity')
    if name == 'ECWorldStageCfgConditionProvider':
        text = text.replace('MapMyEntityUtils.MyEntityId2LoEntityId(', 'mMapRootManagerProxy.ResolveLogicEntityId(')
        text = text.replace('MapEntityBehMatchInfoParser mapEntityBehMatchInfoParser = Parsers.Instance.MapEntityBehMatchInfoParser;',
            'IEntityBehaviorParser mapEntityBehMatchInfoParser = mMapRootManagerProxy.MapEntityBehMatchInfoParser;')
        text = text.replace('ConditionInfoParser conditionInfoParser = Parsers.Instance.ConditionInfoParser;',
            'IEntityConditionParser conditionInfoParser = mMapRootManagerProxy.ConditionInfoParser;')
        text = text.replace('MapEntityBehMatchInfo mapEntityBehMatchInfo', 'MapEntityBehaviorMatchInfo mapEntityBehMatchInfo')
        text = text.replace('entity.GetEntityTag()', 'mMapRootManagerProxy.GetEntityTag(entity)')
        text = text.replace('ICondition condition', 'IEntityMapCondition condition')
        text = text.replace('MeManager.MainPlayer', 'mMapRootManagerProxy.MainPlayer')
    if name == 'ECWorldStageInteractionOperationStoryBase':
        text = text.replace('IPerformanceEntityProxy', 'IEntityStoryPerformance')
        text = text.replace('ECEntityFoucsControllerView', 'IEntityStoryFocus')
        text = text.replace('myEntity.GetECView<IEntityStoryFocus>()', 'mPerformanceEntityProxy.GetFocusView(myEntity)')
        text = text.replace('ICondition.DataHub', 'IEntityStoryDataHub')
        text = text.replace('new IEntityStoryDataHub(MeManager.MainPlayer)', 'eCWorldStageInteractionOperationStoryBase.mMapRootMgr.CreateDataHub()')
        text = text.replace('dataHub.Supply(ConditionDataType.PlayerMapClassId, ', 'dataHub.SupplyMapClassId(')
        text = text.replace('EntityExtraDataComponent', 'IEntityStoryExtraData')
        text = text.replace('component.TryGetInt(EntityExtraDataType.ShopLevelGroupId, ', 'component.TryGetShopLevelGroupId(')
        text = text.replace('.ECMapView.SubscribeHookMapInput(', '.SubscribeHookMapInput(')
        text = text.replace('private Awaiter ', 'private UniTask.Awaiter ').replace('Awaiter val', 'UniTask.Awaiter val')
        text = text.replace('AwaitUnsafeOnCompleted<Awaiter,', 'AwaitUnsafeOnCompleted<UniTask.Awaiter,')
        text = text.replace('MapTalkUtils.Play((IPlayerPlayStateModule)provider.GetService(typeof(IPlayerPlayStateModule)), ',
            '((IEntityStoryPlayback)provider.GetService(typeof(IEntityStoryPlayback))).Play(')
    if any(token in text for token in ('GLogger', 'MeManager.', 'Parsers.', 'MapTalkUtils.', 'ServiceProviderServiceExtensions', 'WorldStageComponent')):
        raise ValueError('Unbound current entity story dependency: ' + name)
    first = re.search(r'(?m)^public (?:abstract class|class|interface|enum)', text).start()
    return ('// Original current client body; see current-entity-story-operations source receipt.\n'
        'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\n'
        'using Zjcs.Official.EntityWorldStages;\nusing Zjcs.Official.EntityStageOperations;\n'
        'using Zjcs.Official.EntityLifecycle;\n' + text[:first] + '\nnamespace Zjcs.Official.EntityStoryOperations\n{\n'
        + text[first:] + '\n}\n')


def build():
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    paths = [code / 'client-source' / (name + '.cs') for name in CLIENT]
    paths += [code / 'common-source/Common' / (name + '.cs') for name in COMMON]
    inputs = source.verify_code_files(paths)
    files = {path.name: convert(path.read_text('utf-8-sig'), path.stem).encode() for path in paths}
    files['EntityStoryOperationBindings.cs'] = CONTRACTS.encode()
    definition = dict(name='Zjcs.Official.EntityStoryOperations', autoReferenced=False, references=[
        'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityWorldStages', 'Zjcs.Official.EntityStageOperations',
        'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityContainers', 'Zjcs.Official.StoryPlayables', 'UniTask'])
    files['Zjcs.Official.EntityStoryOperations.asmdef'] = (json.dumps(definition, indent=2) + '\n').encode()
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}; DEST.mkdir(exist_ok=True)
    for name, raw in files.items():
        path = DEST / name
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve modified entity story operation: ' + str(path))
        path.write_bytes(raw); metadata = Path(str(path) + '.meta')
        if not metadata.exists():
            importer = 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:entity-story-operations:' + name).encode()).hexdigest()
                + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata): outputs[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
    metadata = Path(str(DEST) + '.meta')
    if not metadata.exists():
        metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:entity-story-operations:folder').hexdigest()
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[metadata.relative_to(ROOT).as_posix()] = sha(metadata.read_bytes())
    from prepare_mainline_shared_world_data import meta
    assets = ROOT / 'unity/Assets/Official/World/Shared/NativeEntityStoryConfigurationCurrent'
    folder = assets / 'Resources/EntityStoryOperations'
    folder.mkdir(parents=True, exist_ok=True)
    with Apk.current() as apk:
        table = apk.asset('config_luban_map', '/map_entity_behaviour_match.g.bytes')
        raw = table.read().m_Script.encode('utf8', 'surrogateescape')
        table_source = dict(source=apk.provenance(table), payload_sha256=sha(raw))
    target = folder / 'map_entity_behaviour_match.g.bytes'
    catalog = folder / 'catalog.json'
    resource = 'EntityStoryOperations/map_entity_behaviour_match.g'
    payloads = {target: raw, catalog: (json.dumps(dict(Manifest=source.version, Resource=resource,
        OriginalPath='Config/Luban/Map/map_entity_behaviour_match.g.bytes', Sha256=sha(raw)), indent=2) + '\n').encode()}
    for path, raw in payloads.items():
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve changed story configuration: ' + str(path))
        path.write_bytes(raw); meta(path)
    for directory in (assets, *sorted(p for p in assets.rglob('*') if p.is_dir())): meta(directory)
    for path in [Path(str(assets) + '.meta'), *sorted(p for p in assets.rglob('*') if p.is_file())]:
        outputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    delegated = [code / 'common-source/Common' / (name + '.cs') for name in (
        'ICondition', 'MapEntityExtra', 'EntityExtraDataComponent')]
    delegated += [code / 'common-source/MeManager.cs', code / 'client-source/MapMyEntityUtils.cs']
    inputs.update(source.verify_code_files(delegated))
    bindings = ROOT / 'unity/Assets/Game/Runtime/Offline/World/EntityStoryOperations'
    for path in sorted(bindings.rglob('*')):
        if path.is_file():
            if path.suffix != '.meta' and not Path(str(path) + '.meta').exists(): meta(path)
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    original_console = code / 'managed/decoded/Console.dll'
    runtime_console = ROOT / 'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    if sha(original_console.read_bytes()) != sha(runtime_console.read_bytes()):
        raise ValueError('Entity story queries require the current original Console assembly')
    for path in (original_console, runtime_console): inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs, behavior_table=table_source,
        adaptations=['Explicit actual player, condition/parser and map-data queries',
            'Existing original stage/entity ports and explicit playback, input-hook and focus services',
            'Complete original async state machine retained; UniTask awaiter names qualified',
            'Diagnostic logger and namespace adaptation'],
        scope='Original conditional configuration and story-operation bodies; native world services, '
            'NPC prefab binding, formal story dispatch and full island playthrough remain required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Ported current entity story operations', flush=True)


if __name__ == '__main__': build()
