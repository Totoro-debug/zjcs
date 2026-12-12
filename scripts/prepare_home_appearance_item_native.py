"""Recover the fixed-source appearance item icon, detail and try-on windows."""
import argparse
import json
import re
import struct
import uuid
from pathlib import Path

from current_native_ui_recovery import recover_roots
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_apk import Apk
from official_tables import Constructors
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
import prepare_home_airship_rebate_confirmation as shared

FOLDER = 'native-appearance-item-roots'
STAGED = 'native-appearance-item-icon'
RECEIPT = ROOT / 'assets/reference/home-appearance-item-native-source-manifest.json'
ROOTS = {
    'ItemIconAppendAppearance': 'Prefabs/UI/Item/ItemIconAppendAppearance.prefab',
    'AppearanceItemDetailDialog': 'Prefabs/UI/ItemDetail/AppearanceItemDetailDialog.prefab',
    'PreviewAppearanceDialog': 'Prefabs/UI/Pay/AppearanceGift/PreviewAppearanceDialog.prefab',
}


def configuration(work):
    from prepare_home_award_panel_current import voucher_factory
    from prepare_home_rebate_item_details import configuration as rebate_items
    from prepare_current_partner_native import documents
    from prepare_partner_card_native import guid

    source = OfficialSource()
    _, existing, _ = rebate_items()
    factory = voucher_factory()
    native_config = ROOT / factory['config']['path']
    fields = next(iter(documents(native_config.read_text('utf-8-sig')).values()))['MonoBehaviour']
    types = fields['TypeList']
    if isinstance(types, str):
        raw = bytes.fromhex(types)
        types = list(struct.unpack('<' + 'i' * (len(raw) // 4), raw))
    appearance_prefab = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets' / ROOTS['ItemIconAppendAppearance']
    appearance_meta = Path(str(appearance_prefab) + '.meta')
    checkpoint = json.loads((source.prepared_path / 'native-conversion/native-export-source-manifest.json').read_bytes())
    for path in (appearance_prefab, appearance_meta):
        relative = path.relative_to(source.prepared_path / 'native-conversion/native-export').as_posix()
        record, = [row for row in checkpoint['outputs'] if row['path'] == relative]
        if identity(path)['sha256'] != record['sha256']:
            raise ValueError('The original appearance icon export changed')
    selected_guid = guid(appearance_meta)
    selected_ids = {row['ClassId'] for row in existing['append_appearances']}
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    rows, proofs = {}, {}
    with Apk.current() as apk:
        for name in ('item', 'item_time_limit', 'game_settings'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            rows[name] = constructors.table(raw, mapping[name])
            import hashlib
            proofs[name] = dict(source=apk.provenance(obj), sha256=hashlib.sha256(raw).hexdigest(), constructor=mapping[name])
    items = [row for row in rows['item'] if row['ClassId'] in selected_ids]
    if {row['ClassId'] for row in items} != selected_ids:
        raise ValueError('Recover every selected original appearance item')
    for row in items:
        if row['ClassId'] in (fields['IdList'] or []):
            target = fields['IdPrefabList'][(fields['IdList'] or []).index(row['ClassId'])]
        elif row['ItemType'] in types:
            target = fields['PrefabList'][types.index(row['ItemType'])]
        else:
            target = fields['DefPrefab']
        if target['guid'] != selected_guid:
            raise ValueError('Review the changed original appearance icon selection')
    settings = rows['game_settings']
    flags = {str(row['ClassId']): dict(
        IsEquip=row['ItemType'] in settings['EquipTypes'],
        IsSkill=row['ItemType'] in settings['SkillTypes'],
        IsSkillPiece=row['ItemType'] in settings['SkillPieceTypes']) for row in items}
    if any(row['ItemType'] not in settings['AppearanceTypes'] for row in items):
        raise ValueError('Review the original appearance item classification')
    data = dict(manifest=source.version, Items=items, AppendAppearances=existing['append_appearances'], ItemFlags=flags,
                ItemTimeLimits=[row for row in rows['item_time_limit'] if row['ClassId'] in selected_ids],
                Factory=dict(IdList=fields['IdList'] or [], IdPrefabList=fields['IdPrefabList'],
                             TypeList=types, PrefabList=fields['PrefabList'], DefPrefab=fields['DefPrefab'],
                             SelectedPrefabGuid=selected_guid))
    folder = work.resolve() / 'native-appearance-item-data'
    folder.mkdir(exist_ok=True)
    (folder / 'appearance-item-data.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    originals = source.verify_code_files([source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        for name in ('ItemInfo', 'AppendAppearanceInfo', 'ItemTimeLimitInfo', 'ItemPartInfo')])
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                 tables=proofs, original_code=originals, prior_item_projection=existing,
                 factory=factory, appearance_prefab=identity(appearance_prefab), appearance_metadata=identity(appearance_meta),
                 output=identity(folder / 'appearance-item-data.json'), generator=identity(Path(__file__)))
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_ITEM_DATA_PREPARED:', len(items), 'items;', len(data['ItemTimeLimits']), 'time limits')
    return data, proof


def bind_icon_data(work):
    from prepare_home_appearance_item_runtime import verify as verify_runtime
    from prepare_partner_card_native import guid
    verify_runtime()
    work = work.resolve()
    folder = work / STAGED
    source_path = work / 'native-appearance-item-data/source-manifest.json'
    source = json.loads(source_path.read_bytes())
    data_path = work / 'native-appearance-item-data/appearance-item-data.json'
    if identity(data_path) != source['output'] or identity(Path(__file__)) != source['generator']:
        raise ValueError('Prepare the current original appearance item data first')
    proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    resource = 'unity/Assets/Game/Resources/HomeAirship/Rebate/'
    staged = folder / 'staged'
    icon = json.loads((work / FOLDER / 'ItemIconAppendAppearance.json').read_bytes())
    root, = [int(key) for key, row in icon['documents'].items()
             if row.get('GameObject', {}).get('m_Name') == 'ItemIconAppendAppearance']
    script = ROOT / 'unity/Assets/Game/Runtime/Official/ItemAppearanceUI/OfficialHomeAppearanceItemAssets.cs.meta'
    icon_meta = staged / (resource + 'ItemIconAppendAppearance.prefab.meta')
    texts_meta = staged / (resource + 'appearance-item-icon-texts.json.meta')

    def meta(path, importer):
        return ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + path).hex
                + '\n' + importer + ':\n  externalObjects: {}\n').encode()

    data_relative = resource + 'appearance-item-data.json'
    data_guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + data_relative).hex
    sounds = '\n'.join('  - eventId: ' + str(row['event']['id']) + '\n    clip: {fileID: 8300000, guid: '
                       + row['pointer']['guid'] + ', type: 3}' for row in proof['audio'].values())
    asset = '''%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: 0}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 11500000, guid: SCRIPT, type: 3}
  m_Name: OfficialHomeAppearanceItemAssets
  m_EditorClassIdentifier:
  manifest: SOURCE_MANIFEST
  iconPrefab: {fileID: ROOT, guid: ICON, type: 3}
  data: {fileID: 4900000, guid: DATA, type: 3}
  texts: {fileID: 4900000, guid: TEXTS, type: 3}
  sounds:
SOUNDS
'''.replace('SOURCE_MANIFEST', proof['manifest']).replace('SCRIPT', guid(script)).replace('ROOT', str(root)).replace('ICON', guid(icon_meta)).replace('DATA', data_guid).replace('TEXTS', guid(texts_meta)).replace('SOUNDS', sounds)
    asset_relative = resource + 'OfficialHomeAppearanceItemAssets.asset'
    outputs = {data_relative: data_path.read_bytes(), data_relative + '.meta': meta(data_relative, 'TextScriptImporter'),
               asset_relative: asset.encode(), asset_relative + '.meta': meta(asset_relative, 'NativeFormatImporter')}
    rows = {row['path']: row for row in proof['outputs']}
    for relative, raw in outputs.items():
        target = staged / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        previous = identity(ROOT / relative)['sha256'] if (ROOT / relative).is_file() else None
        rows[relative] = dict(path=relative, previous=previous, staged=identity(target))
    proof['outputs'] = list(rows.values())
    proof['appearance_data_source'] = identity(source_path)
    proof['appearance_runtime'] = identity(ROOT / 'assets/reference/home-appearance-item-runtime-source-manifest.json')
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_ICON_DATA_BOUND')


def shared_quality():
    """Prove the retained formal quality config/atlas still equals this source."""
    import hashlib
    reference = ROOT / 'assets/reference/home-award-queue-native-source-manifest.json'
    prior = json.loads(reference.read_bytes())
    selected = [(key, row) for key, row in prior['objects'].items()
                if row.get('type') == 'ItemIconConfig' or 'Quality' in str(row.get('output', ''))]
    if len(selected) != 9:
        raise ValueError('Resolve the shared quality config and all eight original frames')
    objects = []
    with Apk.current() as apk:
        for key, row in selected:
            original, = [obj for obj in apk.objects(row['source']['bundle'])
                         if str(obj.path_id) == str(row['source']['path_id'])]
            current = apk.provenance(original)
            old_hash = row['source'].get('bundle_sha256') or row['source'].get('raw_sha256')
            current_hash = current.get('bundle_sha256') or current.get('raw_sha256')
            if old_hash != current_hash or hashlib.sha256(original.get_raw_data()).hexdigest() != row['original_sha256']:
                raise ValueError('Restore the changed fixed-source quality resource: ' + row['output'])
            objects.append(dict(original=key, original_sha256=row['original_sha256'], source=current))
    candidates = dict(prior['installed_output_sha256'])
    candidates.update({row['path']: row['sha256'] for row in prior['reused']})
    current_projection = ROOT / 'assets/reference/current-partner-panel-images-source-manifest.json'
    projected = json.loads(current_projection.read_bytes())
    source = OfficialSource()
    if projected['manifest'] != source.version or projected['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed-source formal sprite projection')
    projected_sprites = {row['path']: row for row in projected['sprites']}
    projections = []
    selected_paths = [path for path in candidates if '/ItemQuality/' in path
                      or path.endswith('/AwardQueue/Graph/7b3685fcefab0daa.asset')]
    inputs = {}
    texture_guids = set()
    for path in selected_paths:
        actual = identity(ROOT / path)['sha256']
        if actual != candidates[path]:
            # Formal shared sprites may already have the fixed-source packed
            # atlas geometry restored. Require that exact verified projection,
            # preserving its corrected rect, offsets, vertices and UVs.
            row = projected_sprites.get(path)
            original_key, original_row = next(((key, value) for key, value in selected
                if path.endswith('/' + value['output'])), (None, None))
            if row is None or row['sha256'] != actual or original_row is None or row['identity'].lower() != original_key.lower() \
                    or row['object_sha256'] != original_row['original_sha256'] \
                    or identity(ROOT / (path + '.meta'))['sha256'] != row['meta_sha256']:
                raise ValueError('The retained original quality resource changed: ' + path)
            projections.append(dict(path=path, original=original_key, current=identity(ROOT / path)))
        inputs[path] = actual
        metadata = ROOT / (path + '.meta')
        if metadata.is_file():
            inputs[metadata.relative_to(ROOT).as_posix()] = identity(metadata)['sha256']
        if path.endswith('.asset') and '/ItemQuality/' in path:
            # Texture payloads may have been shared with a previous formal UI.
            text = (ROOT / path).read_text('utf-8-sig')
            texture_guids.update(re.findall(r'guid: ([0-9a-f]{32})', text))
    for row in prior['shared_textures']:
        canonical = row['canonical']
        if canonical['guid'] not in texture_guids:
            continue
        if identity(ROOT / canonical['path'])['sha256'] != canonical['sha256']:
            raise ValueError('The original shared quality texture changed')
        inputs[canonical['path']] = canonical['sha256']
    if not inputs or len(selected_paths) < 9:
        raise ValueError('Record every retained quality resource binding')
    return dict(reference=identity(reference), current_objects=objects, runtime_inputs=inputs,
                formal_projection=identity(current_projection), projected_sprites=projections)


def record(work):
    from prepare_home_appearance_item_runtime import verify as verify_runtime
    verify_runtime()
    work = work.resolve()
    result = json.loads((work / 'rebate-appearance-result.json').read_bytes())
    if not result.get('passed'):
        raise ValueError('Complete the actual native appearance icon exercise first')
    tested = json.loads((work / 'rebate-appearance-fixture-inputs.json').read_bytes())
    for path, digest in tested['inputs'].items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The tested native appearance source changed: ' + path)
    folder = work / STAGED
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    installed = json.loads((folder / 'installed-outputs.json').read_bytes())
    for path, digest in installed.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The installed original appearance asset changed: ' + path)
    for row in proof['runtime_scripts'].values():
        if identity(ROOT / row['path'])['sha256'] != row['sha256'] or identity(ROOT / (row['path'] + '.meta'))['sha256'] != row['meta_sha256']:
            raise ValueError('The selected appearance component changed: ' + row['path'])
    data_proof = json.loads((work / 'native-appearance-item-data/source-manifest.json').read_bytes())
    source = OfficialSource()
    if identity(Path(__file__)) != data_proof['generator']:
        raise ValueError('Refresh the exact original appearance data projection')
    data_path = 'unity/Assets/Game/Resources/HomeAirship/Rebate/appearance-item-data.json'
    if identity(ROOT / data_path)['sha256'] != data_proof['output']['sha256']:
        raise ValueError('The installed appearance metadata differs from the source projection')
    module_sources = dict(tested['inputs'])
    for path in (Path(__file__), ROOT / 'scripts/prepare_home_appearance_item_runtime.py',
                 ROOT / 'scripts/prepare_rebate_appearance_native_validation.py',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconConfig.cs'):
        row = identity(path); module_sources[row['path']] = row['sha256']
    selections = []
    for row in proof['prefabs']:
        selection = dict(row['selection'])
        for key in ('output', 'subtree'):
            selection.pop(key, None)
        selections.append(selection)
    configuration = {key: data_proof[key] for key in ('tables', 'original_code', 'factory', 'appearance_prefab', 'appearance_metadata')}
    configuration['payload'] = identity(ROOT / data_path)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                  original_prefabs=selections, native_dependencies=proof['dependencies'],
                  runtime=identity(ROOT / 'assets/reference/home-appearance-item-runtime-source-manifest.json'),
                  original_code=data_proof['original_code'], module_sources=module_sources,
                  configuration=configuration, installed_outputs=installed,
                  shared_quality=shared_quality(),
                  shared_awards=identity(ROOT / 'assets/reference/home-award-panel-current-source-manifest.json'),
                  shared_item_details=identity(ROOT / 'assets/reference/home-rebate-item-details-source-manifest.json'),
                  language=proof['language'], original_audio=proof['audio'], adaptations=proof['native_adaptations'],
                  scope='Fixed-source complete original appearance icon, catalog/factory, local clock and real audio bindings. Independent complete Unity source project checks both original costume rewards in real male/female profiles, native reward rendering and hit targets, exact metadata, permanent-item/time-format branches, selected/sex flags, clear/reinitialization, real sound playback, difference-only subsequent rewards, unchanged saves and cold ownership. Specialized appearance details/try-on, full take/confirmation integration, airship entries and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_ICON_SOURCE_RECORDED')


def verify():
    from prepare_home_appearance_item_runtime import verify as verify_runtime
    verify_runtime()
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed original appearance item source')
    for field in ('original_code', 'module_sources', 'installed_outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('The original appearance icon source changed: ' + path)
    for field in ('runtime', 'shared_awards', 'shared_item_details'):
        row = proof[field]
        if identity(ROOT / row['path']) != row:
            raise ValueError('The original appearance shared source changed: ' + row['path'])
    for path, digest in proof['shared_quality']['runtime_inputs'].items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The original shared quality binding changed: ' + path)
    if identity(ROOT / proof['shared_quality']['reference']['path']) != proof['shared_quality']['reference']:
        raise ValueError('The original shared quality receipt changed')
    if identity(ROOT / proof['shared_quality']['formal_projection']['path']) != proof['shared_quality']['formal_projection']:
        raise ValueError('The fixed-source formal sprite projection changed')
    for row in (proof['configuration']['factory']['config'], proof['configuration']['appearance_prefab'], proof['configuration']['appearance_metadata']):
        if identity(ROOT / row['path']) != row:
            raise ValueError('The original appearance factory export changed')
    print('CURRENT_APPEARANCE_ICON_SOURCE_VERIFIED')


class AppearanceIconResources(shared.RebateConfirmationResources):
    output_folder = STAGED
    extra_text_keys = ('time_day', 'time_hour', 'ui_ItemIcon_count_key')

    def register_scripts(self):
        super().register_scripts()
        for name, path in {
            'ItemIconAppendAppearance': 'ItemAppearanceUI/ItemIconAppendAppearance.cs',
            'ItemIconAttachment': 'ProfessionUI/ItemIconAttachment.cs',
            'ItemProgress': 'WorldUI/WorldItemProgress.cs',
            'UIClickSound': 'ProfessionUI/UIClickSound.cs',
        }.items():
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official' / path)

    def prepare_documents(self, docs, data):
        super().prepare_documents(docs, data)
        for row in data['scripts']:
            if row['type'] == 'UIClickSound':
                original = self.original(row['original'])
                # OfficialWwiseEvent retains the original serialized event ID;
                # restore its real clip for the actual icon/sound owner.
                self.sound(self.recovery.fields(original)['AkEvent'], original)


def stage_icon(work):
    work = work.resolve()
    old_open = shared.open_selected_recovery
    old_stage = shared.controls.stage
    shared.open_selected_recovery = lambda directory: old_open(directory, recovered_folder=FOLDER)

    def selected_stage(directory, font_source_bytes=None, **kwargs):
        kwargs['names'] = ('ItemIconAppendAppearance',)
        kwargs['recovered_folder'] = FOLDER
        return old_stage(directory, font_source_bytes=font_source_bytes, **kwargs)

    shared.controls.stage = selected_stage
    try:
        shared.stage(work, name='ItemIconAppendAppearance', folder_name=STAGED,
                     resources=AppearanceIconResources, text_asset='appearance-item-icon-texts.json',
                     native_adaptations=[dict(
                         operation='Bind the original appearance icon to explicit item records and the actual local clock before activation.',
                         retained='Complete original hierarchy, selected/sex-limit objects, icon and count bindings, timing, clear state and original click event.')])
    finally:
        shared.controls.stage = old_stage
        shared.open_selected_recovery = old_open
    path = work / STAGED / 'source-manifest.json'
    proof = json.loads(path.read_bytes())
    proof['appearance_runtime'] = identity(ROOT / 'assets/reference/home-appearance-item-runtime-source-manifest.json')
    path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


def recover(work):
    source = OfficialSource()
    assets = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    roots = []
    for name, path in ROOTS.items():
        asset, = [row for row in assets if row['path'] == 'Assets/' + path]
        roots.append((name, asset['bundle'], path))
    code = source.prepared_path / 'official-code'
    names = ('ItemIconAppendAppearance', 'AppearanceItemDetailDialog', 'ItemDetailDialogSexGo',
             'PreviewAppearanceDialog', 'PreviewAppearance', 'HonorTitleItemProvider',
             'FashionExpUtil', 'ActivityAppearanceGiftInfoParser', 'AppendAppearanceInfoParser',
             'AppendAppearanceInfo', 'ItemIconManager', 'IconConfigPool', 'ItemDetailDialogFactory')
    originals = []
    for name in names:
        candidates = [directory / (name + '.cs') for directory in
                      (code / 'client-source', code / 'common-source/Common')]
        found = [path for path in candidates if path.is_file()]
        if len(found) != 1:
            raise ValueError('Locate the fixed original appearance item dependency: ' + name)
        originals.extend(found)
    return recover_roots(work.resolve(), roots, folder_name=FOLDER,
                         generator=Path(__file__), code_paths=originals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--stage-icon', action='store_true')
    parser.add_argument('--configuration', action='store_true')
    parser.add_argument('--bind-icon-data', action='store_true')
    parser.add_argument('--project', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.work is None:
        parser.error('--work is required')
    elif args.install:
        shared.install(args.work, folder_name=STAGED, result_name='rebate-appearance-result.json')
    elif args.record:
        record(args.work)
    elif args.configuration:
        configuration(args.work)
    elif args.bind_icon_data:
        bind_icon_data(args.work)
    elif args.stage_icon:
        stage_icon(args.work)
    elif args.project:
        shared.transfer(args.work, args.project, folder_name=STAGED)
    else:
        recover(args.work)
