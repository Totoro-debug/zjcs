"""Install the changed-format map/area tables after isolated native-query validation."""
import argparse
import json
from pathlib import Path

from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/official-map/current-map14-display-tables-source-manifest.json'


def install(work):
    assert work.parent == ROOT / 'output/validation'
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'display-tables-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['generator_sha256'] == sha((ROOT / 'scripts/stage_current_map14_display_tables.py').read_bytes())
    result_raw = (work / 'display-tables-passed.json').read_bytes()
    result = json.loads(result_raw)
    assert result['completed'] and result['all_native_rows'] and result['query_scope_reopen']
    assert result['plan_sha256'] == sha(plan_raw)
    assert result['expected_sha256'] == sha((work / 'display-tables-expected.json').read_bytes())
    launch = json.loads((work / 'launch.json').read_text('utf-8-sig'))
    status_raw = Path(launch['StatusPath']).read_bytes()
    status = json.loads(status_raw.decode('utf-8-sig'))
    assert status['Phase'] == 'completed' and status['ExitCode'] == 0
    assert status['WorkerId'] == launch['WorkerId'] and status['CurrentDesktop'] == launch['Desktop']
    assert status['CurrentDesktop'] != status['InputDesktop']
    log = (work / 'unity-tables.log').read_bytes()
    assert b'CURRENT_DISPLAY_TABLES_PASS' in log
    inputs = plan['inputs']
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Source changed after validation', path)
    tested_code = {}
    for tested in (work / 'world-unity/Assets/Game/Runtime').rglob('*'):
        if not tested.is_file() or tested.suffix not in ('.cs', '.asmdef', '.asmref'):
            continue
        path = 'unity/' + tested.relative_to(work / 'world-unity').as_posix()
        assert tested.read_bytes().replace(b'\r\n', b'\n') == (ROOT / path).read_bytes().replace(b'\r\n', b'\n'), path
        tested_code[path] = sha(tested.read_bytes())
    payloads = []
    for row in plan['outputs']:
        target = ROOT / row['path']
        assert sha(target.read_bytes()) == row['previous_sha256']
        assert sha(Path(str(target) + '.meta').read_bytes()) == row['meta_sha256']
        data = (work / 'staged' / row['path']).read_bytes()
        assert sha(data) == row['sha256']
        tested = work / 'world-unity' / row['path'].removeprefix('unity/')
        assert tested.read_bytes() == data
        payloads.append((target, data))
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=plan['outputs'],
        format_changed=True, generator_sha256=sha(Path(__file__).read_bytes()), stage_generator_sha256=plan['generator_sha256'],
        tested_runtime_code=tested_code,
        validation=dict(result=result, result_sha256=sha(result_raw), plan_sha256=sha(plan_raw),
            log_sha256=sha(log), isolated_exit_sha256=sha(status_raw),
            scope='Unity import/compile and Play Mode: full native table field comparison, actual Map14 map/area parser queries, missing rows, scope disposal/reopen and global loader preservation. No map rendering, placement, battle or user save changes.'),
        operation='Replace only the two already installed raw display tables using current official Luban constructors and the existing current Console assembly. Synchronize both exact catalog loading hashes and current provenance; original metadata/GUIDs and Resources paths retained. Format changes were validated before installation; unused tables are not converted.')
    assert (work / 'display-tables-plan.json').read_bytes() == plan_raw
    for target, data in payloads:
        target.write_bytes(data)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed validated current map/area tables and synchronized their loading catalog.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
