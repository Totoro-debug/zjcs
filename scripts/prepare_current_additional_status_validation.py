"""Prepare the real managed status lifecycle with only the selected staged update."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from prepare_battle_grid_entity_validation import prepare as prepare_base


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work, refresh=False):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    project = work / 'movement-effects-unity'
    processes = subprocess.check_output(['powershell', '-NoProfile', '-Command',
        'Get-CimInstance Win32_Process -Filter "Name = \'Unity.exe\'" | Select-Object -ExpandProperty CommandLine'], text=True)
    assert str(project).lower() not in processes.lower().replace('/', '\\'), 'Stop the owned editor first'
    if project.exists():
        assert refresh, 'Use --refresh to update this owned fixture after the editor exits'
    else:
        prepare_base(work)
    # Git archives carry LFS pointers. Use the installed dependency bytes.
    for name in ('unity/Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll',
                 'unity/Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll.meta'):
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    runtime = []
    for name in ('unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs',
                 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs.meta'):
        source = ROOT / name
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        runtime.append(dict(path=name, sha256=sha(source), compiled=target.relative_to(ROOT).as_posix(), compiled_sha256=sha(target)))
    for folder in ('Official/BattleStatusPlayables', 'Official/EntityLifecycle', 'Official/EntityViews',
                   'Official/EntityActions', 'Official/BattleSkillPlayables', 'Official/BattleGridItemEntities',
                   'Official/StoryPlayableManager', 'Offline/World/NativeMap14EntityLifecycle'):
        source = ROOT / 'unity/Assets/Game/Runtime' / folder
        for path in source.rglob('*'):
            if not path.is_file():
                continue
            target = project / path.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            runtime.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path),
                compiled=target.relative_to(ROOT).as_posix(), compiled_sha256=sha(target)))
    plan_path = work / 'additional-statuses-installation-plan.json'
    plan = json.loads(plan_path.read_bytes())
    outputs = []
    for row in plan['outputs']:
        source = work / 'staged' / row['path']
        assert sha(source) == row['sha256']
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        outputs.append(dict(path=target.relative_to(ROOT).as_posix(), sha256=sha(target)))
    editor = project / 'Assets/Game/Editor/BattleStatusPlayables'
    fixture = ROOT / 'scripts/fixtures/current_additional_status_validation.cs'
    shutil.copy2(fixture, editor / 'CurrentAdditionalStatusValidation.cs')
    main = editor / 'OfficialBattleStatusPlayableAcceptance.cs'
    shutil.copy2(ROOT / 'unity/Assets/Game/Editor/BattleStatusPlayables/OfficialBattleStatusPlayableAcceptance.cs', main)
    text = main.read_text('utf-8-sig')
    before = 'IEnumerator steps = SessionState.GetBool(Key + ".flameSoul", false)\n                    ? scope.FlameSoulSteps() : scope.Steps();'
    assert text.count(before) == 1, 'Review the current validation wrapper'
    text = text.replace(before, 'IEnumerator steps = scope.CurrentAdditionalStatusSteps();')
    main.write_text(text, encoding='utf-8')
    definition = editor / 'Zjcs.Editor.BattleStatusPlayables.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | {
        'Zjcs.Offline.World.NativeMap14EntityLifecycle', 'Zjcs.Official.EntityActions'})
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    # Record the complete compilation inputs, not just the changed prefab.
    files = {path.relative_to(ROOT).as_posix(): sha(path) for folder in ('Assets', 'Packages', 'ProjectSettings')
        for path in (project / folder).rglob('*') if path.is_file()}
    proof = dict(plan=dict(path=plan_path.relative_to(ROOT).as_posix(), sha256=sha(plan_path)),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__))),
        fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=sha(fixture)),
        files=files, runtime=runtime, outputs=outputs,
        source_views=dict(path=(work / 'current-managed-views.json').relative_to(ROOT).as_posix(), sha256=sha(work / 'current-managed-views.json')))
    (work / 'additional-status-validation-inputs.json').write_bytes((json.dumps(proof, indent=2) + '\n').encode())
    (work / 'current-additional-status-result.json').write_text('{"passed":false,"pending":true}\n', encoding='utf-8')
    exit_path = work / 'unity-exit-code.txt'
    if exit_path.exists():
        exit_path.unlink()
    print('Prepared actual current status lifecycle:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    prepare(args.work, args.refresh)
