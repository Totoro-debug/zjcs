"""Install one existing map interaction projection from current official tables."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
PROFILE = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs'
VALIDATION = 'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs'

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
    assert plan['manifest'] == '911_156995'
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
    patches = {}
    profile = (ROOT / PROFILE).read_bytes()
    old = f'interactionResource: "Map{number}/interactions", interactionManifest: "884_156692"'.encode()
    new = f'interactionResource: "Map{number}/interactions", interactionManifest: "911_156995"'.encode()
    assert profile.count(old) == 1
    if output['format_changed']:
        assert (work / 'source' / PROFILE).read_bytes().count(new) == 1
    patches[PROFILE] = (profile, profile.replace(old, new))
    validation = (ROOT / VALIDATION).read_bytes()
    pattern = rb'string\[\] interaction = \{ ([^\r\n]+) \};'
    match, = list(re.finditer(pattern, validation))
    values = match.group(1).split(b', ')
    assert len(values) == 7 and values[number - 10] == b'"884_156692"'
    values[number - 10] = b'"911_156995"'
    changed = validation[:match.start(1)] + b', '.join(values) + validation[match.end(1):]
    if number == 16:
        old_assertion = b'whaleIsland.InteractionManifest != "884_156692"'
        new_assertion = b'whaleIsland.InteractionManifest != "911_156995"'
        assert changed.count(old_assertion) == 1
        changed = changed.replace(old_assertion, new_assertion)
    patches[VALIDATION] = (validation, changed)
    bindings = [dict(path=p, previous_sha256=sha(a), sha256=sha(b)) for p, (a, b) in patches.items()]
    if number == 16:
        # Other maps may have independent, uncommitted edits in these files.
        # Describe this map's binding instead of certifying their whole content.
        bindings = [dict(path=PROFILE, mapClassId=16, interactionResource='Map16/interactions',
                         interactionManifest=plan['manifest']),
                    dict(path=VALIDATION, mapClassId=16, interactionManifest=plan['manifest'])]
    installer = 'scripts/install_current_map_country_interactions.py'
    inputs[installer] = sha((ROOT / installer).read_bytes())
    source = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'],
        inputs=inputs, templates=plan['templates'], tables=plan['tables'], output=output,
        bindings=bindings, format_changed=output['format_changed'],
        operation='Replace only existing map interaction identities with the current selected source. Preserve row order, identity, all unchanged tables and resource metadata; current empty area labels retain their native null representation. Synchronize only this map version gate and its editor assertion.')
    for path, (old_data, _) in patches.items():
        assert (ROOT / path).read_bytes() == old_data
    for path, (_, new_data) in patches.items():
        (ROOT / path).write_bytes(new_data)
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
