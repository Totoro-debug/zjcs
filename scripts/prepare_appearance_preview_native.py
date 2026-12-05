"""Bind the complete original generic appearance preview and its shared rig."""
import argparse
import json
import re
import uuid
from pathlib import Path

from official_apk import ROOT, Apk
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity
from prepare_partner_card_native import guid
from home_native_assets import write_staged_assets
from home_native_prefab import register_script
from prepare_home_appearance_item_native import FOLDER as RECOVERED
from prepare_home_airship_rebate_take import RebateTakeResources
import prepare_home_airship_rebate_confirmation as shared

FOLDER = 'native-appearance-preview'
RESOURCE = 'unity/Assets/Game/Resources/HomeAirship/Rebate'
RECEIPT = ROOT / 'assets/reference/appearance-preview-native-source-manifest.json'


class AppearancePreviewResources(RebateTakeResources):
    output_folder = FOLDER
    extra_text_keys = ()
    def register_scripts(self):
        super().register_scripts()
        for name, path in {
            'PreviewAppearance': 'Official/AppearancePreviewUI/PreviewAppearance.cs',
            'PreviewAppearanceDialog': 'Official/AppearancePreviewUI/PreviewAppearanceDialog.cs',
            'PreviewAnimConfigItem': 'Official/AppearancePreviewUI/PreviewAnimConfigItem.cs',
            'HonorTitleItemProvider': 'Official/TeamUI/HonorTitleItemProvider.cs',
            'OffScreenUISpinePlayer': 'Official/ProfessionUI/OffScreenUISpinePlayer.cs',
            'AppearanceUIPartHandler': 'Official/ProfessionUI/AppearanceUIPartHandler.cs',
            'AppearanceSystem.Runtime.AppearanceSkinClip': 'Official/ProfessionUI/AppearanceSkinClip.cs',
        }.items(): register_script(self, name, ROOT / 'unity/Assets/Game/Runtime' / path)


def stage(work):
    old_open = shared.open_selected_recovery; old_stage = shared.controls.stage
    shared.open_selected_recovery = lambda directory: old_open(directory, recovered_folder=RECOVERED)
    def selected_stage(directory, font_source_bytes=None, **kwargs):
        kwargs.update(names=('PreviewAppearanceDialog',), recovered_folder=RECOVERED)
        return old_stage(directory, font_source_bytes=font_source_bytes, **kwargs)
    shared.controls.stage = selected_stage
    try:
        shared.stage(work, name='PreviewAppearanceDialog', folder_name=FOLDER, resources=AppearancePreviewResources,
            text_asset='appearance-preview-texts.json', native_adaptations=[dict(
                operation='Bind complete original preview fields to the existing formal native player/parts/clip/off-screen components and explicit read-only preview services before activation.',
                retained='Complete original hierarchy, costume and honor branches, original animation configurations, native popup, blur ordering and icon release.')])
    finally:
        shared.controls.stage = old_stage; shared.open_selected_recovery = old_open


def bind_data(work):
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, proofs = {}, {}
    with Apk.current() as apk:
        for kind in ('TbProfessionBaseInfo', 'TbEquipTypeInfo', 'TbGameSettings'):
            name, = [name for name, value in mapping.items() if value == kind]
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            import hashlib
            tables[kind] = constructors.table(raw, kind)
            proofs[name] = dict(source=apk.provenance(obj), sha256=hashlib.sha256(raw).hexdigest(), constructor=kind)
    settings = tables['TbGameSettings']
    data = dict(manifest=source.version,
        Professions=[{key: row[key] for key in ('Profession', 'Rank')} for row in tables['TbProfessionBaseInfo']],
        EquipTypes=[{key: row[key] for key in ('ItemType', 'EquipPos', 'Professions')} for row in tables['TbEquipTypeInfo']],
        ProfessionSkinTypes=settings['ProfessionSkinTypeList'], HonorItemTypes=settings['HonorItemTypes'])
    folder = work / FOLDER; staged = folder / 'staged'; proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    recovery = json.loads((work / RECOVERED / 'PreviewAppearanceDialog.json').read_bytes())
    def token(path): return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + path).hex
    data_path = RESOURCE + '/appearance-preview-data.json'
    script = ROOT / 'unity/Assets/Game/Runtime/Official/AppearancePreviewUI/OfficialAppearancePreviewAssets.cs'
    fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name='OfficialAppearancePreviewAssets', m_EditorClassIdentifier='', manifest=source.version,
        prefab=dict(fileID=recovery['root'], guid=guid(staged / (RESOURCE + '/PreviewAppearanceDialog.prefab.meta')), type=3),
        data=dict(fileID=4900000, guid=token(data_path), type=3),
        texts=dict(fileID=4900000, guid=guid(staged / (RESOURCE + '/appearance-preview-texts.json.meta')), type=3))
    outputs = write_staged_assets([(Path('OfficialAppearancePreviewAssets.asset'), token(RESOURCE + '/OfficialAppearancePreviewAssets.asset'),
                                   {11400000: dict(MonoBehaviour=fields)})], staged / RESOURCE)
    raw_data = {data_path: (json.dumps(data, indent=2) + '\n').encode(), data_path + '.meta': (
        'fileFormatVersion: 2\nguid: ' + token(data_path) + '\nTextScriptImporter:\n  externalObjects: {}\n').encode()}
    for path, raw in raw_data.items(): (staged / path).write_bytes(raw)
    rows = {row['path']: row for row in proof['outputs']}
    for path in [*(RESOURCE + '/' + name for name in outputs), *raw_data]:
        rows[path] = dict(path=path, previous=identity(ROOT / path)['sha256'] if (ROOT / path).is_file() else None,
                          staged=identity(staged / path))
    proof.update(outputs=list(rows.values()), tables=proofs, original_rules=source.verify_code_files([
        code / 'common-source/Common' / (name + '.cs') for name in ('ProfessionBaseInfoParser', 'EquipTypeInfoParser', 'EnumExt', 'ProfessionUtils')]
        + [code / 'client-source/AppearanceSystem.Runtime' / (name + '.cs') for name in ('AppearanceUtils', 'AppearanceAnimUtils', 'AppearanceSkinClip')]
        + [code / 'client-source' / (name + '.cs') for name in ('OffScreenUISpinePlayer', 'AppearanceUIPartHandler', 'HonorTitleItemProvider')]))
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_PREVIEW_DATA_BOUND')


def record(work):
    folder = work / FOLDER
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    result = json.loads((work / 'rebate-appearancepreview-result.json').read_bytes())
    if not result.get('passed'): raise ValueError('Complete the actual native costume preview first')
    tested = json.loads((work / 'rebate-appearancepreview-fixture-inputs.json').read_bytes())['inputs']
    outputs = json.loads((folder / 'installed-outputs.json').read_bytes())
    for path, digest in {**tested, **outputs}.items():
        if identity(ROOT / path)['sha256'] != digest: raise ValueError('The tested preview input/output changed: ' + path)
    for row in proof['outputs']:
        if identity(ROOT / row['staged']['path']) != row['staged']: raise ValueError('The staged preview changed')
    for row in proof['runtime_scripts'].values():
        if identity(ROOT / row['path'])['sha256'] != row['sha256']: raise ValueError('The bound original preview component changed')
    selected = dict(proof['prefabs'][0]['selection'])
    for field in ('output', 'subtree'): selected.pop(field, None)
    sources = [ROOT / 'scripts' / name for name in ('prepare_appearance_preview_native.py',
        'prepare_rebate_appearancepreview_native_validation.py', 'test_rebate_confirmation_native.ps1')]
    sources.append(ROOT / 'scripts/fixtures/rebate_appearancepreview_native_validation.cs')
    result = dict(manifest=proof['manifest'], apk_sha256=proof['apk_sha256'], original_prefab=selected,
        original_code={**proof['confirmation_source'], **proof['original_rules']}, tables=proof['tables'],
        runtime=identity(ROOT / 'assets/reference/appearance-preview-runtime-source-manifest.json'),
        shared_detail=identity(ROOT / 'assets/reference/home-appearance-detail-native-source-manifest.json'),
        shared_icons=identity(ROOT / 'assets/reference/home-appearance-item-native-source-manifest.json'),
        shared_model=identity(ROOT / 'assets/reference/current-weapon-shared-model-source-manifest.json'),
        runtime_scripts=proof['runtime_scripts'], native_dependencies=proof['dependencies'],
        native_inputs=proof['native_inputs'], module_sources={**tested, **{row['path']: row['sha256'] for row in map(identity, sources)}},
        installed_outputs=outputs, language=proof['language'], original_audio=proof['audio'],
        adaptations=proof['native_adaptations'],
        scope='Complete fixed-source generic preview controller and original window; native costume try-on verified in the full independent Unity project. Actual male/female profiles enter from original detail pointers, preview unowned clothes, retain the original first compatible profession and cross-profession weapon reset, render original skeleton/skins, cycle native idle/run clips, open nested original icon details and return through all native layers. Repeated open/close and preparing disposal preserve saved/player appearance and cold ownership. Weapon/honor preview, reward-panel navigation, full take/confirmation, airship entries and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_PREVIEW_SOURCE_RECORDED')


def verify():
    from prepare_appearance_preview_runtime import verify as verify_runtime
    verify_runtime(); proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed-source original costume preview')
    for field in ('original_code', 'module_sources', 'installed_outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest: raise ValueError('Preview source changed: ' + path)
    for field in ('runtime', 'shared_detail', 'shared_icons', 'shared_model'):
        row = proof[field]
        if identity(ROOT / row['path']) != row: raise ValueError('Shared preview source changed: ' + row['path'])
    print('CURRENT_APPEARANCE_PREVIEW_SOURCE_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--bind-data', action='store_true')
    parser.add_argument('--project', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(); raise SystemExit(0)
    if not args.work: parser.error('--work is required')
    work = args.work.resolve()
    if args.install: shared.install(work, folder_name=FOLDER, result_name='rebate-appearancepreview-result.json')
    elif args.record: record(work)
    elif args.project: shared.transfer(work, args.project, folder_name=FOLDER)
    elif args.bind_data: bind_data(work)
    else: stage(work)
