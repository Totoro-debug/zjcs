"""Attach the successful scoped Unity run to the current trap Mesh receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_grid_trap_mesh import RECEIPT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and (work / '.zjcs-validation.json').is_file()
    target = ROOT / RECEIPT
    receipt_raw = target.read_bytes()
    receipt = json.loads(receipt_raw)
    assert receipt['validation']['status'] == 'pending'
    result_raw = (work / 'current-grid-trap-mesh-result.json').read_bytes()
    result = json.loads(result_raw)
    assert result['passed'] and result['vertices'] > 0 and result['indices'] > 0
    assert result['maxParticles'] > 0 and result['visiblePixels'] > 20
    log_raw = (work / 'unity.log').read_bytes()
    assert b'Current trap Mesh scoped integration completed.' in log_raw
    assert b'Current trap Mesh import, native vertex buffers, original playable/particle render and pool cleanup passed:' in log_raw
    assert b'Scripts have compiler errors.' not in log_raw and b'InvalidOperationException:' not in log_raw
    proof = json.loads((work / 'current-grid-trap-validation-input.json').read_bytes())
    for row in [proof['mesh'], proof['fixture'], *proof['supplemental_runtime_inputs']]:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in receipt['inputs'] + [receipt['generator']]:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    project = work / 'movement-effects-unity'
    for row in receipt['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((project / row['path'].removeprefix('unity/')).read_bytes()) == row['sha256']
    assert (project / 'Assets/Game/Editor/BattleStatusPlayables/CurrentTrapMeshValidation.cs').read_bytes() == (ROOT / proof['fixture']['path']).read_bytes()
    screenshot = (work / 'current-grid-trap-mesh.png').read_bytes()
    preparer = 'scripts/prepare_current_grid_trap_mesh_validation.py'
    recorder = 'scripts/record_current_grid_trap_mesh_validation.py'
    receipt['validation'] = dict(required=True, status='passed', mode='Unity Editor PlayMode on D3D11; hidden, muted, isolated application identity',
        scope=proof['scope'], result=result, result_sha256=sha(result_raw), log_sha256=sha(log_raw),
        screenshot_sha256=sha(screenshot), fixture=proof['fixture'], supplemental_runtime_inputs=proof['supplemental_runtime_inputs'],
        preparer=dict(path=preparer, sha256=sha((ROOT / preparer).read_bytes())),
        recorder=dict(path=recorder, sha256=sha((ROOT / recorder).read_bytes())))
    assert target.read_bytes() == receipt_raw
    target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recorded successful current trap Mesh validation:', result, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    record(parser.parse_args().work)
