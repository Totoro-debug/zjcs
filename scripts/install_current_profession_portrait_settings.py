"""Rebuild existing portrait capture settings and their three sprite references."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from bind_current_existing_font_copies import native_match, pointer as json_pointer
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper


TARGET = 'unity/Assets/Official/ProfessionUI/Portrait/PlayerPortraitSettings.asset'
RECEIPT = 'assets/reference/profession-ui/current-portrait-settings-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Official/ProfessionUI/PlayerPortraitSettings.cs'
SPRITES = 'assets/reference/current-existing-sprites-source-manifest.json'
NATIVE = 'ScriptableConfig/Modules/PlayerPortrait/PlayerPortraitSettings.asset'


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / TARGET).exists() and not (ROOT / (TARGET + '.meta')).exists() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == TARGET and r['kind'] == 'obsolete_payload']
    old = historical(removal['head'], TARGET)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256']
    docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = docs
    value = deepcopy(docs[local_id]['MonoBehaviour'])
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    script, script_meta = read(SCRIPT), read(SCRIPT + '.meta')
    assert b'class PlayerPortraitSettings : ScriptableObject' in script
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode() == value['m_Script']['guid']
    sprites = json.loads(read(SPRITES))
    assert sprites['manifest'] == source.version and sprites['apk_sha256'] == source.apk_sha256
    cache = source.prepared_path / 'native-conversion'
    checkpoint = json.loads(read((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()))
    assert checkpoint['manifest'] == source.version
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint['code_manifest_sha256'], source.version)
    read(code.relative_to(ROOT).as_posix())
    checked = {r['path']: r['sha256'] for r in checkpoint['outputs']}
    for suffix in ('', '.meta'):
        path = cache / 'native-export/ExportedProject/Assets' / (NATIVE + suffix)
        raw = read(path.relative_to(ROOT).as_posix())
        assert sha(raw) == checked['ExportedProject/Assets/' + NATIVE + suffix]
    bundle = re.search(rb'(?m)^  assetBundleName: (\S+)', raw)[1].decode() + '.bundle'
    bindings = []
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint['input_manifest_sha256']
        original = apk.asset(bundle, NATIVE)
        native = CurrentSchemas(cache / 'inputs/Managed').read(original)
        assert {k for k in native if not k.startswith('m_')} == {'mDefaultPortrait', 'mLoadingPortrait', 'mDisablePortrait', 'mPhotographyParameters'}
        for key in ('mDefaultPortrait', 'mLoadingPortrait', 'mDisablePortrait'):
            sprite = pointer(native[key], original)
            choices = []
            for index, row in enumerate(sprites['sprites']):
                if not native_match(row, sprite, apk):
                    continue
                path = row['path']
                metadata = read(path + '.meta')
                if re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() != value[key]['guid']:
                    continue
                payload = read(path)
                assert row['sha256'] in (sha(payload), sha(payload.replace(b'\r\n', b'\n')))
                assert row['meta_sha256'] in (sha(metadata), sha(metadata.replace(b'\r\n', b'\n')))
                choices.append(dict(field=key, path=path, sha256=sha(payload), meta_sha256=sha(metadata),
                    source=apk.provenance(sprite), object_sha256=sha(sprite.get_raw_data()), pointer='/sprites/' + str(index)))
            assert len(choices) == 1, (key, choices)
            bindings.append(choices[0])
        value['mPhotographyParameters'] = native['mPhotographyParameters']
        source_object = dict(source=apk.provenance(original), object_sha256=sha(original.get_raw_data()), fields=native)
    payload = clean_yaml((f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode())
    assert schemas(old) == schemas(payload)
    meta = clean_yaml(historical(removal['head'], TARGET + '.meta'))
    staged = {TARGET: payload, TARGET + '.meta': meta, RECEIPT: encode(dict(
        manifest=source.version, apk_sha256=source.apk_sha256, inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())],
        original=source_object, sprite_bindings=bindings, outputs=[dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta),
            format='Same complete portrait configuration layout; direct replacement')],
        operation='Rebuild only the existing portrait capture settings from complete current native parameters; bind the three actual current source Sprites to their authenticated local assets and preserve local script, GUID and object identity'))}
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current portrait capture configuration')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
