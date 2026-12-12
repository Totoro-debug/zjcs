"""Port the current official Home graph nodes, runners and shared xNode runtime."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_entity_bindings import block_end, remove_logging
from prepare_unity_profession_appearance_resolver import method

GRAPH = ROOT/'unity/Assets/Game/Runtime/Official/HomeActorGraphs'
NODE = ROOT/'unity/Assets/Game/Runtime/Official/NodeGraph'
RECEIPT = ROOT/'assets/reference/home-actor-graph-runtime-source-manifest.json'
CORE = ('HomeActionGraph', 'HomeDecisionGraph', 'HomeBehaviourGraphBase', 'HomeGraphNodeBase',
    'HomeActionNodeBase', 'HomeDecisionNodeBase', 'HomeActionCompositeNodeBase', 'HomeDecisionCompositeNodeBase',
    'HomeTypedCompositeNodeSupport', 'HomeOrderedChildrenCache', 'NodeCommonUtils', 'ActionNodeRuntimeUtility',
    'HomeActorBlackboard', 'HomeGraphNodeRuntimeStateStore', 'HomeNodeRuntimeState', 'HomeGraphExecutionContext',
    'HomeGraphType', 'HomeGraphNodeStatus', 'HomeGraphFailureInfo', 'HomeBaseGraphRunner', 'HomeActionGraphRunner',
    'HomeDecisionGraphRunner', 'HomeGraphDebugRuntimeSnapshot', 'HomeActionGraphTargetResolver',
    'IActionMoveNode', 'IActionPresentationRollbackNode', 'IHomeActorExecutionHost', 'IHomeActorPlayClipExecutionHost',
    'IHomeActorSleepExecutionHost', 'IHomeActorHostRegistry', 'HomeActorHostRegistry', 'HomeActorHostKey',
    'HomeActorMoveRequest', 'HorizontalDir', 'IHomeActorRenderStateService', 'IHomeNavigatorService',
    'HomeNavigatorService', 'HomeNavigatorTickResult', 'HomeBehaviourGraphOrchestrator',
    'HomeBehaviourGraphPhase', 'HomeForceSwitchMode', 'HomeActorMoveRuntime',
    'HomeActorChannelActionRuntime', 'IHomeActorExecutionRuntimeContext', 'HomeActorRenderStateController')
NODE_NAMES = ('Node', 'NodeGraph', 'NodePort', 'NodeDataCache', 'SceneGraph',
    'IXNodeReflectionProvider', 'DefaultXNodeReflectionProvider', 'XNodeReflectionHelper', 'XNodeReflectionProvider')
REGISTRY_NODES = ('ActionFinishNode', 'ActionProfessionConditionNode', 'DecisionFailureNode', 'DecisionSuccessNode')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def lower_primary_structs(text):
    pattern = re.compile(r'((?:public|private|internal) readonly struct (\w+))\(([^\n]*)\)([^\n]*)\n([\t ]*)\{')
    while match := pattern.search(text):
        opening = text.index('{', match.start()); closing = block_end(text, opening)
        body = text[opening+1:closing]
        pairs = [part.strip().rsplit(' ',1) for part in match[3].split(',')]
        names = {name for _, name in pairs}; assignments = []
        def field(value):
            if value[2] not in names: raise ValueError('Original primary struct field differs')
            assignments.append(value[1]+' = '+value[2]+';')
            result=value[0].replace(' = '+value[2], '')
            return result.removesuffix(';') if '{ get; }' in result else result
        body = re.sub(r'public (?:readonly )?[\w<>]+ (\w+)(?: \{ get; \})? = (\w+);',field,body)
        indent = match[5]+'\t'
        constructor = '\n'+indent+'public '+match[2]+'('+match[3]+')\n'+indent+'{\n'
        constructor += ''.join(indent+'\t'+line+'\n' for line in assignments)+indent+'}\n'
        text = text[:match.start()]+match[1]+match[4]+'\n'+match[5]+'{'+constructor+body+text[closing:]
    return text


def strip_trace(text):
    pattern = re.compile(r'(?m)^(?P<indent>[\t ]+)ILogger \w+ = HomeLog\.ActorBehaviourLog;\n.*?^(?P=indent)GZLoggerExtensions\.\w+\([^\n]*;\n',re.S)
    def replace(match):
        block = match[0]
        # Only these original diagnostic statements may cross this I/O boundary.
        for line in block.splitlines()[1:-1]:
            value = line.strip()
            if not (not value or value in ('{','}') or re.match(r'(?:bool \w+ = default;|ZLogger\w+InterpolatedStringHandler |if \(\w+\)|\w+\.Append)',value)):
                raise ValueError('Verify original trace block before adapting: '+value)
        return ''
    return pattern.sub(replace,text)


def prepare(registration_only=False):
    source=OfficialSource()
    if source.version!=current_version(): raise ValueError('Use selected current graph runtime source')
    code=source.prepared_path/'official-code/client-source'
    catalog=json.loads((ROOT/'unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json').read_bytes())
    names=set(CORE)|set(REGISTRY_NODES)|{node['node_type'] for graph in catalog['graphs'].values() for node in graph['nodes']}
    registry_source=(code/'XNode/XNodeReflectionProvider.cs').read_text('utf-8-sig')
    registry=[name for name in re.findall(r'typeof\((\w+)\)',registry_source)
        if (code/'Home.ActorBehaviour'/(name+'.cs')).is_file()]
    if len(registry)!=len(set(registry)) or not set(registry)<=names:
        raise ValueError('Verify every original Home registry node before adapting its type binding')
    used={node['node_type'] for graph in catalog['graphs'].values() for node in graph['nodes']}
    if not used<=set(registry): raise ValueError('A selected graph node is absent from the official registry')
    paths=[code/'Home.ActorBehaviour'/(name+'.cs') for name in sorted(names)]
    paths += [code/'XNode'/(name+'.cs') for name in NODE_NAMES]
    paths += [code/'XNode/XNodeReflectionProvider.cs',code/'Home.ActorBehaviour/IHomeBehaviourServiceCenter.cs',code/'NodeGraphWindowAttribute.cs']
    paths += [code.parent/'common-source/Common/Sex.cs',code/'BehaviourActTiming.cs',code/'Home/HomePlayerBehaviour.cs']
    paths.append(code/'AppearanceSystem.Runtime/AppearanceUtils.cs')
    playable_contract=code.parent/'game-framework-source/GameFramework/IMyPlayableManager.cs'
    paths.append(playable_contract)
    inputs=source.verify_code_files(paths)
    if 'MyPlayable Play(GameObject prefab, GameObject source, GameObject target,' not in playable_contract.read_text('utf-8-sig'):
        raise ValueError('Verify the original playable source/target contract before adapting it')
    sex=(code.parent/'common-source/Common/Sex.cs').read_text('utf-8-sig')
    shared_sex=(ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/Sex.cs').read_text('utf8')
    definition=re.search(r'public enum Sex\s*\{[^}]+\}',sex)[0]
    if re.sub(r'\s+','',definition) not in re.sub(r'\s+','',shared_sex):
        raise ValueError('Verify the shared current actor sex values')
    timing=(code/'BehaviourActTiming.cs').read_text('utf-8-sig')
    shared_timing=(ROOT/'unity/Assets/Game/Runtime/Official/HomeModelEnvironment/BehaviourActTiming.cs').read_text('utf8')
    definition=re.search(r'public enum BehaviourActTiming\s*\{[^}]+\}',timing)[0]
    if re.sub(r'\s+','',definition) not in re.sub(r'\s+','',shared_timing):
        raise ValueError('Verify shared behaviour notification timing values')
    prior=json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs=dict(prior) if registration_only else {}
    selected=set(REGISTRY_NODES)|{'XNodeReflectionHelper','XNodeReflectionProvider','NodeDataCache','HomeGraphServices'}
    def write(path,raw):
        key=path.relative_to(ROOT).as_posix()
        if registration_only and path.name.split('.')[0] not in selected: return
        if path.exists() and path.read_bytes()!=raw and sha(path.read_bytes())!=prior.get(key):
            raise ValueError('Preserve another graph runtime change: '+key)
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);outputs[key]=sha(raw)
    def meta(path,folder=False):
        token=hashlib.md5(('zjcs:home-actor-graph-runtime:'+path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        importer='DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix=='.asmdef' else 'TextScriptImporter' if path.suffix=='.xml' else 'MonoImporter'
        write(Path(str(path)+'.meta'),('fileFormatVersion: 2\nguid: '+token+'\n'+('folderAsset: yes\n' if folder else '')+importer+':\n  externalObjects: {}\n').encode())
    def emit(folder,name,body):
        body=re.sub(r'(?m)^using [^\n]+;\n|^namespace [^\n]+;\n|^\s*//IL_[^\n]*\n','',body)
        # Retain a logger flag if the original method also uses it as its result.
        body=re.sub(r'(?m)^(\s*)bool (enabled\w*);$',r'\1bool \2 = false;',body)
        body=remove_logging(strip_trace(body),name)
        body=lower_primary_structs(body)
        header='// Current official Home graph runtime; see the source manifest.\n'
        header+='using System;\nusing System.Collections.Generic;\nusing System.Linq;\nusing System.Reflection;\n'
        header+='using UnityEngine;\nusing UnityEngine.Serialization;\nusing Newtonsoft.Json;\n'
        header+='using Object = UnityEngine.Object;\nusing Random = UnityEngine.Random;\n'
        namespace='Zjcs.Official.NodeGraph' if folder==NODE else 'Zjcs.Official.HomeActorGraphs'
        if folder==GRAPH:
            if name=='HomeActorRenderStateController': header+='using UnityEngine.Rendering;\n'
            header+='using System.Diagnostics;\nusing Debug = UnityEngine.Debug;\nusing Zjcs.Official.NodeGraph;\n'
            header+='using Zjcs.Official.HomeEntityBindings;\nusing Zjcs.Official.HomeNavigation;\n'
            header+='using Zjcs.Official.HomeActorSchedule;\nusing Zjcs.Official.HomeEnvironmentTime;\n'
            header+='using Sex = Zjcs.Official.ProfessionUI.Sex;\n'
            header+='using Profession = Zjcs.Official.ProfessionUI.Profession;\n'
            header+='using ActionEventData = Zjcs.Official.HomeFurniture.ActionEventData;\n'
            header+='using BehaviourActTiming = Zjcs.Official.HomeModelEnvironment.BehaviourActTiming;\n'
        path=folder/(name+'.cs')
        alias='using NodeGraph = Zjcs.Official.NodeGraph.NodeGraph;\n' if folder==GRAPH else ''
        text=header+'namespace '+namespace+'\n{\n'+alias+body.strip()+'\n}\n'
        write(path,('\n'.join(line.rstrip() for line in text.splitlines())+'\n').encode());meta(path)
    for folder in (GRAPH,NODE): meta(folder,True)
    for name in NODE_NAMES:
        text=(code/'XNode'/(name+'.cs')).read_text('utf-8-sig')
        if name=='Node':
            unused=method(text,'protected bool CheckInputsHasServerNode()')
            if any('CheckInputsHasServerNode' in path.read_text('utf-8-sig') for path in paths if path.parent.name=='Home.ActorBehaviour'):
                raise ValueError('The actor runtime now consumes server story validation')
            text=text.replace(unused,'')
            text=text.replace('ColorUtility.TryParseHtmlString(hex, ref color)','ColorUtility.TryParseHtmlString(hex, out color)')
            text=text.replace('Color32.op_Implicit(new Color32(r, g, b, byte.MaxValue))','(Color)new Color32(r, g, b, byte.MaxValue)')
        elif name=='XNodeReflectionProvider':
            # Retain the official Home registry's order and exact type bindings.
            # Other story entries belong to their existing story adapters.
            entries=''.join('        Type.GetType("Zjcs.Official.HomeActorGraphs.'+node+
                ', Zjcs.Official.HomeActorGraphs", true),\n' for node in registry)
            text='public class XNodeReflectionProvider : IXNodeReflectionProvider\n{\n'+\
                '    public List<Type> GetAllTypes() => new List<Type>\n    {\n'+entries+'    };\n}'
        elif name=='NodeDataCache':
            old='portDataCache = new PortDataCache();\n\t\tList<Type> allTypes = XNodeReflectionHelper.CreateProvider().GetAllTypes();'
            new='List<Type> allTypes = XNodeReflectionHelper.CreateProvider().GetAllTypes();\n\t\tportDataCache = new PortDataCache();'
            if old not in text: raise ValueError('Verify original node cache initialization before adapting failed type binding')
            text=text.replace(old,new)
        elif name=='NodePort':
            text=text.replace('Object.op_Implicit((Object)(object)node)','((bool)(Object)(object)node)')
        emit(NODE,name,text)
    emit(NODE,'NodeGraphWindowAttribute',(code/'NodeGraphWindowAttribute.cs').read_text('utf-8-sig'))
    for name in sorted(names):
        text=(code/'Home.ActorBehaviour'/(name+'.cs')).read_text('utf-8-sig')
        text=text.replace('AssetGuidProxy<HomeActionGraph>','AssetGuidProxy<ScriptableObject>')
        text=text.replace('IResourceLoader','IHomeActorGraphLoader')
        text=text.replace('AssetOperationHandle<HomeActionGraph>','IHomeActionGraphOperationHandle')
        text=text.replace('executionResourceLoader.LoadAssetByGuid<HomeActionGraph>(', 'executionResourceLoader.LoadActionGraph(')
        text=text.replace('.Config.Value.HomeTimeScaleRuntime','.HomeTimeScaleRuntime')
        if name=='ActionProfessionConditionNode':
            text=text.replace('AppearanceUtils.GetBaseProfession(context.ServiceCenter.HomeData.PlayerData.Profession)',
                'context.ServiceCenter.HomeData.PlayerData.BaseProfession')
        text=text.replace('HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit()',
            'HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(context.ServiceCenter.IsPlaying, context.ServiceCenter.MainPlayerNaturalTimeLimited)')
        text=text.replace('new HomeTimedBehaviourSelectionContext(context.ServiceCenter.HomeData, snapshot,',
            'new HomeTimedBehaviourSelectionContext(HomeGraphScheduleData.Wrap(context.ServiceCenter.HomeData), new HomeSchedulePointSelection(snapshot),')
        text=text.replace('enableFrequencyLimit, blackboard)', 'enableFrequencyLimit, context.ServiceCenter.RandomRange, blackboard)')
        text=text.replace('context.ServiceCenter.MainPlayerNaturalTimeLimited), context.Blackboard)',
            'context.ServiceCenter.MainPlayerNaturalTimeLimited), context.ServiceCenter.RandomRange, context.Blackboard)')
        if name=='DecisionSelectTimedBehaviourNode':
            text=text.replace('WriteSelectionResult(context.Blackboard, result, context.CurrentDay)',
                'WriteSelectionResult(context.Blackboard, result, context.CurrentDay, context.ServiceCenter.RandomRange)')
            text=text.replace('HomeTimedBehaviourSelectionResult result, int currentDay)',
                'HomeTimedBehaviourSelectionResult result, int currentDay, Func<int,int,int> range)')
            text=text.replace('.GetRandomDuration()', '.GetRandomDuration(range)')
        else:
            text=text.replace('.GetRandomDuration()', '.GetRandomDuration(context.ServiceCenter.RandomRange)')
        text=text.replace('RandomUtils.Range(0, childNodes.Length)',
            'HomeScheduleRandom.Range(0, childNodes.Length, context.ServiceCenter.RandomRange)')
        if name=='HomeActorBlackboard':
            text=text.replace('public class HomeActorBlackboard','public class HomeActorBlackboard : IHomeNavigatorActorState, IHomeScheduleFrequencyOwner')
            opening=text.index('{')
            properties='\n'+''.join('    '+typ+' IHomeNavigatorActorState.'+field+' => '+field+';\n' for typ,field in (
                ('long','ActorId'),('HomeCharacterType','ActorType'),('string','CurrentSpaceId'),('string','CurrentUnitId'),
                ('string','CurrentPointId'),('string','CurrentRouteNodeId'),('bool','HasCurrentTemporaryRouteEdgePosition'),
                ('HomeTemporaryRouteEdgePosition','CurrentTemporaryRouteEdgePosition')))
            text=text[:opening+1]+properties+text[opening+1:]
        if name=='HomeActionGraphRunner':
            opening=text.index('\n{')
            declaration=text[text.index('public class HomeActionGraphRunner'):opening]
            parameters='HomeActionGraph graph, HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore'
            base='HomeBaseGraphRunner<HomeActionGraph>'
            initializer='graph, HomeGraphExecutionContext.CreateActionContext(blackboard, serviceCenter, runtimeStateStore), serviceCenter.HomeEnvironmentManager'
            expected='public class HomeActionGraphRunner('+parameters+') : '+base+'('+initializer+')'
            if declaration!=expected: raise ValueError('Verify action runner constructor before lowering it')
            text=text.replace(declaration,'public class HomeActionGraphRunner : '+base)
            insert=text.index('{',text.index('public class HomeActionGraphRunner'))+1
            text=text[:insert]+'\n    public HomeActionGraphRunner('+parameters+') : base('+initializer+') {}\n'+text[insert:]
        emit(GRAPH,name,text)
    template=ROOT/'scripts/templates/home_actor_graphs/HomeGraphServices.cs'
    emit(GRAPH,'HomeGraphServices',template.read_text('utf-8-sig'))
    catalog_template=template.with_name('HomeActorGraphCatalog.cs')
    emit(GRAPH,'HomeActorGraphCatalog',catalog_template.read_text('utf-8-sig'))
    clip_template=template.with_name('HomeActorAnimationClipCatalog.cs')
    emit(GRAPH,'HomeActorAnimationClipCatalog',clip_template.read_text('utf-8-sig'))
    player=(code/'Home/HomePlayerBehaviour.cs').read_text('utf-8-sig')
    speed=method(player,'private float ResolveMoveSpeed(float requestMoveSpeed)')
    speed=speed.replace('private float ResolveMoveSpeed','public static float ResolveMoveSpeed')
    emit(GRAPH,'HomePlayerMovementPolicy','public static class HomePlayerMovementPolicy\n{\n'+speed+'\n}')
    for folder,name,refs in ((NODE,'Zjcs.Official.NodeGraph',['Unity.Newtonsoft.Json']),
        (GRAPH,'Zjcs.Official.HomeActorGraphs',['Zjcs.Official.NodeGraph','Zjcs.Official.HomeEntityBindings',
        'Zjcs.Official.HomeNavigation','Zjcs.Official.HomeActorSchedule','Zjcs.Official.HomeEnvironmentTime',
        'Zjcs.Official.HomeFurniture','Zjcs.Official.HomeModelEnvironment','Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI','Unity.Newtonsoft.Json'])):
        path=folder/(name+'.asmdef');write(path,(json.dumps(dict(name=name,references=refs),indent=2)+'\n').encode());meta(path)
    linker=GRAPH/'link.xml'
    write(linker,b'<linker>\n  <assembly fullname="Zjcs.Official.HomeActorGraphs" preserve="all" />\n  <assembly fullname="Zjcs.Official.NodeGraph" preserve="all" />\n</linker>\n');meta(linker)
    for path in (Path(__file__),template,catalog_template,clip_template,
        GRAPH/'HomeActorPlayableAssets.cs', GRAPH/'HomeActorPlayableAssets.cs.meta',
        ROOT/'assets/reference/home-actor-playables-native-source-manifest.json',
        ROOT/'scripts/prepare_home_entity_bindings.py',ROOT/'scripts/prepare_unity_profession_appearance_resolver.py',
        ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionAppearanceBindings.cs'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    validation_inputs={path.relative_to(ROOT).as_posix():sha(path.read_bytes()) for path in (
        ROOT/'scripts/fixtures/home_actor_graph_runtime_validation.cs',ROOT/'scripts/test_home_actor_graph_runtime.ps1',
        ROOT/'scripts/unity_isolated_desktop.ps1',ROOT/'scripts/unity_internal_display.ps1',ROOT/'scripts/validation_workspace.ps1',
        ROOT/'scripts/prepare_home_navigation_validation.py',ROOT/'assets/reference/home-actor-graphs-source-manifest.json',
        ROOT/'assets/reference/home-actor-animation-clips-source-manifest.json')}
    proof=dict(manifest=source.version,inputs=inputs,outputs=outputs,validation_inputs=validation_inputs,
        scope='Original complete node control flow, shared state, runners, orchestrator, navigation, local movement, channel actions and render-state restoration; the native loader resolves selected animation clips and playable prefabs. Formal host and scene integration remain pending.',
        adaptations=['Shared binding, schedule and navigation types are reused; action graph descriptors retain the original GUID.',
            'Scene time, player data, random source, playables and events cross explicit mandatory host interfaces.',
            'The playable boundary retains the original prefab/source/target argument order and GameObject types.',
            'The official explicit registry retains all 34 Home actor node types and their order through exact migrated assembly/type names; other story entries remain in their existing adapters. Required-type binding failure leaves node-cache initialization retryable.',
            'The profession condition reuses the formal player-appearance base-profession implementation, including initial and equipped weapon handling.',
            'Original logging is mapped to Unity diagnostics; primary constructors and decompiler syntax are lowered for Unity.'])
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Prepared original actor graph runtime:',len(names),'actor sources;',len(NODE_NAMES),'shared node sources;',len(outputs),'outputs')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--node-registration-only',action='store_true',
        help='Regenerate the node registry and direct contracts while preserving other module work')
    prepare(parser.parse_args().node_registration_only)
