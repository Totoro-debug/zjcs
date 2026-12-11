"""Rebuild only the existing map color and volume assets from native objects."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper


RECEIPT = 'assets/reference/official-map/current-map13-native-configs-source-manifest.json'
ASSETS = (
    ('unity/Assets/Game/Resources/Map13/Native/combat-rating-config.asset',
     'ScriptableConfig/Modules/CombatRating/CombatRatingConfig.asset',
     'unity/Assets/Game/Runtime/Official/World/NativeMap13Labels/CombatRatingConfig.cs'),
    ('unity/Assets/Official/World/Map/13/NativeCamera/GlobalVolumeProfile.asset',
     'Settings/Volume/Global Volume Profile.asset', None),
)


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    scope = {row['path']: row for row in removal['removal'] if row['kind'] == 'obsolete_payload'}
    checkpoint = cache / 'native-export-source-manifest.json'
    checkpoint_data = json.loads(checkpoint.read_bytes())
    assert checkpoint_data['manifest'] == source.version
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint_data['code_manifest_sha256'], source.version)
    checked = {r['path']: r['sha256'] for r in checkpoint_data['outputs']}
    inputs = {checkpoint.relative_to(ROOT).as_posix(): sha(checkpoint.read_bytes())}
    inputs[code.relative_to(ROOT).as_posix()] = sha(code.read_bytes())
    staged, outputs = {}, []
    typed = CurrentSchemas(cache / 'inputs/Managed')
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint_data['input_manifest_sha256']
        for path, native_path, script in ASSETS:
            assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != scope[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == scope[path]['sha256']
            local = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
            for suffix in ('', '.meta'):
                relative = 'ExportedProject/Assets/' + native_path + suffix
                raw = (cache / 'native-export' / relative).read_bytes()
                assert sha(raw) == checked[relative]
                inputs[(cache / 'native-export' / relative).relative_to(ROOT).as_posix()] = sha(raw)
            bundle = re.search(rb'(?m)^  assetBundleName: (\S+)', raw)[1].decode() + '.bundle'
            root = apk.asset(bundle, native_path)
            fields = typed.read(root)
            originals = [root] + [pointer(ref, root) for ref in fields.get('components', [])]
            assert len(originals) == len(local)
            ids = dict(zip((obj.path_id for obj in originals), local))
            rebuilt, objects = {}, []
            for obj, local_id in zip(originals, local):
                native = typed.read(obj)
                value = deepcopy(local[local_id]['MonoBehaviour'])
                expected = {key for key in value if not key.startswith('m_')}
                assert expected == {key for key in native if not key.startswith('m_')}, (path, expected, native.keys())
                for key in expected:
                    if key == 'components':
                        value[key] = [dict(fileID=ids[pointer(ref, obj).path_id]) for ref in native[key]]
                    elif key == 'dirtTexture':
                        value[key] = deepcopy(native[key])
                        assert not value[key]['m_Value']['m_PathID']
                        value[key]['m_Value'] = dict(fileID=0)
                    else:
                        value[key] = deepcopy(native[key])
                assert native['m_Enabled'] == value['m_Enabled'] and not native['m_GameObject']['m_PathID']
                rebuilt[local_id] = dict(MonoBehaviour=value)
                objects.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                    local_file_id=local_id, native_fields=native))
            if script:
                script_raw = (ROOT / script).read_bytes()
                script_meta = (ROOT / (script + '.meta')).read_bytes()
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode() == local[next(iter(local))]['MonoBehaviour']['m_Script']['guid']
                assert b'class CombatRatingConfig : ScriptableObject' in script_raw
                inputs[script], inputs[script + '.meta'] = sha(script_raw), sha(script_meta)
            payload = b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
            for local_id, doc in rebuilt.items():
                payload += f'--- !u!114 &{local_id}\n'.encode() + yaml.dump(doc, Dumper=Dumper,
                    sort_keys=False, allow_unicode=True, width=1000000).encode()
            assert schemas(old) == schemas(payload), 'Native serialized layout changed'
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), objects=objects,
                format='Same complete native field layout, local object IDs and script bindings; direct replacement'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Rebuild only the existing combat-rating colors and volume/Bloom configuration from complete current native fields; retain local asset identity, script binding and volume component order'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current native map configuration assets:', len(outputs))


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
