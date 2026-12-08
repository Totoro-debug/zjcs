"""Bind existing character-creation skin flags to the current native config."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT

DATA = 'unity/Assets/Official/CharacterCreation/appearance-config-rules.json'
SOURCE = 'unity/Assets/Official/CharacterCreation/source-manifest.json'
RECEIPT = 'assets/reference/character-creation/current-appearance-config-rules-source-manifest.json'
BUNDLE = 'defaultpackage_assets_scriptableconfig_modules_appearance.bundle'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', SOURCE): assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    old_raw, source_raw = (ROOT / DATA).read_bytes(), (ROOT / SOURCE).read_bytes()
    old, source = json.loads(old_raw), json.loads(source_raw)
    output, = [x for x in source['outputs'] if x['name'] == 'appearance-config-rules.json']
    assert old['manifest'] == '854_156383' and output['sha256'] == sha(old_raw.replace(b'\r\n', b'\n'))
    meta_sha = sha((ROOT / (DATA + '.meta')).read_bytes())
    os.environ['PATH'] = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime' + os.pathsep + os.environ.get('PATH', '')
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        matches = [obj for obj in apk.objects(BUNDLE) if obj.type.name == 'MonoBehaviour'
                   and obj.read(check_read=False).m_Script.read().m_ClassName == 'AppearanceConfig']
        obj, = matches
        schemas = CurrentSchemas()
        fields = schemas.read(obj)
        ids = {row['type'] for row in old['skin_types']}
        selected = sorted([{'type': int(row['mSkinType']), 'base_skin': bool(row['mBaseSkin']),
                            'can_normal_set': bool(row['mCanNormalSet'])}
                           for row in fields['mPlayerSkinTypes'] if int(row['mSkinType']) in ids],
                          key=lambda row: row['type'])
        assert len(ids) == len(old['skin_types']) and selected == old['skin_types']
        provenance = apk.provenance(obj)
        code = apk.source.prepared_path / 'official-code/common-source/AppearanceConfig.cs'
        verified_code = apk.source.verify_code_files([code])
        apk_hash = apk.source.apk_sha256
        current_source = {'apk_sha256': apk_hash, 'asset_class': 'AppearanceConfig', 'bundle': BUNDLE,
                          'bundle_md5': provenance['bundle_hash'], 'bundle_sha256': provenance['bundle_sha256'],
                          'code': code.relative_to(ROOT).as_posix(), 'path_id': str(obj.path_id)}
        object_sha = sha(obj.get_raw_data())
    current = dict(old, manifest='911_156995', source=current_source)
    payload = (json.dumps(current, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash,
             'source': provenance, 'object_sha256': object_sha, 'component_schemas': schemas.records,
             'official_code': verified_code,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind the existing creation skin flags to the current native config; selected entries match.',
             'selected_types': sorted(ids), 'previous_sha256': sha(old_raw),
             'output_sha256': sha(payload), 'meta_sha256': meta_sha}
    receipt = (json.dumps(proof, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    output.update(bytes=len(payload), sha256=sha(payload))
    source['sources']['appearance-config-rules.json'] = {
        'generator': Path(__file__).relative_to(ROOT).as_posix(), 'input_manifest': RECEIPT,
        'input_manifest_sha256': sha(receipt), 'output_sha256': sha(payload)}
    new_source = (json.dumps(source, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / SOURCE).read_bytes() == source_raw
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta_sha
    (ROOT / DATA).write_bytes(payload)
    (ROOT / SOURCE).write_bytes(new_source)
    (ROOT / RECEIPT).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound', len(selected), 'existing character-creation skin rules to the current APK.')


if __name__ == '__main__':
    bind()
