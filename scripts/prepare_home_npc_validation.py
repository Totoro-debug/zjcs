"""Add original Home NPC assets and shared modules to an owned render snapshot."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_home_story_player_rendering_validation import MODULE_ROOTS, code_inputs, is_code, sha, verify_code
from validation_assemblies import resolve_runtime_modules, stage_runtime_modules


def prepare(work, project):
    work, project = work.resolve(), project.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file() or project.parent != work:
        raise ValueError('Owned existing render snapshot required')
    manifest_path = project / 'snapshot-inputs.json'
    records = json.loads(manifest_path.read_bytes())
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    roots = MODULE_ROOTS + ['Zjcs.Offline.NativeSpine', 'Zjcs.Official.HomeFurniture',
        'Zjcs.Official.StoryAttachment', 'Zjcs.Official.StoryAnimation', 'Zjcs.Official.StoryTransitions',
        'Zjcs.Official.StoryFollowBone', 'Zjcs.Offline.World.MainlineStoryPlayables']
    modules, selected, _ = resolve_runtime_modules(runtime, roots)
    before = code_inputs(runtime, modules, selected)
    stage_runtime_modules(project, runtime, roots)
    records = {key: value for key, value in records.items() if not (key.startswith('unity/Assets/Game/Runtime/') and is_code(key))}
    records.update(verify_code(project, runtime, modules, selected, before))
    proof = json.loads((ROOT / 'assets/reference/home-npc-models-source-manifest.json').read_bytes())
    portal_proof = ROOT / 'assets/reference/home-npc-story-playables-source-manifest.json'
    assets = {**proof['outputs'], **{key: value for key, value in proof['inputs'].items()
        if key.startswith('unity/Assets/') and not is_code(key)}}
    if portal_proof.is_file():
        portals = json.loads(portal_proof.read_bytes())
        assets.update(portals['outputs'])
        for key, expected in portals['inputs'].items():
            if sha(ROOT / key) != expected:
                raise ValueError('Original NPC portal source changed: ' + key)
    retired = [key for key in records if key.startswith('unity/Assets/Official/Home/NpcModels/') and key not in assets]
    for key in retired:
        target = project / (ROOT / key).relative_to(ROOT / 'unity')
        if sha(target) != records[key]:
            raise ValueError('Preserve independently changed retired snapshot resource: ' + key)
        target.unlink()
        del records[key]
    sdk = ROOT / 'unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonMecanim.cs'
    assets[sdk.relative_to(ROOT).as_posix()] = sha(sdk)
    for key, expected in assets.items():
        path = ROOT / key
        if sha(path) != expected:
            raise ValueError('Native NPC source changed: ' + key)
        target = project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        if key in records and target.is_file() and sha(target) != records[key]:
            raise ValueError('Preserve independently changed snapshot asset: ' + key)
        shutil.copyfile(path, target)
        if sha(target) != expected or sha(path) != expected:
            raise ValueError('Native NPC snapshot changed during copy: ' + key)
        records[key] = expected
    fixture = ROOT / 'scripts/fixtures/home_npc_native_validation.cs'
    destination = project / 'Assets/Validation/HomeNpc'
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(fixture, destination / 'HomeNpcNativeRunner.cs')
    (destination / 'HomeNpcNativeValidation.asmdef').write_text(json.dumps(dict(name='HomeNpcNativeValidation',
        references=sorted(selected | {'spine-unity', 'spine-csharp', 'Unity.ugui',
        'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'}))), 'utf8')
    (project / 'Assets/Editor/Validation.asmdef').write_text(json.dumps(dict(name='HomeNativePlayerValidation',
        includePlatforms=['Editor'], references=sorted(selected | {'Unity.ugui', 'Unity.TextMeshPro',
        'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'}))), 'utf8')
    records[fixture.relative_to(ROOT).as_posix()] = sha(fixture)
    manifest_path.write_text(json.dumps(records, indent=2), 'utf8')
    print('Staged original Home NPC render validation:', len(selected), 'shared modules', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.workspace, args.project)
