"""Bind the original empty equipment slot to the existing current native icon."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, identity, pointer
from prepare_story_ui_registrations import write

OUTPUT = ROOT / 'unity/Assets/Game/Resources/Character/initial-equipment-icons.json'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-equipment-icons-source-manifest.json'
SHARED = ROOT / 'assets/reference/dungeon-ui/current-selection-library-source-manifest.json'
PREFAB = ROOT / 'unity/Assets/Game/Resources/NpcAdventure/UI/ItemIconEmpty.prefab'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    shared = json.loads(SHARED.read_bytes())
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_scriptableconfig_modules_itemicon.bundle')
    apk = recovery.apk
    if shared['manifest'] != apk.version or shared['apk_sha256'] != apk.source.apk_sha256:
        raise ValueError('Reuse the selected current native icon library')
    assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    asset, = [row for row in assets if row['path'].endswith('/ItemIconManagerConfig.asset')]
    config = apk.asset(asset['bundle'], asset['path'])
    fields = recovery.fields(config)
    if len(fields['TypeList']) != len(fields['PrefabList']) or fields['TypeList'].count(0) != 1:
        raise ValueError('Review the original empty-item icon selection')
    index = fields['TypeList'].index(0)
    prefab = pointer(fields['PrefabList'][index], config)
    selected, = [row for row in shared['native_icons'] if row['name'] == 'ItemIconEmpty']
    if selected['selection']['originalRoot'] != identity(prefab):
        raise ValueError('The equipment manager and shared empty icon refer to different original objects')
    installed = {row['path']: row['sha256'] for row in shared['installed_outputs']}
    for path in (PREFAB, Path(str(PREFAB) + '.meta')):
        if sha(path) != installed[path.relative_to(ROOT).as_posix()]:
            raise ValueError('Preserve the verified shared native icon: ' + str(path))
    sources = apk.source.verify_code_files([apk.source.prepared_path / 'official-code/client-source' / name
        for name in ('CharacterPanelEquipItem.cs', 'ItemIconManager.cs', 'IconConfigPool.cs', 'ItemIconEmpty.cs')])
    for path in (Path(__file__).resolve(), SHARED, PREFAB, Path(str(PREFAB) + '.meta')):
        sources[path.relative_to(ROOT).as_posix()] = sha(path)
    raw = (json.dumps(dict(Manifest=apk.version, Empty='NpcAdventure/UI/ItemIconEmpty'), indent=2) + '\n').encode()
    write(OUTPUT, raw)
    RECEIPT.write_text(json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
        inputs=sources, manager=dict(asset=asset, source=apk.provenance(config),
            object_sha256=hashlib.sha256(config.get_raw_data()).hexdigest(), type_index=index, item_type=0),
        empty_icon=dict(source=apk.provenance(prefab), identity=identity(prefab),
            shared_selection=selected['selection'], resource='NpcAdventure/UI/ItemIconEmpty'),
        outputs={path.relative_to(ROOT).as_posix(): sha(path) for path in (OUTPUT, Path(str(OUTPUT) + '.meta'))}),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Bound the original equipment-manager empty slot to its shared native prefab', flush=True)


if __name__ == '__main__':
    prepare()
