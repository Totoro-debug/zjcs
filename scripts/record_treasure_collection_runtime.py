"""Pin complete native collection/gift window integration and shared reward pools."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from official_apk import Apk
from official_tables import Constructors


def build():
    source = OfficialSource()
    inputs = source.verify_code_files([
        source.prepared_path / 'official-code/client-source' / (name + '.cs')
        for name in ('TreasurePanel', 'TreasurePanelTreasureContent', 'AchievementPanelWithTypes', 'AchievementPanelItem', 'AchievementRedDotItem', 'AchievementContentBase', 'AchievementContentHandler')])
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    constructors = Constructors(source.prepared_path / 'official-code')
    tables, values = {}, {}
    apk = Apk(source.version, reuse_current_cache=True)
    try:
        for name, kind in (('achievement', 'TbAchievementRawInfo'), ('achievement_group', 'TbAchievementGroupInfo'), ('game_settings', 'TbGameSettings')):
            obj = apk.asset('defaultpackage_assets_config_luban.bundle', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            values[name] = constructors.table(raw, kind)
            tables[name] = dict(source=apk.provenance(obj), payload_sha256=hashlib.sha256(raw).hexdigest())
    finally:
        apk.close()
    grouped = []
    for group in values['achievement_group']:
        if group['AchievementGroupId'] > 0:
            grouped.append(group['AchievementGroupId'])
        else:
            grouped.extend(sorted({row['Group'] for row in values['achievement'] if row['AchievementType'] == group['AchievementGroupType']}))
    settings = values['game_settings']
    if isinstance(settings, list):
        if len(settings) != 1:
            raise ValueError('Original game settings must be unique')
        settings = settings[0]
    hints = ROOT / 'unity/Assets/Game/Resources/Home/pet-achievement-hints.json'
    actual = json.loads(hints.read_bytes())
    if actual['groupedAchievementIds'] != grouped or actual['showAllTypes'] != settings['AchievementTypeListForShowAllInfosInSameType']:
        raise ValueError('Shared original achievement indicator configuration differs from fixed source')
    consumed = []
    for name, text in constructors.sources.items():
        if not text:
            continue
        path = constructors.source_root / (name + '.cs')
        if not path.is_file():
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        consumed.append(path)
    inputs.update(source.verify_code_files(consumed))
    inputs[hints.relative_to(ROOT).as_posix()] = sha(hints)
    for relative in (
        'assets/reference/treasure-window-source-manifest.json',
        'assets/reference/treasure-window-native-source-manifest.json',
        'assets/reference/treasure-gift-panel-source-manifest.json',
        'assets/reference/home-treasure-runtime-assets-source-manifest.json',
        'scripts/record_treasure_collection_runtime.py',
        'scripts/repair_treasure_window_graph_guids.py',
        'scripts/home_native_furniture_builder.py',
        'scripts/prepare_partner_card_native.py',
        'scripts/prepare_treasure_window_native.py',
        'scripts/test_treasure_detail_native.ps1',
        'scripts/fixtures/treasure_detail_native_validation.cs',
        'scripts/fixtures/treasure_collection_native_validation.cs',
    ):
        inputs[relative] = sha(ROOT / relative)
    outputs = {}
    for relative in (
        'Offline/HomeTaskUI/OfflineHomeAchievementRewardIcons.cs',
        'Offline/TreasureUI/OfflineTreasureAchievementTipServices.cs',
        'Offline/TreasureUI/OfflineTreasurePanelAttachments.cs',
        'Offline/TreasureUI/OfflineTreasureIconBinding.cs',
        'Offline/TreasureUI/OfflineTreasurePanelBinding.cs',
        'Offline/TreasureUI/OfflineTreasureWindowView.cs',
        'Presentation/Home/OfflineHomeTreasureAssets.cs',
    ):
        path = ROOT / 'unity/Assets/Game/Runtime' / relative
        for item in (path, Path(str(path) + '.meta')):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    assembly = ROOT / 'unity/Assets/Game/Runtime/Offline/TreasureUI/Zjcs.Offline.TreasureUI.asmdef'
    outputs[assembly.relative_to(ROOT).as_posix()] = sha(assembly)
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, shared_indicator_tables=tables,
        scope='The full original collection window uses its authored hierarchy, native collection and gift tabs, shared saved cultivation/slot services and durable original gift claims. Reward icons reuse the current city task native item pools with the fixed-source gift catalog and decoded original audio. The building entry, collection item/source navigation and gameplay task-counter producers remain separate integration scopes.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'assets/reference/treasure-collection-runtime-source-manifest.json'
    raw = build()
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError('Native treasure collection provenance changed')
    else:
        path.write_bytes(raw)
    print('TREASURE_COLLECTION_RUNTIME_SOURCE_VERIFIED')
