"""Port the original around-player NPC position selection through grid identities."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_map13_sources import meta
from prepare_unity_story_playable_requests import method

TARGET = ROOT / 'unity/Assets/Game/Runtime/Official/StoryEntityMovement/MapEntityAroundPlayerPosition.cs'
REMOVAL = ROOT / 'unity/Assets/Game/Runtime/Official/StoryNpcRequests/ExclusiveNpcRemoval.cs'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-story-spawning-source-manifest.json'


def adapted(original):
    directions = original[original.index('public static readonly List<Pos2d> sLeft_Search'):original.index('\n\t[Inject]', original.index('public static readonly List<Pos2d> sLeft_Search'))]
    parts = [method(original, signature) for signature in (
        'private bool GeneralEntityPosition', 'private bool FindTargetPos', 'private bool PosInRange')]
    text = directions + '\n\n' + '\n\n'.join(parts)
    substitutions = {
        'private bool GeneralEntityPosition': 'public bool GeneralEntityPosition',
        'IMyMapController character': 'IStorySpawnCharacter character',
        'MyEntity thirdEntity': 'IStorySpawnGrid thirdEntity',
        'GridTransformComponent gridTransformComponent': 'IStorySpawnGrid gridTransformComponent',
        '(Object)null != (Object)(object)thirdEntity': 'thirdEntity != null',
        'thirdEntity.Entity.GetComponent<GridTransformComponent>()': 'thirdEntity',
        'character.MyEntity.Entity.GetComponent<GridTransformComponent>()': 'character.OriginalGrid',
        'character.MyGridTransform.GetFlipXByScale()': 'character.FlipX',
    }
    for old, new in substitutions.items():
        text = text.replace(old, new)
    return ('// Original current selection bodies; only character/grid identity boundaries differ.\n'
        'using System.Collections.Generic;\nusing UnityEngine;\n'
        'using Zjcs.Official.World.NativeTerrain.Common;\n'
        'namespace Zjcs.Official.StoryEntityMovement\n{\n'
        'public interface IStorySpawnGrid\n{\n    Pos2d Pos { get; }\n    IEnumerable<Pos2d> RangeList { get; }\n}\n'
        'public interface IStorySpawnCharacter\n{\n    Pos2d GridPos { get; }\n'
        '    IStorySpawnGrid OriginalGrid { get; }\n    bool FlipX { get; }\n}\n'
        'public sealed class MapEntityAroundPlayerPosition\n{\n' + text + '\n}\n}\n')


def removal_body(original):
    signatures = ('public override void OnEnd', 'private void PlayPlayables',
        'private void OnRemoveEntityComplete', 'private void OnPlayableStop',
        'private void CleanPlayables', 'private void CleanAllEntities',
        'public override void CleanWhileStoryAllEnd', 'private MyEntity FindExistEntity')
    text = '\n\n'.join(method(original, signature) for signature in signatures)
    text = text.replace('public override void OnEnd', 'public void OnEnd')
    text = text.replace('public override void CleanWhileStoryAllEnd', 'public void CleanWhileStoryAllEnd')
    text = text.replace('\n\t\tbase.OnEnd();', '').replace('\n\t\tbase.CleanWhileStoryAllEnd();', '')
    text = text.replace('MeManager.MainMap == null || (Object)null == (Object)(object)MapRootManagerProxy.MapRoot', '!HasMap()')
    return ('// Original current cfg-removal callback and cleanup bodies.\n'
        'using System;\nusing System.Collections.Generic;\nusing System.Threading;\n'
        'using Cysharp.Threading.Tasks;\nusing UnityEngine;\nusing Object = UnityEngine.Object;\n'
        'using Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.StoryPlayables;\n'
        'using Zjcs.Official.StoryPlayableRequests;\nnamespace Zjcs.Official.StoryNpcRequests\n{\n'
        '[Serializable] public sealed class StoryEntityPlayablePair\n{\n'
        '    public int EntityClassId;\n    public StoryPlayableSelect StoryPlayableSelect;\n}\n'
        'public sealed class ExclusiveNpcRemoval\n{\n'
        '    public IStoryNpcMapRoot MapRootManagerProxy;\n'
        '    public IStoryHandleProxy mStoryHandleProxy;\n    public Func<bool> HasMap;\n'
        '    public List<StoryEntityPlayablePair> RemoveEntities;\n    public float PlayableDura = -1f;\n'
        '    private List<MyPlayable> mEntityPlayables;\n    private List<MyEntity> mAllEntities;\n'
        '    private int mRemoveEntityCount;\n'
        '    public async UniTask Play(CancellationToken token)\n    {\n'
        '        if (!HasMap() || !MapRootManagerProxy.MyContainer) return;\n'
        '        PlayPlayables();\n        int count = RemoveEntities?.Count ?? 0;\n'
        '        await UniTask.WaitUntil(() => mRemoveEntityCount >= count, (PlayerLoopTiming)8, token)\n'
        '            .Timeout(TimeSpan.FromSeconds(10), (DelayType)0, (PlayerLoopTiming)8);\n'
        '    }\n' + text + '\n}\n}\n')


def build(install=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/AddMapEntityAroundPlayerNode.cs'
    verified = source.verify_code_files([original, code / 'client-source/StoryUtils.cs',
        code / 'client-source/AddMapExclusiveNpcAroundPlayerNode.cs',
        code / 'client-source/RemoveMapEntitiesByCfgNode.cs', code / 'client-source/StoryEntityPlayablePair.cs'])
    ports = {TARGET: adapted(original.read_text('utf-8-sig')),
        REMOVAL: removal_body((code / 'client-source/RemoveMapEntitiesByCfgNode.cs').read_text('utf-8-sig'))}
    for target, expected in ports.items():
        if install:
            if target.exists() and target.read_text('utf8') != expected:
                raise ValueError('Preserve modified original story port: ' + str(target))
            target.write_text(expected, 'utf8', newline='\n')
            meta(target)
        if not target.exists() or target.read_text('utf8') != expected:
            raise ValueError('Original story bodies differ from deterministic type adaptation: ' + str(target))
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    dependencies = {}
    for name in ('current-island-npc-views', 'current-island-npc-model', 'current-island-npc-playables',
                 'map10-native-audio'):
        receipt = ROOT / 'assets/reference/official-map' / (name + '-source-manifest.json')
        dependency = json.loads(receipt.read_bytes())
        if dependency['manifest'] != source.version:
            raise ValueError('Selected original NPC dependency differs: ' + name)
        outputs = dependency['outputs']
        if isinstance(outputs, dict):
            outputs = [dict(path=path, sha256=sha) for path, sha in outputs.items()]
        for row in outputs:
            if digest(ROOT / row['path']) != row['sha256']:
                raise ValueError('Original NPC dependency changed: ' + row['path'])
        dependencies[receipt.relative_to(ROOT).as_posix()] = digest(receipt)
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    adapters = [runtime / relative for relative in (
        'Offline/World/NativeMapNpcPresentation/NativeMapNpcInstantiation.cs',
        'Presentation/World/NativeStoryNpcScope.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeStoryNpcSpawning.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeStoryNpcs.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryPlayables.cs',
        'Presentation/World/Zjcs.Presentation.World.asmdef')]
    proof = dict(manifest=source.version, verified_code=verified,
        dependencies=dependencies,
        tools={Path(__file__).relative_to(ROOT).as_posix(): digest(Path(__file__))},
        outputs={p.relative_to(ROOT).as_posix(): digest(p) for target in ports for p in (target, Path(str(target) + '.meta'))},
        adapters={p.relative_to(ROOT).as_posix(): digest(p) for p in adapters},
        operation='Preserve original candidate order, player and third-body exclusion, directional search, fallback and facing. '
            'The scene supplies the same original ground candidates and character/grid identity. '
            'Keep cfg-removal callbacks, playable unload, fade-completion wait and cleanup in their original order.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Verified original current around-player NPC position selection')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    build(parser.parse_args().install)
