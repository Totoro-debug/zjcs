"""Stage current darkness status with the real formal playback and native renderer."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from prepare_current_hud_images_validation import copy_asset_closure


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work, base_work, refresh=False):
    work, base_work = work.resolve(), base_work.resolve()
    for directory in (work, base_work):
        assert directory.parent == ROOT / 'output/validation'
        marker = json.loads((directory / '.zjcs-validation.json').read_bytes())
        assert Path(marker['repository']).resolve() == ROOT
    project, base = work / 'movement-effects-unity', base_work / 'movement-effects-unity'
    assert base.is_dir() and base != project
    processes = subprocess.check_output(['powershell', '-NoProfile', '-Command',
        'Get-CimInstance Win32_Process -Filter "Name = \'Unity.exe\'" | Select-Object -ExpandProperty CommandLine'], text=True).lower().replace('/', '\\')
    assert str(base).lower() not in processes and str(project).lower() not in processes, 'Stop the owned editors first'
    if project.exists():
        assert refresh, 'Use --refresh only after this owned editor exits'
    else:
        project.mkdir()
        # A copied import database can retain unbound MonoScript class records
        # from the donor project. Rebuild the owned cache from actual inputs.
        for name in ('Assets', 'Packages', 'ProjectSettings'):
            if (base / name).is_dir():
                shutil.copytree(base / name, project / name)
        print('Copied the stopped owned validation inputs; Unity will rebuild its isolated import cache.', flush=True)
    runtime = []
    folders = ('Official/BattleStatusPlayables', 'Official/BattleGridItemEntities', 'Official/EntityLifecycle',
        'Official/EntityViews', 'Official/EntityActions', 'Official/StoryAttachment', 'Official/StoryFollowBone',
        'Official/StoryPlayables', 'Official/StoryPlayableManager', 'Official/StorySounds',
        'Official/Combat', 'Offline/Combat', 'Offline/BattleNativePlayables', 'Offline/World/NativeMap14EntityLifecycle')
    sources = [path for folder in folders for path in (ROOT / 'unity/Assets/Game/Runtime' / folder).rglob('*') if path.is_file()]
    for name in ('OfficialBattleStatusPlayback', 'OfficialBattleCurrentViewBinding', 'OfficialBattleEntityPositionContainer', 'OfficialCombatAssetCatalog'):
        sources.extend(ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat' / (name + suffix) for suffix in ('.cs', '.cs.meta'))
    sources.extend(ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI' / name for name in ('EquipmentIconAssets.cs', 'EquipmentIconAssets.cs.meta'))
    for source in sources:
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        runtime.append(dict(path=source.relative_to(ROOT).as_posix(), sha256=sha(source),
            compiled=target.relative_to(ROOT).as_posix(), compiled_sha256=sha(target)))
    seeds = [ROOT / 'unity/Assets/Game/Resources/Combat/OfficialCombatAssetCatalog.asset']
    for index_name in ('skill-rule-packs', 'passive-property-packs'):
        index = ROOT / 'unity/Assets/Game/Resources/Combat' / (index_name + '.json')
        seeds.append(index)
        for name in json.loads(index.read_bytes())['resources']:
            assert not name.startswith(('/', '\\')) and '..' not in Path(name).parts
            for suffix in ('.json', '-source-manifest.json'):
                seeds.append(ROOT / 'unity/Assets/Game/Resources' / (name + suffix))
    copied = copy_asset_closure(project, seeds)
    plan_path = work / 'dark-status-installation-plan.json'
    plan = json.loads(plan_path.read_bytes())
    for row in plan['outputs']:
        source = work / 'staged' / row['path']
        assert sha(source) == row['sha256']
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    fixture = ROOT / 'scripts/fixtures/current_dark_status_validation.cs'
    editor = project / 'Assets/Game/Editor/BattleStatusPlayables'
    shutil.copy2(fixture, editor / 'CurrentDarkStatusValidation.cs')
    definition = editor / 'Zjcs.Editor.BattleStatusPlayables.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | {
        'Zjcs.Presentation.Combat', 'Zjcs.Offline.BattleNativePlayables', 'Zjcs.Official.StoryFollowBone', 'Zjcs.Official.StorySounds'})
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    files = {path.relative_to(ROOT).as_posix(): sha(path) for folder in ('Assets', 'Packages', 'ProjectSettings')
        for path in (project / folder).rglob('*') if path.is_file()}
    proof = dict(plan=dict(path=plan_path.relative_to(ROOT).as_posix(), sha256=sha(plan_path)),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__))),
        fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=sha(fixture)),
        files=files, runtime=runtime,
        rule_inputs=[dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path)) for path in sorted(copied)],
        source_views=dict(path=(work / 'current-managed-views.json').relative_to(ROOT).as_posix(), sha256=sha(work / 'current-managed-views.json')))
    (work / 'dark-status-validation-inputs.json').write_bytes((json.dumps(proof, indent=2) + '\n').encode())
    (work / 'current-dark-status-result.json').write_text('{"passed":false,"pending":true}\n', encoding='utf-8')
    exit_path = work / 'unity-exit-code.txt'
    if exit_path.exists():
        exit_path.unlink()
    print('Prepared the actual formal status consumer and', len(copied), 'installed rule dependencies.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--base-work', type=Path, required=True)
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    prepare(args.work, args.base_work, args.refresh)
