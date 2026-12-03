"""Refresh the already installed battle monster PNG portraits and existing catalog."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess

from PIL import Image
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from bind_current_minimap_prefab_graphs import sha
from refresh_current_weapon_meshes import documents, guid


HISTORY = 'assets/reference/battle-hud/monster-portraits-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-monster-portraits-source-manifest.json'


def refresh(work, install):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, writes = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version
    history = json.loads(read(HISTORY))
    origins = {}
    for bundle in history['bundles']:
        for row in bundle['sprites']:
            assert row['iconId'] not in origins
            origins[row['iconId']] = (bundle, row)
    catalog = history['catalog']
    catalog_raw, catalog_meta = read(catalog['path']), read(catalog['path'] + '.meta')
    assert sha(catalog_raw) == catalog['sha256'] and guid(catalog_meta) == catalog['guid']
    binding = documents(catalog_raw)[11400000]['MonoBehaviour']['bindings']
    by_id = {int(r['iconId']): r['sprite'] for r in binding}
    assert len(by_id) == len(binding) == len(history['images'])
    assert by_id.keys() == set(history['monsterIconIds']) == origins.keys()
    objects = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in history['images']:
            path = row['path']
            try:
                icon = int(Path(path).stem.removeprefix('G_'))
                bundle, original = origins[icon]
                if bundle['bundle'] not in objects:
                    objects[bundle['bundle']] = {str(o.path_id): o for o in apk.objects(bundle['bundle'])}
                obj = objects[bundle['bundle']][original['pathId']]
                assert obj.type.name == 'Sprite'
                sprite = obj.read()
                assert sprite.m_Name == original['object'] == Path(path).stem
                atlas = sprite.m_SpriteAtlas.deref() if sprite.m_SpriteAtlas.path_id else None
                packed = dict(atlas.read().m_RenderDataMap)[sprite.m_RenderDataKey] if atlas else sprite.m_RD
                assert not ((packed.settingsRaw >> 2) & 15) and not packed.alphaTexture.path_id, 'Sprite packing format changed'
                texture = packed.texture.deref()
                image = sprite.image
                raw, meta = read(path), read(path + '.meta')
                assert sha(raw) == row['sha256'] and sha(meta) == row['metaSha256']
                assert guid(meta) == row['guid']
                assert by_id[icon] == dict(fileID=21300000, guid=row['guid'], type='3')
                with Image.open(BytesIO(raw)) as previous:
                    assert previous.format == 'PNG' and previous.mode == image.mode, 'PNG channel format changed'
                    assert previous.size == image.size, 'Portrait pixel dimensions changed'
                    before_pixels = previous.tobytes()
                stream = BytesIO()
                image.save(stream, format='PNG', optimize=False)
                payload = raw if image.tobytes() == before_pixels else stream.getvalue()
                current_source = apk.provenance(obj)
                sources = [dict(source=apk.provenance(o), object_sha256=sha(o.get_raw_data())) for o in (obj, atlas, texture) if o is not None]
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                    icon_id=icon, source=current_source, object_sha256=sha(obj.get_raw_data()), sources=sources,
                    width=image.width, height=image.height, mode=image.mode, pixels_sha256=sha(image.tobytes()),
                    historical=dict(receipt=HISTORY, bundle=bundle['bundle'], sprite=original, output=row),
                    format='Existing PNG pixel dimensions, channels, importer, Sprite ID, GUID and catalog binding retained; current native Sprite pixels extracted without rotated packing or split alpha'))
                if payload != raw:
                    writes[path] = payload
                inputs.pop(path)
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(path=path, reason=str(error)))
            print('Compared monster portrait:', path, 'bound', len(outputs), 'pending', len(pending), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    if not pending:
        outputs.append(dict(path=catalog['path'], previous_sha256=sha(catalog_raw), sha256=sha(catalog_raw),
            meta_sha256=sha(catalog_meta), historical=dict(receipt=HISTORY, catalog=catalog),
            format='Existing icon ID selection and native Sprite GUID bindings retained; every referenced portrait has current pixel provenance'))
        inputs.pop(catalog['path'])
    for name in ('refresh_current_monster_portraits.py', 'current_native_apk.py', 'official_apk.py', 'refresh_current_weapon_meshes.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending,
        operation='Replace only the existing battle monster portrait PNGs, identified by their original native Sprite bundle and PathID. Follow actual current atlas/texture pointers, retain existing pixel dimensions, channels and catalog selection. Same format requires no runtime validation. No unused portrait is extracted.')
    work.mkdir(parents=True, exist_ok=True)
    for path, payload in writes.items():
        staged = work / 'staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(payload)
    (work / 'monster-portrait-replacement.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if install:
        for path, payload in writes.items():
            assert sha((work / 'staged' / path).read_bytes()) == sha(payload)
            (ROOT / path).write_bytes(payload)
        (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Monster portraits bound:', len(outputs), 'changed:', len(writes), 'pending:', len(pending), 'installed:', install, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    refresh(args.work.resolve(), args.install)
