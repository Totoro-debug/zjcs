"""Install the current original NPC inputs after the coupled shared map migration."""
from official_source import current_version
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/current-partner-npc-runtime-source-manifest.json'
SHARED = 'assets/reference/official-map/current-shared-map-resources-source-manifest.json'


def install(work, shared_work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    shared = json.loads((ROOT / SHARED).read_bytes())
    assert shared['manifest'] == current_version() and shared['validation']['completed']
    plan_path = work / 'current-npc-resource-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['manifest'] == current_version()
    assert sha((shared_work / 'complete-shared-resource-plan.json').read_bytes()) == plan['shared_resource_plan_sha256']
    runtime = Path((work / 'runtime-workspace.txt').read_text('utf-8-sig').strip())
    terminal_path = runtime / 'npc-exit.json'
    terminal = json.loads(terminal_path.read_bytes())
    assert terminal['exit_code'] == 0 and Path(terminal['project']).resolve() == (runtime / 'npc-unity').resolve()
    result_path = runtime / 'npc-runtime-result.json'
    result = json.loads(result_path.read_bytes())
    assert result['success'] and not result['error'] and result['rows']
    validation_path = runtime / 'npc-validation-inputs.json'
    validation = json.loads(validation_path.read_bytes())
    assert validation['plan_sha256'] == sha(plan_path.read_bytes())
    for name, digest in validation['files'].items():
        assert sha((runtime / 'npc-unity' / name).read_bytes()) == digest, ('Validated NPC input changed', name)
    fixture = validation['fixture']
    assert sha((ROOT / fixture['path']).read_bytes()) == fixture['sha256']
    expected = json.loads((work / 'npc-runtime-expected.json').read_bytes())
    assert sorted({row['npc'] for row in result['rows']}) == expected['combat_npc_classes']
    counts = Counter(row['npc'] for row in result['rows'])
    assert len(set(counts.values())) == 1 and min(counts.values()) >= 3
    inputs = dict(plan['inputs'])
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('NPC preparation input changed', name)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for row in plan['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent NPC edit', path)
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], ('NPC resource preimage changed', path)
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256'], path
        assert sha((runtime / 'npc-unity' / Path(path).relative_to('unity')).read_bytes()) == row['sha256'], path
    changed = [row for row in plan['outputs'] if row['sha256'] != row['previous_sha256']]
    backup = work / 'installed-preimages'
    assert not (backup / 'completed.json').exists()
    for row in changed:
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / row['path']).read_bytes())
        assert sha(target.read_bytes()) == row['previous_sha256']
    (backup / 'completed.json').write_bytes(encode(dict(resources=changed)))
    for row in changed:
        target = ROOT / row['path']
        assert sha(target.read_bytes()) == row['previous_sha256']
        target.write_bytes((work / 'staged' / row['path']).read_bytes())
    outputs, bindings = [], []
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        if row['path'].endswith('.cs'):
            bindings.append(dict(installed_path=row['path'], installed_sha256=row['sha256'],
                previous_sha256=row['previous_sha256'], meta_sha256=row['meta_sha256'], scope=row['scope']))
        else:
            outputs.append(row)
    tests = [dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))
        for path in (terminal_path, result_path, validation_path)]
    inputs[SHARED] = sha((ROOT / SHARED).read_bytes())
    inputs['scripts/install_current_partner_npc_resources.py'] = sha(Path(__file__).read_bytes())
    proof = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=inputs,
        outputs=outputs, bindings=bindings, source_identity_adaptation=plan['source_identity_adaptation'],
        validation=dict(completed=True, projections=len(result['rows']), play_mode=True, tests=tests,
            fixture=fixture, scope='All current combat NPC projections over selected levels/ranks, original 8402 golden result, map/NPC assembly coexistence, multiple owners, invalid inputs and reload.'),
        operation='Replace only installed NPC runtime inputs: current original Console/Framework assemblies retargeted to their existing isolated identities, the unchanged requested LiteDB publisher binary, and the existing fourteen raw Luban tables. Preserve paths/GUIDs. Retain all original type/field/method IL except the existing Windows raw-file path binding. Update the existing NPC catalog and source guard; reuse the separately refreshed shared property binary. No new NPC presentation resources are converted.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current original NPC resources:', len(outputs), 'partial source bindings:', len(bindings), 'changed files:', len(changed), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--shared-work', type=Path, required=True)
    args = parser.parse_args()
    install(args.work.resolve(), args.shared_work.resolve())
