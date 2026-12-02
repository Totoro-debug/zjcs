"""Pin native treasure parent/child navigation and complete popup lifetime ownership."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource


def build():
    source = OfficialSource()
    inputs = source.verify_code_files([
        source.prepared_path / 'official-code/client-source' / (name + '.cs')
        for name in ('TreasureDetailDialog', 'TreasurePieceDialog', 'TreasurePromotePanel')])
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    for relative in (
        'assets/reference/treasure-piece-runtime-source-manifest.json',
        'assets/reference/treasure-promote-controls-source-manifest.json',
        'assets/reference/treasure-promote-native-source-manifest.json',
        'scripts/record_treasure_family_runtime.py',
        'scripts/test_treasure_detail_native.ps1',
        'scripts/fixtures/treasure_detail_native_validation.cs',
        'scripts/fixtures/treasure_family_native_validation.cs',
        'scripts/fixtures/treasure_collection_native_validation.cs',
    ):
        inputs[relative] = sha(ROOT / relative)
    outputs = {}
    for relative in (
        'Offline/TreasureUI/OfflineTreasureWindowGroup.cs',
        'Offline/TreasureUI/OfflineTreasureDetailWindowView.cs',
        'Offline/TreasureUI/OfflineTreasurePromoteWindowView.cs',
        'Offline/ProfessionUI/OfflineSceneItemIconContext.cs',
        'Offline/Progression/OfflineTreasureTipService.cs',
    ):
        path = ROOT / 'unity/Assets/Game/Runtime' / relative
        for item in (path, Path(str(path) + '.meta')):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        scope='Original detail training closes its parent after the actual child Init; original fragment training retains its parent. The shared scene owner tracks each complete view release, including nested awakening-material windows, and closes only its own family. Catalog/player/popup binding is composed through the common native ItemIcon context. The main workbench entry and gameplay task-counter producers remain separate integration scopes.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'assets/reference/treasure-family-runtime-source-manifest.json'
    raw = build()
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('Native treasure window family provenance changed')
    else:
        path.write_bytes(raw)
    print('TREASURE_FAMILY_RUNTIME_SOURCE_VERIFIED')
