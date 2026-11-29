"""Stage every current decoration icon with its original Sprite geometry."""
import argparse
import hashlib
import json
import copy
from pathlib import Path

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_unity_profession_reward_sprites import build


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    work = work_directory(work)
    folder = work / 'current-home-decoration-icons'
    folder.mkdir(exist_ok=True)
    source = OfficialSource()
    receipt_path = ROOT / 'assets/reference/home-rules-current-source-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    rules_path = ROOT / receipt['output']['path']
    if receipt['manifest'] != source.version or identity(rules_path)['sha256'] != receipt['output']['sha256']:
        raise ValueError('Use the verified selected current home rules')
    tables = json.loads(rules_path.read_bytes())['tables']
    ids = {row['SkinItemId'] for name in ('furniture_skin', 'home_theme_skin', 'home_environment_skin') for row in tables[name]}
    items = [row for row in tables['item'] if row['ClassId'] in ids]
    if len(items) != len(ids):
        raise ValueError('Bind each current decoration item exactly once')
    code = source.prepared_path / 'official-code/common-source/Common'
    inputs = source.verify_code_files([code / (name + '.cs') for name in (
        'ItemInfo', 'ItemPartInfo', 'FurnitureSkinInfo', 'HomeThemeSkinInfo', 'HomeEnvironmentSkinInfo')])
    for path in (Path(__file__), ROOT / 'scripts/prepare_unity_profession_reward_sprites.py',
                 ROOT / 'scripts/prepare_unity_map13_native_scene.py', receipt_path,
                 ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs.meta',
                 ROOT / 'unity/Assets/Game/Editor/HomeDecoration/HomeDecorationIconsValidation.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = []

    def write(relative, raw):
        target = ROOT / relative
        staged = folder / 'staged' / relative
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        outputs.append(dict(path=relative, previous=identity(target) if target.is_file() else None, staged=identity(staged)))

    images = []
    with Apk.current() as apk:
        records = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        for item in items:
            path = 'Assets/Image/' + item['RawIcon']
            record, = [row for row in records if row.get('address', '').casefold() == path.casefold()
                       or row['path'].casefold() == (path + '.png').casefold()]
            obj, = [pointer.deref() for address, pointer in apk.container(record['bundle'])
                    if address.casefold() == record['path'].casefold() and pointer.deref().type.name == 'Sprite']
            decoded = build(apk, obj, cache=folder / 'decoded')
            # Keep this module's GUID namespace distinct from other recoveries;
            # both native payloads and their only non-null pointer stay paired.
            guids = {decoded[kind]['guid']: hashlib.md5(('zjcs:home-decoration-icon:' + decoded[kind]['guid']).encode()).hexdigest()
                     for kind in ('sprite', 'texture')}
            for kind in ('sprite', 'texture'):
                original = decoded[kind]
                raw = (ROOT / original['path']).read_bytes()
                for before, after in guids.items():
                    raw = raw.replace(before.encode(), after.encode())
                relative = 'unity/Assets/Official/Home/DecorationIcons/' + str(item['ClassId']) + '.' + kind + '.asset'
                write(relative, raw)
                meta = Path(str(ROOT / original['path']) + '.meta').read_bytes()
                meta = meta.replace(original['guid'].encode(), guids[original['guid']].encode())
                write(relative + '.meta', meta)
            images.append(dict(item_id=item['ClassId'], path=path, asset_guid=record['guid'], manifest_asset=record,
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), decoded=decoded,
                pointer=dict(fileID=21300000, guid=guids[decoded['sprite']['guid']], type=2)))
            print('DECORATION_ICON_STAGED', item['ClassId'], flush=True)
    catalog_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs.meta'
    script_guid, = [line.split(': ', 1)[1] for line in catalog_script.read_text().splitlines() if line.startswith('guid: ')]
    catalog = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
        '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
        '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
        '  m_Script: {fileID: 11500000, guid: ' + script_guid + ', type: 3}\n'
        '  m_Name: Original decoration images\n  m_EditorClassIdentifier:\n  Entries:\n')
    for image in images:
        catalog += ('  - Path: ' + image['path'] + '\n    AssetGuid: ' + image['asset_guid'] + '\n'
                    '    Asset: {fileID: 21300000, guid: ' + image['pointer']['guid'] + ', type: 2}\n')
    relative = 'unity/Assets/Game/Resources/Home/Decoration/Images.asset'
    write(relative, catalog.encode())
    write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:home-decoration:images').hexdigest() +
        '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, images=images, outputs=outputs,
        scope='All current decoration dynamic icons, lossless original native Sprite/Texture2D conversion and existing image-loader catalog; import/render and complete window pending.')
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_HOME_DECORATION_ICONS_STAGED', len(images), flush=True)


def install(work):
    work = work_directory(work)
    folder = work / 'current-home-decoration-icons'
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected official icon stage')
    for relative, expected in proof['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('The verified icon source changed: ' + relative)
    planned = []
    for row in proof['outputs']:
        relative = row['path']
        if not (relative.startswith('unity/Assets/Official/Home/DecorationIcons/') or
                relative in ('unity/Assets/Game/Resources/Home/Decoration/Images.asset',
                             'unity/Assets/Game/Resources/Home/Decoration/Images.asset.meta')):
            raise ValueError('Unexpected icon installation path: ' + relative)
        target = ROOT / relative
        if target.resolve() != target or not target.is_relative_to(ROOT / 'unity/Assets'):
            raise ValueError('Icon destination is not an owned asset path')
        staged = folder / 'staged' / relative
        if identity(staged) != row['staged']:
            raise ValueError('Staged icon bytes changed: ' + relative)
        previous = identity(target) if target.is_file() else None
        if previous != row['previous'] and (previous is None or previous['sha256'] != row['staged']['sha256']):
            raise ValueError('Preserve changed icon asset: ' + relative)
        planned.append((target, staged.read_bytes()))
    for target, raw in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    images = copy.deepcopy(proof['images'])
    for image in images:
        for kind in ('sprite', 'texture'):
            image['decoded'][kind].pop('path')
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=proof['inputs'], images=images,
        installed_outputs=[identity(target) for target, _ in planned],
        scope='All current decoration dynamic icons and shared image-loader catalog; complete native window integration remains pending.')
    (ROOT / 'assets/reference/home-decoration-icons-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_HOME_DECORATION_ICONS_INSTALLED', len(images), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.work.resolve()) if args.install else stage(args.work.resolve())
