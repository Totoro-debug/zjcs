"""Pin the original fragment window to its durable local player/window owners."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource


def build():
    source = OfficialSource()
    inputs = source.verify_code_files([
        source.prepared_path / 'official-code/client-source/TreasurePieceDialog.cs'])
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    for relative in (
        'assets/reference/treasure-piece-controls-source-manifest.json',
        'assets/reference/treasure-piece-native-source-manifest.json',
        'assets/reference/treasure-detail-controls-source-manifest.json',
        'assets/reference/treasure-detail-configuration-source-manifest.json',
        'scripts/record_treasure_piece_runtime.py',
        'scripts/test_treasure_detail_native.ps1',
        'scripts/fixtures/treasure_detail_native_validation.cs',
        'scripts/fixtures/treasure_piece_native_validation.cs',
        'scripts/fixtures/treasure_family_native_validation.cs',
        'scripts/fixtures/treasure_collection_native_validation.cs',
    ):
        inputs[relative] = digest(ROOT / relative)
    outputs = {}
    for relative in (
        'Official/TreasurePromoteUI/TreasurePieceDialog.cs',
        'Official/TreasurePromoteUI/Zjcs.Official.TreasurePromoteUI.asmdef',
        'Offline/TreasureUI/OfflineTreasurePieceDialogServices.cs',
        'Offline/TreasureUI/OfflineTreasureDetailConfiguration.cs',
        'Offline/TreasureUI/OfflineTreasureItemDetailBindings.cs',
        'Offline/TreasureUI/OfflineTreasureDetailWindowView.cs',
    ):
        path = ROOT / 'unity/Assets/Game/Runtime' / relative
        for item in (path, Path(str(path) + '.meta')):
            outputs[item.relative_to(ROOT).as_posix()] = digest(item)
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        scope='Original fragment preview, merge/rank/max state selection, live inventory progress, training navigation and native popup lifecycle. Both detail modes bind their actual output-addition definition and common player services before activation. Actual fragment merge uses the existing durable cultivation transaction and successful-close callback; the shared post-activation owner performs next-frame slot setup. Building entry, actual parent/child cultivation windows and full collection/source navigation remain separate integration scopes.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'assets/reference/treasure-piece-runtime-source-manifest.json'
    raw = build()
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('Original fragment runtime provenance changed')
    else:
        path.write_bytes(raw)
    print('TREASURE_PIECE_RUNTIME_SOURCE_VERIFIED')
