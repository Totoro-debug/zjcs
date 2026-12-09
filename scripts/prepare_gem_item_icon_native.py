"""Stage the selected original gem item icon using the shared native UI binder."""
import argparse
import hashlib
import json
import subprocess
import uuid
from pathlib import Path

from official_source import OfficialSource, ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_equipment_icons_native import EquipmentIconResources
from prepare_current_battle_hud import identity, work_directory
from home_native_prefab import register_script
import prepare_current_dungeon_controls as controls

FOLDER = 'gem-item-icon'
RECEIPT = ROOT / 'assets/reference/gem-item-icon-native-source-manifest.json'


class GemIconResources(EquipmentIconResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'ItemIconGem', ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconGem.cs')

    def asset_guid(self, source_guid):
        return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-item-icon:' + source_guid).hex

    def new_prefab_metadata(self, name, data):
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-item-icon:prefab:' + name).hex
        return ('fileFormatVersion: 2\nguid: ' + token + '\nPrefabImporter:\n  externalObjects: {}\n').encode()


def stage(work):
    work = work_directory(work)
    source = OfficialSource()
    recovery = PartnerNativeRecovery()
    assets = read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage', recovery.apk.archive))
    asset, = [row for row in assets if row['path'].endswith('/ItemIconGem.prefab')]
    recovered = work / 'gem-item-icon-original'
    recovery.recover('ItemIconGem', recovered, bundle=asset['bundle'], native_relative=asset['path'].removeprefix('Assets/'))
    recovery.finalize()
    recovery.proof['apk_sha256'] = source.apk_sha256
    (recovered / 'source-manifest.json').write_text(json.dumps(recovery.proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    receipt = json.loads((ROOT / 'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    font_row, = [row for row in receipt['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    font = ROOT / font_row['path']
    raw = font.read_bytes()
    if hashlib.sha256(raw).hexdigest() != font_row['sha256']:
        git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
        token = font_row['sha256']
        raw = (git_dir / 'lfs/objects' / token[:2] / token[2:4] / token).read_bytes()
    if hashlib.sha256(raw).hexdigest() != font_row['sha256']:
        raise ValueError('Verified shared language font bytes are unavailable')
    previous = controls.open_current_recovery
    controls.open_current_recovery = lambda _: (recovery, recovery.proof)
    try:
        controls.stage(work, names=('ItemIconGem',), folder_name=FOLDER, resources=GemIconResources,
            recovered_folder='gem-item-icon-original', resource_folder='Home/Gem',
            dependency_root='unity/Assets/Official/Home/GemIcon', font_source_bytes=raw)
    finally:
        controls.open_current_recovery = previous
    stage_images(work)


def stage_images(work):
    from official_apk import Apk
    from prepare_current_creation_ui_sprites import CurrentUiSprites
    from prepare_current_dungeon_window import native_bytes
    from prepare_partner_card_native import guid
    from prepare_map16_story_source import decode_localization
    proof_path = work / FOLDER / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    table_path = ROOT / '.tools/source-packages/current/official-data/tables.json'
    table_proof = ROOT / 'assets/reference/official-map/current-resource-preparation-source-manifest.json'
    raw = table_path.read_bytes()
    verified = json.loads(table_proof.read_bytes())
    if verified['manifest'] != proof['manifest'] or verified['table_payload']['sha256'] != hashlib.sha256(raw).hexdigest():
        raise ValueError('Use the verified selected gem item tables')
    tables = json.loads(raw)
    ids = {row['ClassId'] for row in tables['gem']}
    items = [row for row in tables['item'] if row['ClassId'] in ids]
    if len(items) != len(ids) or any(row['IconEffect'] for row in items):
        raise ValueError('Resolve complete original gem item metadata/effects')
    aliases = sorted({row['RawIcon'] for row in items} | {
        'UI/Common/Summary_Atlas/Img_Equiptype_' + name for name in ('Weapon', 'Helmet', 'Clothes', 'Boot', 'SecondWeapon')})
    with Apk.current() as apk:
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        converter = CurrentUiSprites(apk, work / 'native-images')
        bindings = []
        for alias in aliases:
            entry, = [row for row in assets if row['path'] == 'Assets/Image/' + alias + '.png']
            obj, = [pointer.deref() for path, pointer in apk.container(entry['bundle'])
                    if path.casefold() == entry['path'].casefold() and pointer.deref().type.name == 'Sprite']
            native = converter.sprite(obj)
            bindings.append(dict(Path=entry['path'].removesuffix('.png'), AssetGuid=entry['guid'],
                Asset=dict(fileID=21300000, guid=native['guid'], type=2)))
        keys = {'GemItem.Rank'} | {'item_' + str(row['ClassId']) + '_name' for row in items}
        texts, language_inputs = decode_localization(apk, keys, keys)
    def write(relative, raw):
        target = ROOT / relative
        staged = work / FOLDER / 'staged' / relative
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        proof['outputs'].append(dict(path=relative, staged=identity(staged), previous=identity(target) if target.is_file() else None))
    converted = [*converter.textures.values(), *converter.sprites.values()]
    scoped = {row['guid']: uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-icon-image:' + row['guid']).hex for row in converted}
    for binding in bindings:
        binding['Asset']['guid'] = scoped[binding['Asset']['guid']]
    for native in converted:
        source = ROOT / native['path']
        kind = 'Textures' if native['file_id'] == 2800000 else 'Sprites'
        target = 'unity/Assets/Official/Home/GemIcon/Images/' + kind + '/' + source.name
        for suffix in ('', '.meta'):
            raw = Path(str(source) + suffix).read_bytes()
            for old, new in scoped.items():
                raw = raw.replace(('guid: ' + old).encode(), ('guid: ' + new).encode())
            write(target + suffix, raw)
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
    header = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name='Original gem icon images', m_EditorClassIdentifier='', Entries=bindings)
    target = 'unity/Assets/Game/Resources/Home/Gem/Images.asset'
    write(target, native_bytes({11400000: dict(MonoBehaviour=header)}))
    write(target + '.meta', ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-icon-images').hex + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    target = 'unity/Assets/Game/Resources/Home/Gem/icon-data.json'
    write(target, (json.dumps(dict(manifest=proof['manifest'], items=items, texts=[dict(key=k, text=v) for k, v in texts.items()]), ensure_ascii=False) + '\n').encode())
    write(target + '.meta', ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-icon-data').hex + '\nTextScriptImporter:\n  externalObjects: {}\n').encode())
    proof['gem_images'] = dict(table=identity(table_path), table_receipt=identity(table_proof), language_inputs=language_inputs,
        sprites=list(converter.sprites.values()), textures=list(converter.textures.values()), bindings=bindings)
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')


def install(work, validation):
    work = work_directory(work)
    if validation is None:
        raise ValueError('Provide the completed native Unity verification before installation')
    validation = work_directory(validation)
    result = json.loads((validation / 'result.json').read_bytes())
    validated = json.loads((validation / 'source-inputs.json').read_text('utf-8-sig'))
    if not result['passed']:
        raise ValueError('Original gem icon runtime verification has not passed')
    proof = json.loads((work / FOLDER / 'source-manifest.json').read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use the selected original gem icon source')
    for row in [*proof['runtime_scripts'].values(), *proof['images'], proof['language_font']]:
        if identity(ROOT / row['path'])['sha256'] != row['sha256']:
            if row != proof['language_font']:
                raise ValueError('Original gem icon input changed: ' + row['path'])
            # Native text effects may change the shared live material. Verify
            # every font/atlas field against the retained source, as staging does.
            from prepare_current_partner_native import documents
            git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
            token = row['sha256']
            original = (git_dir / 'lfs/objects' / token[:2] / token[2:4] / token).read_bytes()
            if hashlib.sha256(original).hexdigest() != token:
                raise ValueError('Verified gem font source bytes differ')
            canonical = documents(original.decode('utf-8-sig'))
            live = documents((ROOT / row['path']).read_text('utf-8-sig'))
            if ({k:v for k,v in canonical.items() if 'Material' not in v}
                    != {k:v for k,v in live.items() if 'Material' not in v}):
                raise ValueError('The live font or atlas differs from the verified gem dependency')
        if row.get('meta_sha256') and identity(ROOT / (row['path'] + '.meta'))['sha256'] != row['meta_sha256']:
            raise ValueError('Original gem icon metadata changed: ' + row['path'])
    for path, token in proof['native_inputs'].items():
        if identity(ROOT / path)['sha256'] != token:
            raise ValueError('Recovered gem icon input changed: ' + path)
    plan = []
    for row in proof['outputs']:
        source, target = ROOT / row['staged']['path'], ROOT / row['path']
        if identity(source) != row['staged']:
            raise ValueError('Staged gem icon output differs')
        if validated.get(row['path'].removeprefix('unity/'), '').lower() != row['staged']['sha256']:
            raise ValueError('Gem icon output was not part of the successful Unity verification')
        if target.exists() and target.read_bytes() != source.read_bytes():
            if row['previous'] is None or identity(target) != row['previous']:
                raise ValueError('Preserve changed gem icon output: ' + row['path'])
        plan.append((source, target))
    installed = []
    for source, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != source.read_bytes():
            target.write_bytes(source.read_bytes())
        installed.append(identity(target))
    parents = {p for _, target in plan for p in target.parents
               if p.is_relative_to(ROOT / 'unity/Assets') and p != ROOT / 'unity/Assets'}
    for folder in sorted(parents):
        sidecar = Path(str(folder) + '.meta')
        if not sidecar.exists():
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:gem-icon-folder:' + folder.relative_to(ROOT).as_posix()).hex
            sidecar.write_text('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
        installed.append(identity(sidecar))
    proof['installed_outputs'] = installed
    proof['generator'] = identity(Path(__file__).resolve())
    proof['scope'] = 'Original gem item icon and native dependency closure. Complete furnace and gem page remain separate.'
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed original gem item icon native resource closure', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--validation', type=Path)
    args = parser.parse_args()
    install(args.work, args.validation) if args.install else stage(args.work)
