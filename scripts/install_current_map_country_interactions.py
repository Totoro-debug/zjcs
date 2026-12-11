"""Install one existing map interaction projection from current official tables."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import OfficialSource

ROOT = Path(__file__).resolve().parent.parent
PROFILE = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def install(work, number, result, stage_work=None):
    work = work.resolve()
    stage_work = (stage_work or work).resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert stage_work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((stage_work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = stage_work / 'mainline-interaction-maps-current-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == OfficialSource().version
    output = next(row for row in plan['outputs'] if row['mapClassId'] == number)
    if output['format_changed']:
        assert result is not None
        result = result.resolve()
        assert result.is_relative_to(work) and result.is_dir()
        assert (result / 'passed.txt').is_file() and not (result / 'failed.txt').exists()
        for suffix in ('award', 'refreshed', 'second'):
            assert (result / f'map-{number}-country-material-{suffix}.png').is_file()
    receipt = f'assets/reference/official-map/current-map{number}-interactions-source-manifest.json'
    assert not (ROOT / receipt).exists()
    inputs = {p: v for p, v in plan['inputs'].items() if not p.startswith('unity/Assets/Game/Resources/Map') or p.startswith(f'unity/Assets/Game/Resources/Map{number}/')}
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    data = (folder / output['staged']).read_bytes()
    assert sha(data) == output['sha256'] and sha((ROOT / output['path']).read_bytes()) == output['previous_sha256']
    assert sha((ROOT / (output['path'] + '.meta')).read_bytes()) == output['meta_sha256']
    if output['format_changed']:
        assert (work / 'source' / output['path']).read_bytes() == data
    profile = (ROOT / PROFILE).read_text(encoding='utf8')
    assert f'interactionResource: "Map{number}/interactions"' in profile
    bindings = [dict(path=PROFILE, mapClassId=number, interactionResource=f'Map{number}/interactions')]
    installer = 'scripts/install_current_map_country_interactions.py'
    inputs[installer] = sha((ROOT / installer).read_bytes())
    source = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'],
        inputs=inputs, templates=plan['templates'], tables=plan['tables'], output=output,
        bindings=bindings, format_changed=output['format_changed'],
        operation='Replace only existing map interaction identities with the current selected source. Preserve row order, identity, all unchanged tables and resource metadata; current empty area labels retain their native null representation. Use the existing map resource path; do not add runtime version gates.')
    (ROOT / output['path']).write_bytes(data)
    (ROOT / receipt).write_bytes((json.dumps(source, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode())
    print('Installed current interactions for Map', number)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--map', required=True, type=int, choices=(12, 13, 14, 16))
    parser.add_argument('--result', type=Path)
    parser.add_argument('--stage-work', type=Path)
    args = parser.parse_args()
    install(args.work, args.map, args.result, args.stage_work)
