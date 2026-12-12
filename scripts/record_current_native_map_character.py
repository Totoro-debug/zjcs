"""Record original world-character consumption and platform lifecycle bindings."""
from official_source import current_version
import json
from pathlib import Path
from native_spine_assets import sha
from official_apk import ROOT
from official_source import OfficialSource

RECEIPT = ROOT / 'assets/reference/official-map/current-native-map-character-presentation-source-manifest.json'


def record():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Current original character source required')
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs = source.verify_code_files([common / (name + '.cs') for name in (
        'IMapCharacter', 'WorldMapCharacterComponent', 'WorldMapCharacterComponentInfo',
        'MapCharacterBaseComponent', 'CharacterComponent', 'GridTransformComponent', 'AreaAgentComponent')])
    for relative in ('scripts/record_current_native_map_character.py', 'scripts/prepare_current_map_character_validation.py',
            'scripts/fixtures/native_map_character_validation.cs',
            'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedViews/NativeMap14SharedViewEntity.cs'):
        inputs[relative] = sha((ROOT / relative).read_bytes())
    dependencies = {}
    for name in ('current-map-character-views-source-manifest.json', 'current-map-root-views-source-manifest.json',
                 'current-shared-map-resources-source-manifest.json'):
        path = ROOT / 'assets/reference/official-map' / name
        if json.loads(path.read_bytes())['manifest'] != source.version: raise ValueError('Character source dependency differs: ' + name)
        dependencies[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    folder = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMapCharacterPresentation'
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(folder)+'.meta'), *folder.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, dependencies=dependencies, outputs=outputs,
        scope='Read and event projections over existing original world-map characters, their grids, containers, '
              'identities and original team queries. Required actor UI projection and original entity lookup are explicit. '
              'Validation uses original shared character state and complete view classes with isolated UI/service contracts; '
              'full 3001 prefab/controller resources, native player UI and formal map entry remain required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': record()
