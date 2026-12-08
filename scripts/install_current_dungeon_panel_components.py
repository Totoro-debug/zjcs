"""Install authenticated existing panel projections after isolated Unity review."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource

RECEIPT = 'assets/reference/dungeon-ui/current-panel-components-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'dungeon-panel-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed']
    result_raw = (work / 'dungeon-panel-result.json').read_bytes()
    result = json.loads(result_raw)
    assert result['passed'] and not result['error']
    review = json.loads((work / 'dungeon-panel-visual-review.json').read_bytes())
    assert review['passed']
    launch = json.loads((work / 'dungeon-panel-launch.json').read_text(encoding='utf-8-sig'))
    desktop = Path(launch['StatusPath']).resolve()
    assert desktop.parent == work
    state = json.loads(desktop.read_text(encoding='utf-8-sig'))
    assert state['Phase'] == 'completed' and state['ExitCode'] == 0
    assert state['Desktop'] == state['CurrentDesktop'] != state['InputDesktop']
    assert state['Desktop'] == launch['Desktop'] and state['WorkerId'] == launch['WorkerId']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    rows, prior = [], []
    for item in plan['items']:
        row = item['output']
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        before = (ROOT / path).read_bytes()
        candidate = (work / (item['name'] + '-candidate.prefab')).read_bytes()
        assert sha(before) == row['previous_sha256'] and sha(candidate) == row['sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        tested = work / 'world-unity' / path.removeprefix('unity/')
        assert sha(tested.read_bytes()) == row['sha256']
        assert (work / 'world-unity/Assets/Editor/CurrentDungeonPanelValidation.cs').read_bytes() == (ROOT / 'scripts/fixtures/current_dungeon_panel_validation.cs').read_bytes()
        image = work / (item['name'] + '.png')
        assert sha(image.read_bytes()) == review['images'][image.name]
        rows.append(dict(path=path, sha256=row['sha256'], meta_sha256=row['meta_sha256'],
            current_source=item['current_source'], format_changed=True,
            removed_native=item['removed_native'], removed_local_file_id=item['removed_local_file_id']))
        prior.append(dict(path=path, sha256=row['previous_sha256'], historical_source=item['historical_source']))
    assert len(rows) == 3
    for item in plan['items']:
        (ROOT / item['output']['path']).write_bytes((work / (item['name'] + '-candidate.prefab')).read_bytes())
    replaced = {r['path'] for r in rows}
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        inputs={p: h for p, h in plan['inputs'].items() if p not in replaced},
        previous_outputs=prior, native_comparison=plan['items'], outputs=rows,
        validation=dict(passed=True, result_sha256=sha(result_raw), plan_sha256=sha(plan_raw),
            fixture_sha256=sha((ROOT / 'scripts/fixtures/current_dungeon_panel_validation.cs').read_bytes()),
            visual_review=review,
            scope='Isolated Unity import and Play Mode rendering, native Button dispatch, ScrollRect drag and hide/reopen lifecycle of installed panel projections. Existing disabled official DLL consumers remain independent; this does not certify their gameplay controllers.'),
        operation='Apply only the current official removal of UIBloomGroup to three installed historical dungeon/arena panels. Full native graph comparison distinguishes external-reference reindexing from field changes. Preserve all remaining fields, local object IDs, metadata and loading paths; dependency assets and gameplay code retain separate provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed three current panel component projections.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
