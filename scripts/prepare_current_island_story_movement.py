"""Bind current original story movement and the embedded exclusive chick root."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_map14_entity_loading import diagnostics

CODE = ROOT / '.tools/source-packages/current/official-code'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-story-movement-source-manifest.json'
MOVEMENT = ROOT / 'unity/Assets/Game/Runtime/Official/StoryEntityMovement/MapEntityMoveBehaviour.cs'
REGISTRY = ROOT / 'unity/Assets/Game/Resources/Map10/NativeStoryPlayables/story-registry.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))


def movement_body(source):
    source = source.replace('using Common;\nusing Framework.Logging;\nusing Framework.Logging.InterpolatedStringHandler;',
        'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.EntityClientComponents;\nusing Zjcs.Official.EntityMapViews;\nusing Zjcs.Official.World.NativeTerrain.Common;')
    source = re.sub(r'\n\s*\[Rename\([^\n]+\)\]', '', source)
    source = source.replace(' : IStoryBehaviour', '').replace('GridGroundComponent gridGround', 'IMapMovementGround gridGround')
    source = source.replace('Parsers.GameSettings.WorldMoveTime', 'WorldMoveTime')
    source = source.replace('private MyEntity mMover;', 'public float WorldMoveTime { private get; set; }\n\n\tprivate MyEntity mMover;')
    source = source.replace('\t\tGLoggerErrorInterpolatedStringHandler message;\n\t\tbool enabled;\n', '')
    pattern = (r'\s*(?:message = new GLoggerErrorInterpolatedStringHandler|GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler)[^\n]*\n'
        r'\s*if \(enabled\)\n\s*\{\n\s*message.AppendLiteral\(("[^\n]+")\);\n\s*\}\n\s*Log.Error\([^\n]*\);')
    source, count = re.subn(pattern, r'\n\t\t\tDebug.LogError(\1);', source)
    if count != 4 or 'GLogger' in source or 'Log.Error' in source:
        raise ValueError('Review changed original movement diagnostics')
    start = source.index('[Serializable]')
    return ('// Original 911_156995 story movement body; see current-island-story-movement source receipt.\n'
        + source[:start] + 'namespace Zjcs.Official.StoryEntityMovement\n{\n' + source[start:] + '\n}\n')


def tokens(text):
    return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))


def verify_exclusive_handler(source, target, class_name='MyClientStoryNPCEntityHandler'):
    """Recheck the reused full client handler against this source version."""
    source, _ = diagnostics(source)
    substitutions = {
        'Parsers.Instance.EcDataCenterParser.GetCommonPrefab(classId)': 'myContainer.SharedServices.GetCommonPrefab(classId)',
        'EntityUtils.InstantiateEntity(commonPrefab)': 'myContainer.SharedServices.Instantiate(commonPrefab)',
        'ecEntity.Container = myContainer.Container;': 'myContainer.SharedServices.SetContainer(ecEntity, myContainer.SharedContainer);',
        'ecEntity.Id = NewClientEntityID();': 'myContainer.SharedServices.SetIdentifier(ecEntity, NewClientEntityID());',
        'ecEntity.Awake();': 'myContainer.SharedServices.Awake(ecEntity);',
        'EntitySourceComponent component = entity.GetComponent<EntitySourceComponent>();': 'IClientEntitySource component = myContainer.SharedServices.Source(entity);',
        'GridTransformComponent component2 = entity.GetComponent<GridTransformComponent>();': 'IClientEntityGrid component2 = myContainer.SharedServices.Grid(entity);',
        'MeManager.MainPlayer.Id': 'myContainer.SharedServices.MainPlayerId',
        'TryGetComponent<MyTransform>(ref myTransform)': 'TryGetComponent<MyTransform>(out myTransform)',
        '\t\tMoveAgent moveAgent = default;\n': '',
        '!((Component)ent).gameObject.TryGetComponent<MoveAgent>(ref moveAgent)': '!myContainer.SharedServices.HasMoveAgent(ent)',
        '((Component)ent).gameObject.AddComponent<MoveAgent>();': 'myContainer.SharedServices.AddMoveAgent(ent);',
    }
    for before, after in substitutions.items():
        source = source.replace(before, after)
    source = re.sub(r'\bEcEntity\b', 'ECViewEntityData', source)
    def body(text):
        start = text.index('public class ' + class_name)
        brace = text.index('{', start)
        depth, end = 1, brace + 1
        while depth:
            depth += (text[end] == '{') - (text[end] == '}')
            end += 1
        # Logging is a platform endpoint; compare all executable branches and fields.
        text = re.sub(r'(?:UnityEngine\.)?Debug\.Log(?:Error|Warning|Exception)?\([^\n]*\);', '', text[start:end])
        return tokens(text)
    if body(source) != body(target):
        import difflib
        delta = '\n'.join(difflib.unified_diff(body(source).split(';'), body(target).split(';')))
        raise ValueError('Reused exclusive NPC handler differs from current source:\n' + delta[:3000])
    return sha(body(source).encode())


def build():
    manifest = json.loads((CODE.parent / 'code-manifest.json').read_bytes())
    if manifest['manifest'] != '911_156995':
        raise ValueError('Use the selected current official code')
    assemblies = [CODE / 'managed/decoded' / name for name in ('Assembly-CSharp.dll', 'Console.dll')]
    for path in assemblies:
        if sha(path.read_bytes()) != manifest['assemblies'][path.name]['decoded_sha256']:
            raise ValueError('Current original assembly differs: ' + path.name)
    source = CODE / 'client-source/MapEntityMoveBehaviour.cs'
    expected = movement_body(source.read_text('utf-8-sig'))
    if MOVEMENT.read_text('utf8') != expected:
        raise ValueError('Original movement port differs from its deterministic adaptation')
    handler_source = CODE / 'client-source/MyClientStoryNPCEntityHandler.cs'
    handler = ROOT / 'unity/Assets/Game/Runtime/Official/EntityContainers/MyClientStoryNPCEntityHandler.cs'
    handler_hash = verify_exclusive_handler(handler_source.read_text('utf-8-sig'), handler.read_text('utf8'))
    ordinary_source = CODE / 'client-source/MyClientEntityHandler.cs'
    ordinary = handler.with_name('MyClientEntityHandler.cs')
    ordinary_hash = verify_exclusive_handler(ordinary_source.read_text('utf-8-sig'), ordinary.read_text('utf8'), 'MyClientEntityHandler')
    removal_receipt = ROOT / 'assets/reference/official-map/current-story-npc-removal-source-manifest.json'
    removal = json.loads(removal_receipt.read_bytes())
    if removal['manifest'] != manifest['manifest']:
        raise ValueError('Use the selected original story entity removal handler')
    for relative, digest in removal['outputs'].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('Original story removal dependency differs: ' + relative)
    chick_proof = ROOT / 'assets/reference/official-map/current-island-chick-views-source-manifest.json'
    registry_source = ROOT / 'unity/Assets/Official/World/Map/10/NativeNpcViewsCurrent/Resources/Map10/Native/Npcs/registry.json'
    chick = json.loads(chick_proof.read_bytes())
    if chick['manifest'] != '911_156995':
        raise ValueError('Use the selected original chick root')
    for relative, digest in chick['outputs'].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('Current native chick dependency differs: ' + relative)
    entry, = [row for row in chick['selections'] if row['kind'] == 'root']
    registry = json.loads(registry_source.read_bytes())
    registry['Entries'].append(dict(ClassId=8417, Kind='root', OriginalPath=entry['asset']['path'],
        OriginalGuid=entry['asset']['guid'], Resource=entry['resource']))
    registry_bytes = (json.dumps(registry, ensure_ascii=False, indent=2) + '\n').encode()
    if REGISTRY.read_text('utf8') != registry_bytes.decode():
        raise ValueError('Story entity source-address registry differs')
    adapter_paths = [ROOT / 'unity/Assets/Game/Runtime' / relative for relative in (
        'Presentation/World/NativeStoryNpcScope.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeStoryNpcs.cs',
        'Offline/World/NativeMap14ClientEntities/NativeMap14ClientEntityState.cs')]
    inputs = [source, handler_source, ordinary_source, removal_receipt,
        CODE / 'common-source/Common/GridGroundComponent.cs', CODE / 'common-source/Common/GridVisibilityAgentComponent.cs',
        CODE / 'common-source/AStar/AStarUtils.cs', CODE / 'common-source/AStar/DefaultAStarMovableHandler.cs',
        CODE / 'client-source/MapEntityMoveNode.cs',
        CODE / 'common-source/Common/MapEntityFunctionDisableInfoParser.cs', CODE / 'client-source/AddMapEntityAroundPlayerNode.cs', CODE / 'client-source/AddMapEntityAtPosNode.cs', chick_proof, registry_source,
        ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json']
    verified_code = OfficialSource().verify_code_files([path for path in inputs if path.suffix == '.cs'])
    outputs = [MOVEMENT, REGISTRY, MOVEMENT.parent / 'Zjcs.Official.StoryEntityMovement.asmdef', *adapter_paths]
    proof = dict(verified_code=verified_code, manifest=manifest['manifest'], assemblies=[record(path) for path in assemblies], inputs=[record(path) for path in inputs],
        tools=[record(Path(__file__))], outputs=[record(path) for path in outputs],
        original_movement_body_tokens_sha256=sha(tokens(expected).encode()),
        current_exclusive_handler_body_tokens_sha256=handler_hash,
        current_ordinary_handler_body_tokens_sha256=ordinary_hash,
        boundaries=['Original MoveAgent, original shared clock, original GridMover/GridGround path queries and rotated body offsets',
            'Source ordinary/exclusive NPC identities, component initialization, Awake, MyStart, removal and native root resource lifetime',
            'The presentation event partition owns its root and ordinary/exclusive story actors; placed entities remain with the map renderer'],
        scope='Current 8417 ordinary and exclusive NPC creation, original movement and source entity removal in the production island story adapter. Complete placed roots, player root and other story actors remain separate integration work.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Verified current original story movement, both client handlers and original entity removal')


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
