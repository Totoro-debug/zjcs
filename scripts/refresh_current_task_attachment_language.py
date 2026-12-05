"""Replace the installed task attachment language configuration from current inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from npc_travel_language import language
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from stage_current_npc_skeleton_data import schema_inputs

TARGET = 'unity/Assets/Game/Resources/Home/home-task-attachment-language.json'
HISTORY = 'assets/reference/home-task-reward-attachments-source-manifest.json'
RECEIPT = 'assets/reference/current-home-task-attachment-language-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def schema(value):
    if isinstance(value, dict): return {k: schema(v) for k, v in value.items()}
    if isinstance(value, list):
        return sorted({json.dumps(schema(v), sort_keys=True) for v in value})
    if isinstance(value, bool): return 'boolean'
    if isinstance(value, (int, float)): return 'number'
    if value is None: return 'null'
    assert isinstance(value, str)
    return 'string'


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent language configuration edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    before, meta = read(TARGET), read(TARGET + '.meta')
    old = json.loads(before)
    history = json.loads(read(HISTORY))
    assert sha(before) == history['installed_output_sha256'][TARGET]
    assert old['configuration'] == history['language_groups']['fields']
    schemas_proof = schema_inputs(source)
    for row in schemas_proof: assert sha(read(row['path'])) == row['sha256']
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.exists(): managed = source.prepared_path / 'native-conversion/inputs/Managed'
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        catalog = source.manifest_bytes('DefaultPackage', apk.archive)
        location, = [r for r in read_asset_manifest(catalog) if Path(r['path']).name == 'LanguageGroupConfig.asset']
        obj = apk.asset(location['bundle'], location['path'])
        assert obj.type.name == 'MonoBehaviour'
        script = obj.read(check_read=False).m_Script.read()
        assert script.m_ClassName == 'LanguageGroupConfig'
        fields = schemas.read(obj)
        assert fields['m_Name'] == old['configuration']['m_Name'] == 'LanguageGroupConfig'
        origin, object_sha = apk.provenance(obj), sha(obj.get_raw_data())
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    code = source.prepared_path / 'official-code/launch-source/LanguageGroupConfig.cs'
    inputs.update(source.verify_code_files([code]))
    texts, text_sources = language(set(old['texts']), source)
    assert set(texts) == set(old['texts'])
    after = dict(configuration=fields, texts=texts)
    assert schema(old) == schema(after), 'Language configuration format changed; stage and validate before replacing'
    payload = (json.dumps(after, ensure_ascii=False, indent=2) + '\n').encode()
    if b'\r\n' in before: payload = payload.replace(b'\n', b'\r\n')
    for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest, path
    backup = work / 'preimages' / TARGET
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(before)
    assert sha(backup.read_bytes()) == sha(before)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        asset_catalog_sha256=sha(catalog), source=origin, original_path=location['path'], object_sha256=object_sha,
        schemas=schemas.records, language_sources=text_sources,
        outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta), format_change=False)],
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only the existing task reward attachment language JSON with every field of the current original LanguageGroupConfig and its existing Chinese text keys. Preserve JSON structure, local resource path and metadata. Raw native script pointers are source metadata in this configuration, not Unity object references. No extra language or attachment asset conversion. Same-format data needs no runtime validation.')
    assert sha((ROOT / TARGET).read_bytes()) == sha(before)
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == sha(meta)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced existing same-format task attachment language JSON; payload changed:', payload != before, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work.resolve())
