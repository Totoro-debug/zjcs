"""Record exact platform bindings for the selected native map-root resources."""
from official_source import current_version
import json
from pathlib import Path

from native_spine_assets import sha
from official_apk import ROOT
from official_source import OfficialSource

RECEIPT = ROOT / 'assets/reference/official-map/current-native-map-root-presentation-source-manifest.json'


def record():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Current original root source required')
    inputs, dependencies = {}, {}
    names = ('current-island-map-root-source-manifest.json', 'current-map-root-views-source-manifest.json',
        'current-map-player-tip-nodes-source-manifest.json', 'current-native-map-npc-presentation-source-manifest.json',
        'current-shared-map-resources-source-manifest.json')
    for name in names:
        path = ROOT / 'assets/reference/official-map' / name; proof = json.loads(path.read_bytes())
        if proof['manifest'] != source.version: raise ValueError('Original root dependency source differs: ' + name)
        dependencies[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        for field in ('inputs', 'outputs'):
            entries = proof.get(field, {})
            if isinstance(entries, list): continue  # These dependencies retain their own source schema.
            for relative, digest in entries.items():
                if isinstance(digest, dict): continue
                if sha((ROOT / relative).read_bytes()) != digest: raise ValueError('Original root dependency changed: ' + relative)
    folder = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMapRootPresentation'
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(folder)+'.meta'), *folder.iterdir()] if p.is_file()}
    consumed = [source.prepared_path / 'official-code/common-source/Common' / (name + '.cs') for name in
        ('GridVisibilityAgentComponent', 'GridVisibilityCompressUtils', 'MapGroundGridBoolData')]
    inputs.update(source.verify_code_files(consumed))
    for relative in ('scripts/record_current_native_map_root.py', 'scripts/prepare_island_map_root_validation.py',
            'scripts/fixtures/native_map_root_lifecycle_validation.cs', 'scripts/fixtures/map_player_tip_node_validation.cs',
            'unity/Assets/Game/Runtime/Offline/World/MapGridVisibility/OfflineMapGridVisibility.cs'):
        inputs[relative] = sha((ROOT / relative).read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, dependencies=dependencies, outputs=outputs,
        scope='Selected original root snapshot deserialization and per-map cloud material ownership; '
              'runtime coverage selects the complete native root plus exclusive NPCs. '
              'Remaining shared entity/player presentations, graph activation, full formal entry and island playthrough are required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': record()
