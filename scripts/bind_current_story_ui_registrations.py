"""Bind existing story-window registration data to the current official prefabs."""
import hashlib
import json
from pathlib import Path

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_story_ui_registrations import PREFABS, extract


HISTORY = 'assets/reference/official-map/story-ui-registration-source-manifest.json'
OUTPUT = 'unity/Assets/Game/Resources/StoryUI/native-registrations.json'
RECEIPT = 'assets/reference/official-map/current-story-ui-registration-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected story UI source version')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    before = read(OUTPUT)
    meta = read(OUTPUT + '.meta')
    prior, = [item for item in history['outputs'] if item['path'] == OUTPUT]
    if history['manifest'] != '884_156692' or prior['sha256'] != sha(before):
        raise ValueError('Verified existing story registration differs')
    existing = json.loads(before)
    if existing['manifest'] != history['manifest']:
        raise ValueError('Existing story registration compatibility identity differs')

    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    if code['manifest'] != source.version or code['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current story UI assembly receipt differs')
    cache = source.prepared_path / 'native-conversion'
    managed = cache / 'inputs/Managed'
    for name, row in code['assemblies'].items():
        path = (managed / name).relative_to(ROOT).as_posix()
        if sha(read(path)) != row['decoded_sha256']:
            raise ValueError('Current story UI managed assembly differs: ' + name)
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    if sha(read(metadata)) != code['metadata_sha256']:
        raise ValueError('Current story UI metadata differs')
    code_sources = source.verify_code_files([
        source.prepared_path / 'official-code/client-source/StoryNodeRegister.cs',
        source.prepared_path / 'official-code/framework-firstpass-source/PopupWindow.cs',
    ])
    schemas = CurrentSchemas(managed)
    prefabs, originals = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native bundle union differs')
        for name, bundle in PREFABS:
            selected, evidence = extract(apk, schemas, name, bundle)
            prefabs.append(selected)
            originals.append(evidence)
    if prefabs != existing['prefabs']:
        raise ValueError('Current original story registration fields differ; migrate them explicitly')

    for path in ('scripts/bind_current_story_ui_registrations.py', 'scripts/prepare_story_ui_registrations.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/official_unity_schema.py', 'scripts/official_metadata.py',
                 'scripts/map13_native_schemas.py', 'unity/Assets/Game/Runtime/Presentation/World/NativeStoryUiBindings.cs'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Story UI source changed during extraction: ' + path)
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current story UI receipt')
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, official_code=code_sources, schemas=schemas.records, originals=originals,
        outputs=[dict(path=OUTPUT, sha256=sha(before), meta_sha256=sha(meta),
                      compatibility_manifest=existing['manifest'])],
        operation='Read each selected current prefab and preserve complete registration, raycaster and window fields and resolved hierarchy addresses. The installed data and format are identical; retain its existing runtime compatibility manifest and metadata.')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Bound three existing story UI registrations to the current original prefabs.')


if __name__ == '__main__':
    build()
