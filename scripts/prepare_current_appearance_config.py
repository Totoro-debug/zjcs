"""Stage existing shared appearance configurations and verify changed layouts in Unity."""
import argparse
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/current-existing-appearance-config-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceConfig.cs'
NAMES = ('AppearanceConfig', 'PlayerSkinType', 'SkinType', 'AppendSkinConfig', 'AppendSkinType', 'AppearancePartConfig',
    'PartAnimConfig', 'AppearanceOverrideConfig', 'AppearanceOverrideType', 'AppearancePreset', 'AppearancePresetDye',
    'Sex', 'DyeType', 'AppearanceHashValue', 'AppearanceSkeletonPath')


def prepare(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and not (ROOT / RECEIPT).exists()
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent appearance configuration edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(SCRIPT + '.meta'))[1].decode()
    matched = subprocess.check_output(['rg', '-l', '--fixed-strings', '--glob', '*.asset', 'guid: ' + guid,
        'unity/Assets/Official']).decode().splitlines()
    paths = []
    for path in matched:
        path = Path(path).as_posix()
        raw = read(path)
        docs = documents(raw.decode().replace('\r\n', '\n'))
        if set(docs) == {11400000} and docs[11400000].get('MonoBehaviour', {}).get('m_Script', {}).get('guid') == guid:
            paths.append(path)
    # These existing raw records are complete native configuration carriers.
    for name in ('NativePartners', 'NativeMonsters'):
        path = 'unity/Assets/Official/Combat/' + name + '/appearance-config.json'
        if (ROOT / path).is_file():
            paths.append(path)
    source, schemas = OfficialSource(), CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        entries = [r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
            if r['path'].endswith('/AppearanceConfig.asset')]
        location, = entries
        obj = apk.asset(location['bundle'], location['path'])
        fields = json.loads(json.dumps(schemas.read(obj)))
        native = dict(identity=obj.assets_file.name + ':' + str(obj.path_id), source=apk.provenance(obj),
            object_sha256=sha(obj.get_raw_data()), fields=fields)
        read(apk.native_union_identity['path'])
        for path in paths:
            raw, meta = read(path), read(path + '.meta')
            if path.endswith('.json'):
                old = json.loads(raw)
                new = fields
                previous_keys, current_keys = set(old), set(new)
                payload = raw if old == new else json.dumps(new, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
            else:
                old = documents(raw.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
                new = copy.deepcopy(old)
                for key in set(old) - set(fields):
                    assert key.startswith('m_') and key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject',
                        'm_PrefabInstance', 'm_PrefabAsset', 'm_EditorHideFlags', 'm_EditorClassIdentifier'), key
                for key, value in fields.items():
                    if key == 'm_Script':
                        continue
                    if key == 'm_GameObject':
                        assert value == dict(m_FileID=0, m_PathID=0) and new[key] == dict(fileID=0)
                        continue
                    new[key] = value
                previous_keys = {k for k in old if not k.startswith('m_')} | {'m_Name', 'm_Enabled'}
                current_keys = {k for k in fields if not k.startswith('m_')} | {'m_Name', 'm_Enabled'}
                payload = raw if old == new else ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
                    + yaml.dump(dict(MonoBehaviour=new), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            changed_format = previous_keys != current_keys
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                format_changed=changed_format, added_fields=sorted(current_keys - previous_keys),
                removed_fields=sorted(previous_keys - current_keys)))
            target = work / 'staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
    assert outputs and any(r['format_changed'] for r in outputs)
    for name in NAMES:
        for suffix in ('.cs', '.cs.meta'):
            read(str(Path(SCRIPT).with_name(name + suffix)).replace('\\', '/'))
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for name in ('prepare_current_appearance_config.py', 'current_component_schemas.py', 'official_unity_schema.py',
            'current_native_apk.py', 'prepare_unity_profession_reward_sprites.py', 'prepare_current_partner_native.py',
            'fixtures/current_appearance_config_validation.cs'):
        read('scripts/' + name)
    for row in outputs:
        inputs.pop(row['path'], None)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        native=native, schemas=schemas.records, operation='Replace only installed full appearance configuration copies and existing raw carriers. Preserve local scripts, GUIDs and editor headers; migrate every current native application field, including presets, hashes and path records. No referenced model, skin or image conversion. Changed field layouts require actual Unity import, complete serialized-field comparison and original public lookup checks before installation.')
    (work / 'appearance-config-plan.json').write_bytes(encode(plan))
    project = work / 'config-unity'
    (project / 'Assets/Editor').mkdir(parents=True, exist_ok=True)
    (project / 'Assets/Code').mkdir(parents=True, exist_ok=True)
    (project / 'Assets/Resources/ConfigValidation').mkdir(parents=True, exist_ok=True)
    (project / 'Packages').mkdir(parents=True, exist_ok=True)
    (project / 'ProjectSettings').mkdir(parents=True, exist_ok=True)
    (project / 'Packages/manifest.json').write_bytes(encode(dict(dependencies={'com.unity.nuget.newtonsoft-json': '3.2.1'})))
    shutil.copyfile(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    for name in NAMES:
        for suffix in ('.cs', '.cs.meta'):
            shutil.copyfile(ROOT / Path(SCRIPT).with_name(name + suffix), project / 'Assets/Code' / (name + suffix))
    shutil.copyfile(ROOT / 'scripts/fixtures/current_appearance_config_validation.cs', project / 'Assets/Editor/CurrentAppearanceConfigValidation.cs')
    selected = []
    for index, row in enumerate(r for r in outputs if r['format_changed']):
        extension = Path(row['path']).suffix
        resource = 'ConfigValidation/target-' + str(index)
        target = project / ('Assets/Resources/' + resource + extension)
        shutil.copyfile(work / 'staged' / row['path'], target)
        shutil.copyfile(ROOT / (row['path'] + '.meta'), str(target) + '.meta')
        selected.append(dict(path=row['path'], resource=resource, json=extension == '.json'))
    (work / 'appearance-config-input.json').write_bytes(encode(dict(plan_sha256=sha((work / 'appearance-config-plan.json').read_bytes()),
        fields=fields, targets=selected)))
    print('Staged current appearance copies:', len(outputs), 'changed layouts:', len(selected), 'presets:', len(fields['mAppearancePresets']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
