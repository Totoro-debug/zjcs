"""Bind gathering reward icons to current official sprites and item-icon selection."""
from official_source import current_version
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import uuid

import xxhash
from UnityPy.classes.PPtr import PPtr
from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from official_unity_schema import ScriptSchemas

BASE = ROOT / 'unity/Assets/Official/World/Shared/GatheringCurrent'
ASSET = BASE / 'Resources/World/MapModules/GatheringItems.asset'
SCRIPT = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialMapGatheringUiAssets.cs'
RECEIPT = ROOT / 'assets/reference/official-map/map-gathering-ui-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guid(path):
    meta = Path(str(path) + '.meta')
    if meta.exists():
        return re.search(r'^guid: ([a-f0-9]{32})$', meta.read_text('utf8'), re.M)[1]
    return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:map-gathering:' + path.relative_to(ROOT).as_posix()).hex


def build(write=False):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Gathering UI requires the selected source')
    code = source.prepared_path / 'official-code'
    if shutil.which('dotnet') is None:
        os.environ['PATH'] = str(ROOT / '.tools/dotnet') + os.pathsep + os.environ.get('PATH', '')
    constructors, schemas = Constructors(code), ScriptSchemas(code_root=code)
    data_path = ROOT / 'unity/Assets/Game/Resources/World/MapModules/gathering.json'
    wanted = {i for binding in json.loads(data_path.read_bytes())['rewards']
              for i, count in zip(binding['Rule']['IdList'], binding['Rule']['CountList']) if count > 0}
    outputs, inputs, rows, sprite_sources = {}, [], [], []
    def emit(path, raw):
        outputs[path] = raw
    with Apk.current() as apk:
        def read(obj):
            raw = obj.read().m_Script
            raw = raw if isinstance(raw, bytes) else raw.encode('utf8', 'surrogateescape')
            inputs.append(dict(**apk.provenance(obj), payload_sha256=sha(raw)))
            return raw
        items = constructors.table(read(apk.asset('config_luban', '/item.g.bytes')), 'TbItemInfo')
        manager_obj = apk.asset('scriptableconfig_modules_itemicon', '/ItemIconManagerConfig.asset')
        manager = schemas.read(manager_obj)
        quality_obj = apk.asset('scriptableconfig_modules_itemicon', '/ItemIconConfig.asset')
        quality = schemas.read(quality_obj)
        inputs.extend(dict(**apk.provenance(obj), object_sha256=sha(obj.get_raw_data())) for obj in (manager_obj, quality_obj))
        texts = {}
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
                     'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            raw = verified.data
            inputs.append(dict(**verified.provenance, payload_sha256=sha(raw)))
            count, = struct.unpack_from('<i', raw)
            start = 4 + count * 12
            for index in range(count):
                identity, offset = struct.unpack_from('<Qi', raw, 4 + index * 12)
                at = start + offset
                length, = struct.unpack_from('<H', raw, at)
                texts[identity] = raw[at + 2:at + 2 + length].decode('utf8')

        def sprite(obj):
            value = obj.read()
            stream = io.BytesIO()
            value.image.save(stream, format='PNG')
            raw = stream.getvalue()
            path = BASE / 'Sprites' / (re.sub(r'[^\w.-]', '_', value.m_Name) + '-' + sha(raw)[:10] + '.png')
            emit(path, raw)
            meta = Path(str(path) + '.meta')
            if not meta.exists():
                border = value.m_Border
                emit(meta, (f'fileFormatVersion: 2\nguid: {guid(path)}\nTextureImporter:\n'
                    '  externalObjects: {}\n  serializedVersion: 12\n  mipmaps:\n    enableMipMap: 0\n'
                    '  textureSettings:\n    filterMode: 1\n    wrapU: 1\n    wrapV: 1\n    wrapW: 1\n'
                    '  textureType: 8\n  textureShape: 1\n  spriteMode: 1\n'
                    f'  spritePixelsToUnits: {value.m_PixelsToUnits}\n'
                    f'  spritePivot: {{x: {value.m_Pivot.x}, y: {value.m_Pivot.y}}}\n'
                    f'  spriteBorder: {{x: {border.x}, y: {border.y}, z: {border.z}, w: {border.w}}}\n'
                    '  alphaIsTransparency: 1\n  maxTextureSize: 8192\n  textureCompression: 0\n').encode())
            sprite_sources.append(dict(path=path.relative_to(ROOT).as_posix(), **apk.provenance(obj),
                                       object_sha256=sha(obj.get_raw_data()), sha256=sha(raw)))
            return '{fileID: 21300000, guid: ' + guid(path) + ', type: 3}'

        for item in sorted((i for i in items if i['ClassId'] in wanted), key=lambda i: i['ClassId']):
            if item['ClassId'] in manager['IdList']:
                pointer = manager['IdPrefabList'][manager['IdList'].index(item['ClassId'])]
            elif item['ItemType'] in manager['TypeList']:
                pointer = manager['PrefabList'][manager['TypeList'].index(item['ItemType'])]
            else:
                pointer = manager['DefPrefab']
            template = PPtr(**pointer, assetsfile=manager_obj.assets_file).deref().read().m_Name
            if any(not (ROOT / f'unity/Assets/Game/Resources/Map{m}/UI/{template}.prefab').exists() for m in (11, 12, 13, 14)):
                raise ValueError('Original gathering item icon template must be imported: ' + template)
            raw_icon = item['RawIcon']
            key = 'defaultpackage_assets_image_' + raw_icon.rsplit('/', 1)[0].replace('/', '_').lower()
            matches = [ptr.deref() for bundle in apk.index if bundle == key + '.bundle' or bundle.startswith(key + '_')
                       for path, ptr in apk.container(bundle) if ptr.type.name == 'Sprite'
                       and path.rsplit('/', 1)[-1].rsplit('.', 1)[0].lower() == raw_icon.rsplit('/', 1)[-1].lower()]
            if len(matches) != 1:
                raise ValueError('Gathering icon is not uniquely resolved: ' + raw_icon)
            rows.append(dict(id=item['ClassId'], quality=item['Quality'], template=template,
                             name=texts[xxhash.xxh64_intdigest(f'item_{item["ClassId"]}_name'.encode())],
                             sprite=sprite(matches[0]), qualitySprite=sprite(PPtr(**quality['QualityBgImages'][item['Quality']],
                                                                                        assetsfile=quality_obj.assets_file).deref())))
        if {r['id'] for r in rows} != wanted:
            raise ValueError('Missing original gathering item')
    body = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
            '  m_ObjectHideFlags: 0\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n'
            f'  m_Script: {{fileID: 11500000, guid: {guid(SCRIPT)}, type: 3}}\n  m_Name: GatheringItems\n')
    for field, key in (('itemIds', 'id'), ('qualityIds', 'quality'), ('itemNames', 'name'), ('itemTemplates', 'template'),
                       ('itemSprites', 'sprite'), ('qualitySprites', 'qualitySprite')):
        body += f'  {field}:\n' + ''.join('  - ' + (str(row[key]) if key in ('id', 'quality', 'sprite', 'qualitySprite')
                                                        else json.dumps(row[key], ensure_ascii=False)) + '\n' for row in rows)
    emit(ASSET, body.encode())
    for path, raw in list(outputs.items()):
        for folder in path.parents:
            if folder == BASE.parent:
                break
            meta = Path(str(folder) + '.meta')
            if not meta.exists():
                emit(meta, f'fileFormatVersion: 2\nguid: {guid(folder)}\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {{}}\n'.encode())
    for path, importer in ((SCRIPT, 'MonoImporter'), (ASSET, 'NativeFormatImporter')):
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            emit(meta, f'fileFormatVersion: 2\nguid: {guid(path)}\n{importer}:\n  externalObjects: {{}}\n'.encode())
    record = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, items=rows, sprites=sprite_sources,
                  code=source.verify_code_files([code / 'client-source/ItemIconManager.cs', code / 'client-source/ItemIcon.cs']),
                  gathering_sha256=sha(data_path.read_bytes()), tool_sha256=sha(Path(__file__).read_bytes()),
                  outputs=[dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(raw)) for p, raw in outputs.items()
                           if not p.name.endswith('.meta')])
    if write:
        for path, raw in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != raw:
                path.write_bytes(raw)
        RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    elif any(p.read_bytes() != raw for p, raw in outputs.items()) or json.loads(RECEIPT.read_bytes()) != record:
        raise ValueError('Gathering UI bindings/source receipt differ')
    print(f'Verified {len(rows)} original gathering reward icons')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
