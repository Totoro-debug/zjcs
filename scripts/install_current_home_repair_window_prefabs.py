"""Install the staged repair windows after actual format-change validation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from refresh_current_home_furniture_icon_prefabs import DEST, WINDOW_NAMES, WINDOW_RECEIPT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work, visual_inspected):
    assert visual_inspected, 'Inspect the actual rendered repair window captures before recording validation'
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / WINDOW_RECEIPT).exists()
    plan_path = work / 'home-repair-window-plan.json'
    proof = json.loads(plan_path.read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['windows'] and proof['generator']['sha256'] == sha((ROOT / proof['generator']['path']).read_bytes())
    outputs = proof['outputs'] + proof['pending']
    assert {r['path'] for r in outputs} == {DEST + name + '.prefab' for name in WINDOW_NAMES}
    assert all(r.get('sha256') for r in outputs) and sum(r['format_change'] for r in outputs) == 2
    validation = json.loads((work / 'current-home-repair-window-validation-inputs.json').read_bytes())
    result_raw = (work / 'current-home-repair-window-result.json').read_bytes()
    result = json.loads(result_raw)
    assert result['passed'] is True
    assert int((work / 'unity-repair-exit-code.txt').read_text().strip()) == 0
    assert validation['plan_sha256'] == sha(plan_path.read_bytes())
    project = ROOT / validation['project']
    fixture = project / 'Assets/CurrentHomeRepairWindowValidation/CurrentHomeRepairWindowValidation.cs'
    assert sha(fixture.read_bytes()) == validation['fixture_sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    owned_code = 'unity/Assets/Game/Runtime/Official/HomeUI/OfficialHomeRepairAssetCatalog.cs'
    for path, digest in {**proof['inputs'], **validation['inputs']}.items():
        assert path not in dirty or path == owned_code, ('Concurrent repair dependency edit', path)
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + proof['required_outputs']:
        path = row['path']
        assert validation['copied'][path] == row['sha256'], ('Validated payload differs', path)
        # Runtime fonts can populate their own temporary atlases; the staged
        # prefab/reference bytes themselves must remain exactly those tested.
        assert sha((project / Path(path).relative_to('unity')).read_bytes()) == row['sha256'], path
    writes = {}
    for row in outputs:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        before = (ROOT / path).read_bytes()
        assert sha(before) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        payload = (work / 'staged' / path).read_bytes()
        assert sha(payload) == row['sha256']
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        assert sha(backup.read_bytes()) == row['previous_sha256']
        writes[path] = payload
    for row in proof['required_outputs']:
        path = row['path']
        assert not (ROOT / path).exists(), ('Required dependency appeared during validation', path)
        payload = (work / 'staged' / path).read_bytes()
        assert sha(payload) == row['sha256']
        writes[path] = payload
    proof['outputs'], proof['pending'] = outputs, []
    proof['validation'] = dict(passed=True, unity_exit_code=0, visual_inspected=True,
        fixture_sha256=validation['fixture_sha256'], result_sha256=sha(result_raw),
        inputs=validation['inputs'], scope=validation['scope'],
        generator=dict(path='scripts/prepare_current_home_repair_window_validation.py',
            sha256=sha((ROOT / 'scripts/prepare_current_home_repair_window_validation.py').read_bytes())))
    proof['installer'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes()))
    proof['operation'] = ('Replace only the three existing native repair UI prefabs, preserving local GUIDs and matching object IDs. '
        'Use complete current native fields and current dependencies, retaining the verified Wwise event to AudioClip adaptation. '
        'Remove bloom components absent from current native component lists. Actual isolated Unity play mode, simulated pointer and rendered views cover the changed-format windows. '
        'The existing same-format property row is consumed as required by that flow. No unused furniture or audio media conversion.')
    for path, payload in writes.items():
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    (ROOT / WINDOW_RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current native repair window prefabs:', len(outputs), 'required dependency files:', len(proof['required_outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--visual-inspected', action='store_true')
    args = parser.parse_args()
    install(args.work.resolve(), args.visual_inspected)
