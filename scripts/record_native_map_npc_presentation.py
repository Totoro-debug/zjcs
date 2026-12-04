"""Record current NPC platform bindings and their retained original dependencies."""
import hashlib
import json
from pathlib import Path
import re
from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_story_playable_requests import method

DEST = ROOT / 'assets/reference/official-map/current-native-map-npc-presentation-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime'


def record():
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    paths = [code / 'client-source' / (name + '.cs') for name in (
        'MyEntity', 'MyContainer', 'MyClientEntityHandler', 'MyClientStoryNPCEntityHandler',
        'MyEntityLoadHandler', 'MapDisplayPoolHandle', 'MapDisplayManager', 'MyMapDisplay', 'ECViewDriver',
        'MapEntityTipDotNodeLinker')]
    paths += [code / 'client-source/Common/MyEntityIndexHandler.cs']
    paths += [code / 'common-source/Common' / (name + '.cs') for name in (
        'MapAreaInfo', 'MapAreaInfoParser', 'MapEntityExtra', 'EntitySourceComponent', 'EntityMapDisplayInfoParser')]
    inputs = source.verify_code_files(paths)
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    dependencies = {}
    for name in ('map14-entity-lifecycle', 'map14-entity-containers', 'map14-entity-loading',
                 'map14-map-display-runtime', 'map14-client-components', 'current-entity-story-operations',
                 'current-island-npc-views', 'current-shared-map-resources'):
        path = ROOT / 'assets/reference/official-map' / (name + '-source-manifest.json')
        payload = path.read_bytes(); proof = json.loads(payload)
        dependencies[path.relative_to(ROOT).as_posix()] = dict(sha256=sha(payload), manifest=proof.get('manifest'))
    verified = []
    for original, local, signature in (
        (code / 'common-source/Common/EntityMapDisplayInfoParser.cs',
         RUNTIME / 'Official/World/Map13Entities/EntityMapDisplayInfoParser.cs', 'public EntityMapDisplayInfo Get('),
        (code / 'client-source/Common/MyEntityIndexHandler.cs',
         RUNTIME / 'Official/EntityIndex/MyEntityIndexHandler.cs', 'public string GetEntityPath(')):
        def tokens(path):
            body = method(path.read_text('utf-8-sig'), signature)
            return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', body))
        current, retained = tokens(original), tokens(local)
        if current != retained: raise ValueError('Review changed current original NPC lookup: ' + signature)
        inputs[local.relative_to(ROOT).as_posix()] = sha(local.read_bytes())
        verified.append(dict(original=original.relative_to(ROOT).as_posix(), installed=local.relative_to(ROOT).as_posix(),
            method=signature, body_tokens_sha256=sha(current.encode())))
    files = [path for path in (RUNTIME / 'Offline/World/NativeMapNpcPresentation').iterdir() if path.is_file()]
    files += [RUNTIME / 'Offline/World/NativeMapNpcPresentation.meta']
    for name in ('NativeMyEntityBinding.cs', 'Zjcs.Offline.World.NativeMap14EntityLifecycle.asmdef'):
        path = RUNTIME / 'Offline/World/NativeMap14EntityLifecycle' / name
        files += [path, Path(str(path) + '.meta')]
    outputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in files}
    for path in files:
        if path.suffix != '.meta' and not Path(str(path) + '.meta').is_file(): raise ValueError('Missing native NPC metadata: ' + str(path))
    for name in ('record_native_map_npc_presentation.py', 'prepare_island_npc_views_validation.py',
                 'fixtures/native_npc_lifecycle_validation.cs', 'fixtures/island_npc_views_validation.cs'):
        path = ROOT / 'scripts' / name; inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    DEST.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs,
        dependency_receipts=dependencies, current_lookup_compatibility=verified,
        adaptations=['Current source-address registry, full original entity index and area table in the owning parser scope',
            'Prepare actual map, appearance, visibility and movement services before original Awake/OnEnable',
            'Original embedded pool scene lookup is scoped to the owning map and restores previous bindings',
            'Map-display, ownership, interaction and NPC marker projections share the original entity/player identity'],
        scope='Offline platform/state bindings for the retained original entity loader, display pool and lifecycle modules. '
            'Historical dependency receipts retain their own source versions; only the listed lookup method bodies are '
            'compared completely against the current source here. Native NPC lifecycle tests supply the map-root presentation '
            'boundary. Formal map-root presentation, story graph entry, remaining NPCs and complete island playthrough remain required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Recorded current NPC platform bindings and exact current lookup compatibility', flush=True)


if __name__ == '__main__': record()
