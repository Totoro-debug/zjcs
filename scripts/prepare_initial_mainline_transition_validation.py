"""Add the actual initial-story transition to an owned rendered player snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import work_directory
from prepare_home_story_player_rendering_validation import sync


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work, project):
    work, project = work_directory(work), project.resolve()
    if project.parent != work or not project.name.startswith('home-player-unity-'):
        raise ValueError('An owned rendered player project is required')
    proof_path = ROOT / 'assets/reference/character-creation/initial-mainline-transition-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    for relative, digest in {**proof['inputs'], **proof['outputs']}.items():
        if sha(ROOT / relative) != digest:
            raise ValueError('Original transition validation input changed: ' + relative)
    manifest = project / 'snapshot-inputs.json'
    fixture = ROOT / 'scripts/fixtures/initial_mainline_transition_validation.cs'
    destination = project / 'Assets/Editor/InitialMainlineTransitionValidation.cs'
    records = json.loads(manifest.read_bytes())
    key = fixture.relative_to(ROOT).as_posix()
    if key in records:
        if sha(destination) != records.pop(key):
            raise ValueError('Preserve independently changed transition validation fixture')
        manifest.write_text(json.dumps(records, indent=2), encoding='utf8')
    sync(work, project, ['Zjcs.Official.StoryTransitions'])
    records = json.loads(manifest.read_bytes())
    assets = {relative: digest for relative, digest in {**proof['inputs'], **proof['outputs']}.items()
        if relative.startswith('unity/Assets/')}
    for relative, digest in assets.items():
        path = ROOT / relative
        target = project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        if sha(path) != digest or sha(target) != digest:
            raise ValueError('Original transition source or copied resource changed: ' + relative)
        records[relative] = digest
    digest = sha(fixture)
    shutil.copyfile(fixture, destination)
    if sha(fixture) != digest or sha(destination) != digest:
        raise ValueError('Original transition fixture changed during preparation')
    records[key] = digest
    for relative, digest in records.items():
        if sha(ROOT / relative) != digest:
            raise ValueError('Rendered transition snapshot input changed before completion: ' + relative)
    manifest.write_text(json.dumps(records, indent=2), encoding='utf8')
    print('Prepared actual original transition rendering:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.workspace, args.project)
