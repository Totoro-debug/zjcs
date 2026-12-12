"""Port full current world-character movement, terrain and shallow effects."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapCharacterEffects'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-character-effects-source-manifest.json'
NAMESPACE = 'Zjcs.Official.MapCharacterEffects'
NAMES = ('MapCharacterMoveEffectSupport', 'IMoveEffectProvider', 'MoveEffectProviderDefault',
         'MoveEffectProviderForMoveType', 'TerrainStepEffect', 'TerrainStepEffectConfig',
         'ITerrainStepEffectOverride', 'ECCharacterShallowEffectView', 'MyCharacterShallowEffect', 'TransformLocker')


def convert(name, raw):
    text, _ = logging_adapter(raw)
    if name=='ECCharacterShallowEffectView':text=text.replace('public class ECCharacterShallowEffectView','[System.Serializable]\npublic class ECCharacterShallowEffectView')
    text = re.sub(r'(?m)^using (?:Common|AppearanceSystem[^;]*|Framework[^;]*|GameFramework);\n', '', text)
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    text = text.replace('[Inject]\n\tprivate ', 'public ')
    text = text.replace('\t[SubclassSelector]\n', '').replace('[ScriptableObjectConfig]\n', '')
    text = text.replace(', IEventReceiver', '')
    text = text.replace('IMyContainerHandler', 'IMapMovementContainer')
    text = text.replace('IResourceLoader', 'IProfessionImageResourceLoader')
    text = text.replace('AssetOperationHandle<GameObject>', 'IProfessionAssetOperation<GameObject>')
    text = text.replace('IScriptableObjectConfig<TerrainStepEffectConfig>', 'TerrainStepEffectConfig')
    text = text.replace('TerrainStepEffectConfig value = Config.Value;', 'TerrainStepEffectConfig value = Config;')
    text = text.replace('IMapEntityLockForSlideAreaHandler', 'IMapCharacterSlideArea')
    text = text.replace('Vector2.op_Implicit(((Component)this).transform.localPosition)', '(Vector2)((Component)this).transform.localPosition')
    text = text.replace('Vector2.op_Implicit(val)', '(Vector3)val')
    text = text.replace('Object.op_Implicit((Object)(object)mMyTransform)', '(bool)mMyTransform')
    using = '''using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.World.NativeTerrain.Common;
using IMyEntityStartPostEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartPostEventReceiver;
using IMyEntityRemovePreEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemovePreEventReceiver;
'''
    lines = text.splitlines(); imports = []
    while lines and (lines[0].startswith('using ') or not lines[0].strip()): imports.append(lines.pop(0))
    return ('// Complete selected original client source; see current map-character-effects receipt.\n'
            + using + '\n'.join(imports) + '\nnamespace ' + NAMESPACE + '\n{\n'
            + '\n'.join(line.rstrip() for line in lines) + '\n}\n')


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Review changed original character effects')
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in NAMES])
    DEST.mkdir(exist_ok=True); meta(DEST)
    for name in NAMES:
        target = DEST / (name + '.cs')
        target.write_text(convert(name, (code / (name + '.cs')).read_text('utf-8-sig')), 'utf8', newline='\n'); meta(target)
    target = DEST / 'MapCharacterEffectBindings.cs'
    target.write_text('''using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.MapCharacterEffects
{
    // Queries from the actual owning map's original slide lock handler.
    public interface IMapCharacterSlideArea
    {
        bool HaveLock { get; }
        bool IsSlideArea(Pos2d position);
    }
}
''', 'utf8', newline='\n'); meta(target)
    definition = dict(name=NAMESPACE, autoReferenced=False, references=[
        'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityClientComponents',
        'Zjcs.Official.EntityContainers', 'Zjcs.Official.EntityTransformViews', 'Zjcs.Official.World.Map13EntityEvents',
        'Zjcs.Official.EntityMapViews', 'Zjcs.Official.MapCharacterViews', 'Zjcs.Official.ProfessionUI',
        'Zjcs.Official.StoryPlayables', 'Zjcs.Official.StoryPlayableManager', 'Zjcs.Official.World.NativeTerrain'])
    target = DEST / (NAMESPACE + '.asmdef'); target.write_text(json.dumps(definition, indent=2)+'\n', 'utf8', newline='\n'); meta(target)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    for relative in ('scripts/prepare_current_map_character_effect_validation.py', 'scripts/fixtures/map_character_effect_checks.cs'):
        inputs[relative] = sha((ROOT / relative).read_bytes())
    dependencies = {}
    for name in ('current-map-character-views-source-manifest.json', 'current-entity-map-views-source-manifest.json'):
        path = ROOT / 'assets/reference/official-map' / name
        if json.loads(path.read_bytes())['manifest'] != source.version: raise ValueError('Review historical effect dependency: '+name)
        dependencies[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'), *DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, dependencies=dependencies, outputs=outputs,
        scope='Complete original world-character movement providers, visibility replay, terrain direction/GUID cache, '
              'shallow-material view and transform lock. Reuses original movement interface, sensor, shallow controller, '
              'appearance renderer and resource lease contracts. Actual 3001 hierarchy, full effects/configuration '
              'resource closure and formal map entry remain required.'), ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


if __name__ == '__main__': prepare()
