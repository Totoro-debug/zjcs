"""Prepare and record isolated Unity import/selector checks for changed tip snapshots."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from refresh_current_home_tip_source_objects import encode, sha

FIXTURE = 'scripts/fixtures/current_home_tip_graph_snapshots_validation.cs'


def prepare(work, project):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert project.parent.parent == ROOT / 'output/validation'
    assert Path(json.loads((project.parent / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (project / 'Temp/UnityLockfile').exists(), 'Do not change an open Unity validation project'
    os.utime(work, None)
    os.utime(project.parent, None)
    plan_path = work / 'home-tip-graph-snapshots-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['outputs'] and any(r['format_change'] for r in plan['outputs'])
    inputs, installed = {}, {}

    def copy(path, raw=None):
        source = ROOT / path
        if raw is None:
            raw = source.read_bytes()
            inputs[path] = sha(raw)
        target = project / path.removeprefix('unity/')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        installed[path.removeprefix('unity/')] = sha(raw)

    for row in plan['outputs']:
        raw = (work / 'staged' / row['path']).read_bytes()
        assert sha(raw) == row['sha256']
        copy(row['path'], raw)
        copy(row['path'] + '.meta')
    for path, digest in plan['inputs'].items():
        if path.endswith(('.asset', '.asset.meta')) and '/TipAddresses/' in path:
            assert sha((ROOT / path).read_bytes()) == digest
            copy(path)
    # Keep the production selector classes and their native base types exact.
    paths = subprocess.check_output(['git', 'ls-files', '-z', '--', 'unity/Assets/Game/Runtime/Official'], cwd=ROOT).decode().split('\0')
    for path in paths:
        name = Path(path).name
        if ('/HomeHudUI/HomeTipDot' in path or '/ProfessionUI/' in path and
                (name.startswith(('TipDot', 'BaseNodeInstanceInfo', 'INodeInstanceInfo', 'ProfessionGraphAssetNode')))) and path.endswith(('.cs', '.meta')):
            assert sha((project / path.removeprefix('unity/')).read_bytes()) == sha((ROOT / path).read_bytes()), ('Refresh changed validation runtime explicitly', path)
            inputs[path] = sha((ROOT / path).read_bytes())
    folder = project / 'Assets/CurrentHomeTipGraphSnapshotsValidation/Editor'
    folder.mkdir(parents=True, exist_ok=True)
    fixture = (ROOT / FIXTURE).read_bytes()
    (folder / 'CurrentHomeTipGraphSnapshotsValidation.cs').write_bytes(fixture)
    assembly = dict(name='Zjcs.CurrentHomeTipGraphSnapshotsValidation', includePlatforms=['Editor'],
        references=['Zjcs.Official.HomeHudUI', 'Zjcs.Official.ProfessionUI', 'Unity.Newtonsoft.Json'])
    (folder / 'Zjcs.CurrentHomeTipGraphSnapshotsValidation.asmdef').write_bytes(encode(assembly))
    installed['Assets/CurrentHomeTipGraphSnapshotsValidation/Editor/CurrentHomeTipGraphSnapshotsValidation.cs'] = sha(fixture)
    installed['Assets/CurrentHomeTipGraphSnapshotsValidation/Editor/Zjcs.CurrentHomeTipGraphSnapshotsValidation.asmdef'] = sha(encode(assembly))
    inputs[FIXTURE] = sha(fixture)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    cases = dict(manifest=plan['manifest'], plan_sha256=sha(plan_path.read_bytes()), outputs=plan['outputs'])
    (work / 'tip-graph-validation-cases.json').write_bytes(encode(cases))
    preparation = dict(project=project.relative_to(ROOT).as_posix(), inputs=inputs, installed=installed,
        cases_sha256=sha(encode(cases)), plan_sha256=sha(plan_path.read_bytes()))
    (work / 'tip-graph-validation-preparation.json').write_bytes(encode(preparation))
    print('Prepared actual snapshot imports:', len(plan['outputs']), 'selector-address files:', len(installed) - 12, flush=True)


def record(work):
    plan_path = work / 'home-tip-graph-snapshots-plan.json'
    plan = json.loads(plan_path.read_bytes())
    preparation = json.loads((work / 'tip-graph-validation-preparation.json').read_bytes())
    result = json.loads((work / 'tip-graph-unity-result.json').read_bytes())
    exit_info = json.loads((work / 'unity-exit.json').read_bytes())
    assert result['passed'] and exit_info['exit_code'] == 0 and exit_info['process_id'] > 0
    assert result['manifest'] == plan['manifest']
    assert result['plan_sha256'] == preparation['plan_sha256'] == sha(plan_path.read_bytes())
    assert result['snapshots'] == len(plan['outputs']) and result['node_selectors'] > 0
    assert preparation['cases_sha256'] == sha((work / 'tip-graph-validation-cases.json').read_bytes())
    for path, digest in preparation['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in preparation['installed'].items():
        assert sha((ROOT / preparation['project'] / path).read_bytes()) == digest, path
    log = (work / 'unity.log').read_text(encoding='utf-8-sig')
    assert '[Current tip graph snapshots] passed:' in log
    assert 'error CS' not in log and 'executeMethod method' not in log
    proof = dict(passed=True, manifest=plan['manifest'], plan_sha256=sha(plan_path.read_bytes()),
        exit_code=exit_info['exit_code'], inputs=preparation['inputs'], result=result,
        unity_log_sha256=sha((work / 'unity.log').read_bytes()),
        operation='Actual Unity import of the complete changed JSON payloads and production ScriptableObject selector addresses. Parse all native/managed objects, check managed-reference IDs and new payload types, and execute production selector key/clone operations against imported node addresses. These snapshots preserve original dependency data; condition evaluation remains owned by each feature.')
    (work / 'tip-graph-validation-proof.json').write_bytes(encode(proof))
    print('Recorded actual Unity snapshot/selector validation:', result, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.record:
        record(args.work.resolve())
    else:
        prepare(args.work.resolve(), args.project.resolve())
