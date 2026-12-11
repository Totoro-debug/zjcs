"""Rebuild existing character texture pages through current native loaders."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import uuid

import yaml

from bind_current_existing_font_copies import pointer as json_pointer
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from inventory_resource_source_versions import records
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from prepare_unity_map13_native_scene import decode_mips, native_texture
from refresh_current_battle_bgm_assets import Dumper


TARGET = 'unity/Assets/Game/Resources/ProfessionUI/character-textures.asset'
RECEIPT = 'assets/reference/profession-ui/current-character-texture-catalog-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeTextureCatalog.cs'


def native_proof(value, native, apk):
    if isinstance(value, dict):
        source = value.get('source')
        if isinstance(source, dict):
            digest = value.get('payload_sha256', value.get('object_sha256', value.get('original_sha256', source.get('object_sha256'))))
            bundle = source.get('bundle') or Path(source.get('input', '')).name
            if (bundle == apk.provenance(native)['bundle']
                    and str(source.get('path_id')) == str(native.path_id) and digest == sha(native.get_raw_data())):
                return True
        return any(native_proof(v, native, apk) for v in value.values() if isinstance(v, (dict, list)))
    return isinstance(value, list) and any(native_proof(v, native, apk) for v in value)


def stage(work, removal_path, selection_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / TARGET).exists() and not (ROOT / (TARGET + '.meta')).exists() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == TARGET and r['kind'] == 'obsolete_payload']
    old = historical(removal['head'], TARGET)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256']
    doc = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = doc
    value = deepcopy(doc[local_id]['MonoBehaviour'])
    assert len(value['pages']) == 19 and {k for k in value if not k.startswith('m_')} == {'pages'}
    inputs, dependencies, receipts, loaders, staged, texture_outputs = {}, [], {}, [], {}, []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    checkpoint = source.prepared_path / 'native-conversion/native-export-source-manifest.json'
    checkpoint_data = json.loads(read(checkpoint.relative_to(ROOT).as_posix()))
    assert checkpoint_data['manifest'] == source.version
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint_data['code_manifest_sha256'], source.version)
    read(code.relative_to(ROOT).as_posix())
    read('scripts/prepare_unity_map13_native_scene.py')
    script_raw, script_meta = read(SCRIPT), read(SCRIPT + '.meta')
    assert b'class ProfessionNativeTextureCatalog : ScriptableObject' in script_raw
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode() == value['m_Script']['guid']
    covered = {}
    for item in selection['covered']:
        path = item['path']
        if not (ROOT / path).is_file() or not (ROOT / (path + '.meta')).is_file():
            continue
        token = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1].decode()
        covered.setdefault(token, []).append(item)
    typed = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint_data['input_manifest_sha256']
        assets = {r['guid']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive)) if r['guid']}

        def local_texture(ref, native, sex, role):
            assert native.type.name == 'Texture2D'
            local, = covered[ref['guid']]
            path = local['path']
            raw, meta = read(path), read(path + '.meta')
            choices = []
            for proof in local['proofs']:
                if proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                    continue
                name = proof['receipt']
                if name not in receipts:
                    receipt_raw = historical(selection['head'], name)
                    receipt = json.loads(receipt_raw)
                    assert receipt['manifest'] == source.version
                    receipts[name] = receipt, sha(receipt_raw)
                receipt, digest = receipts[name]
                assert (path, proof['sha256'], source.version) in {(p, h, v) for p, h, v, _, _ in records(receipt)}
                parts = proof['pointer'].split('/')
                views = [json_pointer(receipt, proof['pointer'])]
                if parts[-1] in ('output', 'native'):
                    views.append(json_pointer(receipt, '/'.join(parts[:-1])))
                views.extend(r for r in receipt.get('sources', []) if isinstance(r, dict) and r.get('path') == path)
                if any(native_proof(view, native, apk) for view in views):
                    choices.append(dict(receipt=name, revision=selection['head'], receipt_sha256=digest, pointer=proof['pointer']))
            if not choices:
                # Both existing character pages used one older common texture.
                # Current loaders reference different male/female images. Split
                # only those already-used edges and retain the common payload
                # for other consumers.
                assert Path(path).name in ('map_placeholder.placeholder.texture2d.asset', 'map.main.texture2d.asset')
                target = str(Path(path).with_name('map.' + sex + '.' + role + '.texture2d.asset')).replace('\\', '/')
                assert not (ROOT / target).exists() and not (ROOT / (target + '.meta')).exists()
                texture = native.read()
                rgba, mips, profile = decode_mips(texture)
                template = raw.decode('utf-8-sig').replace('\r\n', '\n').replace('--- !u!28 &2800000\n', '--- !u!28 &1\n')
                payload = clean_yaml(native_texture(template, texture, rgba))
                assert schemas(raw) == schemas(payload), ('Texture serialized format changed', target)
                token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/native-character-texture/' +
                    apk.provenance(native)['bundle'] + '/' + str(native.path_id)).hex
                metadata = ('fileFormatVersion: 2\nguid: ' + token +
                    '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n').encode()
                staged[target], staged[target + '.meta'] = payload, metadata
                ref.update(fileID=2800000, guid=token, type=2)
                texture_outputs.append(dict(path=target, sha256=sha(payload), meta_sha256=sha(metadata),
                    replaces_binding_to=path, sex=sex, role=role, source=apk.provenance(native),
                    object_sha256=sha(native.get_raw_data()), encoded_sha256=sha(texture.get_image_data()),
                    rgba_sha256=sha(rgba), mips=mips, decoder_profile=profile,
                    format='Same native Texture2D fields and importer; separate current male/female references for an existing shared page'))
                return
            assert ref['fileID'] == 2800000
            dependencies.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(native),
                object_sha256=sha(native.get_raw_data()), proof=choices[0]))

        for sex in ('male', 'female'):
            loader, = [o for o in apk.objects('appearanceassets_character_model_' + sex + '_1')
                if o.type.name == 'MonoBehaviour' and o.peek_name() == 'character_' + sex.title() + '_1_TextureLoader_High']
            fields = typed.read(loader)
            loaders.append(dict(source=apk.provenance(loader), object_sha256=sha(loader.get_raw_data()), fields=fields))
            mappings = {}
            for mapping in fields['placeholderMap']:
                placeholder = pointer(mapping['placeholderTexture'], loader)
                page = placeholder.read().m_Name.removesuffix('_placeholder')
                assert page not in mappings
                mappings[page] = mapping, placeholder
            for page in value['pages']:
                if page['Sex'] != sex:
                    continue
                mapping, placeholder = mappings[page['Name']]
                local_texture(page['Placeholder'], placeholder, sex, 'placeholder')
                for role, prefix in (('targetTextureReference', 'Main'), ('dyeTextureReference', 'Dye')):
                    token = mapping[role]['AssetReference']['mAssetGuid']
                    page[prefix + 'Guid'] = token
                    if not token:
                        assert page[prefix] == dict(fileID=0)
                        continue
                    record = assets[token]
                    local_texture(page[prefix], apk.asset(record['bundle'], record['path']), sex, prefix.lower())
    payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
    assert schemas(old) == schemas(payload)
    meta = clean_yaml(historical(removal['head'], TARGET + '.meta'))
    staged.update({TARGET: payload, TARGET + '.meta': meta})
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], loaders=loaders, dependencies=dependencies,
        outputs=[dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta), pages=len(value['pages']),
            format='Same character texture page directory layout; direct replacement'), *texture_outputs],
        operation='Rebuild only the existing nineteen male/female texture page bindings through actual current high-resolution placeholder mappings and official asset GUIDs; retain local textures, resource identities and entry order without converting unused pages'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current character texture directory:', len(value['pages']), 'pages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
