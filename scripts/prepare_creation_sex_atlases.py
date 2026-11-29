"""Repair flattened creation atlas pages using the current per-sex texture loaders."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from current_component_schemas import CurrentSchemas
from prepare_unity_map13_native_scene import decode_mips
from PIL import Image
from UnityPy.classes.PPtr import PPtr


PACKAGE = ROOT / 'unity/Assets/StreamingAssets/CharacterCreation/creation-meshes.zip'
RECEIPT = ROOT / 'assets/reference/character-creation/sex-atlases-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    schemas = CurrentSchemas()
    additions, bindings = {}, []
    with Apk.current() as apk:
        table = {row['guid']: row for row in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive)) if row['guid']}
        loaders = {}
        for sex in ('male', 'female'):
            obj, = [obj for obj in apk.objects('appearanceassets_character_model_' + sex + '_1')
                    if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Name == 'character_' + sex.title() + '_1_TextureLoader_High']
            fields = schemas.read(obj)
            pages = {}
            for mapping in fields['placeholderMap']:
                placeholder = PPtr(**mapping['placeholderTexture'], assetsfile=obj.assets_file).read()
                page = placeholder.m_Name.removesuffix('_placeholder')
                if page in pages:
                    raise ValueError('Duplicate original loader page: ' + sex + '/' + page)
                pages[page] = mapping
            loaders[sex] = (obj, pages)
        # Shared pages with identical GUIDs are truly shared; only collisions
        # between different official payloads need sex-specific entries.
        common = sorted(page for page in set(loaders['male'][1]) & set(loaders['female'][1])
                        if any(loaders['male'][1][page][field]['AssetReference']['mAssetGuid'] !=
                               loaders['female'][1][page][field]['AssetReference']['mAssetGuid']
                               for field in ('targetTextureReference', 'dyeTextureReference')))
        textures = []
        for sex, (loader, pages) in loaders.items():
            for page in common:
                entry = dict(sex=sex, name=page, texture='', mask='')
                for role, field in [('texture', 'targetTextureReference'), ('mask', 'dyeTextureReference')]:
                    guid = pages[page][field]['AssetReference']['mAssetGuid']
                    if not guid:
                        if role == 'texture':
                            raise ValueError('Original main texture is missing')
                        continue
                    location = table[guid]
                    obj = apk.asset(location['bundle'], location['path'])
                    texture = obj.read()
                    pixels, mips, profile = decode_mips(texture)
                    first = mips[0]
                    image = Image.frombytes('RGBA', (first['width'], first['height']), pixels[:first['rgba_size']])
                    image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    buffer = io.BytesIO()
                    image.save(buffer, format='PNG')
                    path = f'sex-atlases/{sex}/{role}/{page}.png'
                    additions[path] = buffer.getvalue()
                    entry[role] = path
                    bindings.append(dict(sex=sex, page=page, role=role, guid=guid,
                        loader=apk.provenance(loader), loader_sha256=sha(loader.get_raw_data()),
                        source=apk.provenance(obj), payload_sha256=sha(obj.get_raw_data()),
                        encoded_sha256=sha(texture.get_image_data()), mips=mips, profile=profile,
                        entry=path, sha256=sha(additions[path])))
                textures.append(entry)
        manifest_version = apk.version
    temporary = PACKAGE.with_suffix('.repair.zip')
    try:
        with zipfile.ZipFile(PACKAGE) as source, zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            manifest = json.loads(source.read('manifest.json'))
            index = json.loads(source.read('textures.json'))
            index['textures'] = [row for row in index['textures'] if not row.get('sex')] + textures
            additions['textures.json'] = json.dumps(index, separators=(',', ':')).encode()
            for name, raw in additions.items():
                manifest['files'][name] = sha(raw)
            manifest['entries'] = [dict(name=name, sha256=value) for name, value in sorted(manifest['files'].items())]
            manifest['sex_atlas_manifest'] = manifest_version
            additions['manifest.json'] = json.dumps(manifest, ensure_ascii=False, separators=(',', ':')).encode()
            for entry in source.infolist():
                if entry.filename not in additions:
                    target.writestr(entry, source.read(entry))
            for name, raw in sorted(additions.items()):
                target.writestr(name, raw)
        temporary.replace(PACKAGE)
    finally:
        if temporary.exists():
            temporary.unlink()
    receipt = dict(manifest=manifest_version, operation=__doc__, bindings=bindings,
                   generator_sha256=sha(Path(__file__).read_bytes()),
                   output=dict(path=PACKAGE.relative_to(ROOT).as_posix(), sha256=sha(PACKAGE.read_bytes())))
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed per-sex atlas pages:', common)


if __name__ == '__main__':
    build()
