"""Record the verified current Map10 player template selection and unresolved source dependencies."""
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha

OUT = ROOT / 'assets/reference/official-map/current-island-player-prefab-preflight-source-manifest.json'

def main():
    source = OfficialSource()
    if source.version != '911_156995': raise ValueError('Pinned current source required')
    input_paths = [
        'scripts/record_current_island_player_prefab_preflight.py',
        'unity/Assets/Official/World/Map/10/NativeRootCurrent/Resources/Map10/Native/Root/registry.json',
        'unity/Assets/Official/World/Shared/Shared/SharedWorldDataCurrent/Resources/MainlineSharedWorld/10/catalog.json',
    ]
    inputs = {p: sha((ROOT / p).read_bytes()) for p in input_paths if (ROOT / p).is_file()}
    inputs.update(source.verify_code_files([
        source.prepared_path / 'official-code/common-source/Common/WorldMapCharacterComponent.cs',
        source.prepared_path / 'official-code/common-source/Common/WorldMapCharacterComponentInfo.cs']))
    unresolved = [
        dict(type='GameObject', raw='cab-7731b2a9b66dbe5fc2e2561fe527bb52:8071949759606683076', name='22021_slide_playable'),
        dict(type='GameObject', raw='cab-8b3518abd0fd617efe5c66d2ce523d75:-3532280150990133271', name='22021_run_playable'),
        dict(type='GameObject', raw='cab-6142710d85f8164749de4fe9684f471f:-8391106703806836444', name='22021_die_playable'),
        dict(type='GameObject', raw='cab-99aa59c14d3463ab6effd2ac24bb0ce0:-5829543124548232995', name='player_enter_playable'),
    ]
    OUT.write_text(json.dumps(dict(manifest=source.version, mapClassId=10, characterClassId=3001,
        rootClassId=10, sourcePrefab='Assets/Prefabs/EcEntity/Map/MapRoot/MapRoot_10/10.prefab',
        documents=172, recoveredScripts=61, displaySelectors=[], unresolved=unresolved,
        scope='Verified current player template and source dependency boundary. The original 3001 prefab is not installed until the four playable GameObject dependencies are recovered through their own original prefab/resource binding; no replacement or omitted component is introduced.',
        inputs=inputs), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')

if __name__ == '__main__': main()
