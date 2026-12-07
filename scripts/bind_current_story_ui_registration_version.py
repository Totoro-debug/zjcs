"""Synchronize the compatibility version of already-current story registrations."""
import argparse
import json
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_story_ui_registrations import PREFABS, extract
from refresh_current_home_tip_source_objects import encode, sha

PROOF = 'assets/reference/official-map/current-story-ui-registration-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-story-ui-registration-version-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/StoryUI/native-registrations.json'
CONSUMER = 'unity/Assets/Game/Runtime/Presentation/World/NativeStoryUiBindings.cs'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-ui-registration-version-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    assert source.version == '911_156995'
    proof = json.loads(read(PROOF))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    previous, = proof['outputs']
    assert previous['path'] == TARGET and previous['compatibility_manifest'] == '884_156692'
    for path, digest in proof['inputs'].items():
        assert sha(read(path)) == digest, path
    for path, digest in proof['official_code'].items():
        assert sha(read(path)) == digest, path
    before, meta, consumer, consumer_meta = read(TARGET), read(TARGET + '.meta'), read(CONSUMER), read(CONSUMER + '.meta')
    assert sha(before) == previous['sha256'] and sha(meta) == previous['meta_sha256']
    old = json.loads(before)
    assert old['manifest'] == previous['compatibility_manifest'] and len(old['prefabs']) == len(PREFABS) == 3
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    prefabs, originals = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name, bundle in PREFABS:
            selected, evidence = extract(apk, schemas, name, bundle)
            prefabs.append(selected)
            originals.append(evidence)
    assert prefabs == old['prefabs'] and originals == proof['originals']
    assert before.count(b'884_156692') == 1 and consumer.count(b'"884_156692"') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current_consumer = consumer.replace(b'"884_156692"', b'"911_156995"')
    current = json.loads(payload)
    current['manifest'] = old['manifest']
    assert current == old
    for path in ('official-source.json', 'scripts/prepare_story_ui_registrations.py',
                 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / Path(TARGET).name).write_bytes(payload)
    (folder / Path(CONSUMER).name).write_bytes(current_consumer)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                existing_current_proof=dict(path=PROOF, sha256=inputs[PROOF]), originals=originals,
                format_changed=False, outputs=[
                    dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)),
                    dict(path=CONSUMER, previous_sha256=sha(consumer), sha256=sha(current_consumer),
                         meta_sha256=sha(consumer_meta))],
                operation='Re-read all three current native prefab registrations and verify the existing current-source receipt. Keep the identical registration data and metadata while synchronizing the stored and consumed version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged version synchronization for three current story UI registrations.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-ui-registration-version-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        payload = (folder / Path(row['path']).name).read_bytes()
        assert sha(payload) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current story UI registration version and gate.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
