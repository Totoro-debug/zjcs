"""Install the reviewed current shared-interaction projection after live checks."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

TARGET = 'unity/Assets/Game/Resources/World/Mainline/interactions.json'
RECEIPT = 'assets/reference/official-map/current-shared-mainline-interactions-source-manifest.json'
EDITS = {
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineMapStaminaService.cs':
        (b'data?.manifest != "884_156692"', b'data?.manifest != "911_156995"'),
    'unity/Assets/Game/Runtime/Offline/Progression/OfficialHeroStatueProperties.cs':
        (b'data?.manifest != "884_156692"', b'data?.manifest != "911_156995"'),
    'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs':
        (b'"World/Mainline/interactions", string interactionManifest = "884_156692"',
         b'"World/Mainline/interactions", string interactionManifest = "911_156995"'),
    'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs':
        (b'string[] interaction = { "884_156692", "884_156692", "884_156692", "884_156692", "884_156692", "884_156692", "884_156692" };',
         b'string[] interaction = { "911_156995", "911_156995", "884_156692", "884_156692", "884_156692", "911_156995", "884_156692" };'),
}


def main(work, map11):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    stage = work / 'shared-mainline-interactions-current-stage'
    plan = json.loads((stage / 'plan.json').read_bytes())
    source = OfficialSource()
    assert source.version == plan['manifest'] and source.apk_sha256 == plan['apk_sha256']
    assert plan['validation_required'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    candidate = (stage / 'interactions.json').read_bytes()
    assert sha(candidate) == plan['output']['sha256']
    assert sha((ROOT / TARGET).read_bytes()) == plan['output']['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == plan['output']['meta_sha256']
    snapshot = work / 'source' / TARGET
    assert sha(snapshot.read_bytes()) == plan['output']['sha256']
    map10 = work / 'current-shared-interactions-map-10-c6877dd1a03f431a8ac7d081d13f5566'
    map11 = Path(map11).resolve()
    assert map11.parent == work and map11.name.startswith('current-shared-interactions-map-11-')
    assert (map10 / 'passed.txt').read_text().startswith('Map10 common gathering')
    assert (map11 / 'passed.txt').read_text().startswith('Map11 common regions')
    for folder in (map10, map11):
        assert not (folder / 'failed.txt').exists()
    for folder, names in ((map10, ('map-10-hud', 'map-10-gathering-award', 'map-10-gathering-cold')),
                          (map11, ('map-11-hud', 'map-11-goddess', 'map-11-hero-first-reward',
                                   'map-11-stamina-gold-award', 'map-11-explore-confirm-first',
                                   'map-11-region-fog-cold', 'map-11-gathering-award', 'map-11-common-switch',
                                   'map-11-public-wheat-award', 'map-11-public-wheat-second',
                                   'map-11-public-material-award', 'map-11-public-material-second'))):
        for name in names:
            assert (folder / (name + '.png')).is_file(), (folder, name)
    rule_log = (work / 'current-shared-interactions-editor-c3276220fb184b8f842ce5de3017d423/editor.log').read_text(encoding='utf8', errors='replace')
    for phrase in ('Shared interaction catalog validation passed:', 'Offline mainline progress validation passed:',
                   'Map stamina validation passed:'):
        assert phrase in rule_log, phrase
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    updates = []
    shared = {'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs',
              'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs'}
    for path, (old, new) in EDITS.items():
        if path not in shared:
            assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert raw.count(old) == 1
        snapshot_raw = (work / 'source' / path).read_bytes()
        assert snapshot_raw.count(new) == 1
        updated = raw.replace(old, new)
        updates.append((path, raw, updated))
    plan['installed'] = True
    plan['format_changed'] = True
    plan['bindings'] = [dict(path=path, before=sha(before), sha256=sha(after)) for path, before, after in updates]
    plan['installer'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes()))
    plan['operation'] = 'Install only the already present shared interaction identities and existing level-number row from the fixed current source; preserve the Unity resource identity, official ordering and the other maps’ own version bindings.'
    for path, before, after in updates:
        assert (ROOT / path).read_bytes() == before
    assert sha((ROOT / TARGET).read_bytes()) == plan['output']['previous_sha256']
    (ROOT / TARGET).write_bytes(candidate)
    for path, before, after in updates:
        assert (ROOT / path).read_bytes() == before
        (ROOT / path).write_bytes(after)
        assert (ROOT / path).read_bytes() == after
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current shared mainline interaction resources.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--map11', type=Path, required=True)
    args = parser.parse_args()
    main(args.work, args.map11)
