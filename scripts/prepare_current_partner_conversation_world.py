"""Refresh existing conversation map projections from the pinned current APK."""
import argparse
import copy
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

GENERATOR = 'scripts/prepare_partner_conversation_world.py'
DATA = 'unity/Assets/Official/Partners/partner-conversation-world.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialPartnerConversationWorldAssetCatalog.cs'
RECEIPT = 'assets/reference/partner-conversation-world-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def workspace(path):
    path = path.resolve()
    assert path.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((path / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    return path


def clean(paths):
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert not dirty.intersection(paths), sorted(dirty.intersection(paths))


def stage(work):
    work = workspace(work)
    clean((DATA, DATA + '.meta', LOADER, RECEIPT, GENERATOR))
    inputs = {path: (ROOT / path).read_bytes() for path in (DATA, LOADER, RECEIPT, GENERATOR)}
    previous = json.loads(inputs[DATA])
    assert previous['manifest'] == '884_156692'
    text = inputs[GENERATOR].decode('utf-8-sig')
    edits = {
        "code = ROOT / '.tools/source-packages/current' / apk.version / 'official-code'":
            "code = apk.source.prepared_path / 'official-code'",
        "        if raw != (ROOT / '.tools/source-packages/current/884_156692/official-code' / relative).read_bytes():\n"
        "            raise ValueError('Selected map source differs: ' + relative)\n": '',
        "        source(relative)\n    maps = []":
            "        source(relative)\n    apk.source.verify_code_files([ROOT / name for name in source_hashes])\n    maps = []",
    }
    for old, new in edits.items():
        assert text.count(old) == 1
        text = text.replace(old, new)
    namespace = {'__file__': str(Path(__file__).resolve()), '__name__': 'current_conversation_world'}
    exec(compile(text, str(ROOT / GENERATOR), 'exec'), namespace)
    namespace['build'](work, install=False)
    candidate = (work / Path(DATA).name).read_bytes()
    result = json.loads(candidate)
    assert result['manifest'] == '911_156995'
    expected = copy.deepcopy(previous['maps'])
    entry = next(row for row in expected if row['id'] == 23)
    region = next(row for row in entry['regions'] if row['region'] == 103)
    assert region['maximum'] == 110
    region['maximum'] = 120
    assert result['maps'] == expected
    assert all((ROOT / path).read_bytes() == raw for path, raw in inputs.items())
    proof_path = work / Path(RECEIPT).name
    proof = json.loads(proof_path.read_bytes())
    assert proof['manifest'] == OfficialSource().version == '911_156995'
    plan = {'manifest': '911_156995', 'apk_sha256': OfficialSource().apk_sha256,
            'inputs': {path: sha(raw) for path, raw in inputs.items()},
            'metadata_sha256': sha((ROOT / (DATA + '.meta')).read_bytes()),
            'candidate_sha256': sha(candidate), 'source_proof_sha256': sha(proof_path.read_bytes()),
            'generator_sha256': sha(Path(__file__).read_bytes()),
            'changed_entry': {'map': 23, 'region': 103, 'previous': 110, 'current': 120}}
    (work / 'current-partner-conversation-world-plan.json').write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Staged eight existing conversation maps; one same-format maximum changed.')


def install(work):
    work = workspace(work)
    clean((DATA, DATA + '.meta', LOADER, RECEIPT, GENERATOR))
    plan = json.loads((work / 'current-partner-conversation-world-plan.json').read_bytes())
    assert plan['manifest'] == OfficialSource().version == '911_156995'
    assert plan['apk_sha256'] == OfficialSource().apk_sha256
    assert plan['generator_sha256'] == sha(Path(__file__).read_bytes())
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in plan['inputs'].items())
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == plan['metadata_sha256']
    candidate = (work / Path(DATA).name).read_bytes()
    proof_path = work / Path(RECEIPT).name
    assert sha(candidate) == plan['candidate_sha256'] and sha(proof_path.read_bytes()) == plan['source_proof_sha256']
    loader = (ROOT / LOADER).read_bytes()
    old = b'root["manifest"] != "884_156692"'
    assert loader.count(old) == 1
    updated_loader = loader.replace(old, old.replace(b'884_156692', b'911_156995'))
    proof = json.loads(proof_path.read_bytes())
    proof['apk_sha256'] = plan['apk_sha256']
    proof['generator'] = {'path': Path(__file__).relative_to(ROOT).as_posix(), 'sha256': plan['generator_sha256']}
    proof['historical_generator'] = {'path': GENERATOR, 'sha256': plan['inputs'][GENERATOR]}
    proof['changed_entry'] = plan['changed_entry']
    proof['installed_output_sha256'][DATA] = sha(candidate)
    proof['installed_output_sha256'][LOADER] = sha(updated_loader)
    for path, digest in proof['installed_output_sha256'].items():
        if path not in (DATA, LOADER):
            assert sha((ROOT / path).read_bytes()) == digest, path
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in plan['inputs'].items())
    (ROOT / DATA).write_bytes(candidate)
    (ROOT / LOADER).write_bytes(updated_loader)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed existing current conversation map projections.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
