"""Stage current minimap configuration and committed code in an owned Unity project."""
import argparse
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

from official_apk import ROOT
from refresh_current_minimap_world_configuration import ASSEMBLY, RUNTIME, sha


def prepare(work, project):
    work, project = work.resolve(), project.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert project.parent == work and project.name == 'minimap-configuration-unity'
    project.mkdir(exist_ok=True)
    processes = subprocess.check_output(['powershell', '-NoProfile', '-Command',
        'Get-CimInstance Win32_Process -Filter "Name = \'Unity.exe\'" | Select-Object -ExpandProperty CommandLine'], text=True)
    assert str(project).lower() not in processes.lower().replace('/', '\\'), 'Stop the owned test editor first'
    plan = json.loads((work / 'minimap-world-configuration-plan.json').read_bytes())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    archive = subprocess.check_output(['git', 'archive', head, 'unity/Assets/Game/Runtime', 'unity/Assets/Spine/Runtime'], cwd=ROOT)
    runtime = project / 'Assets/Game/Runtime'
    backup = work / 'previous-validation-runtime'
    assert runtime.resolve().is_relative_to(project) and backup.resolve().is_relative_to(work)
    if runtime.exists() and not backup.exists():
        runtime.rename(backup)
    with tarfile.open(fileobj=io.BytesIO(archive)) as package:
        for member in package.getmembers():
            if not member.isfile():
                continue
            destination = project / Path(member.name).relative_to('unity')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(package.extractfile(member).read())
    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'TagManager.asset'):
        target = project / 'ProjectSettings' / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(subprocess.check_output(['git', 'show', head + ':unity/ProjectSettings/' + name], cwd=ROOT))
    manifest = json.loads(subprocess.check_output(['git', 'show', head + ':unity/Packages/manifest.json'], cwd=ROOT))
    for key, value in manifest['dependencies'].items():
        if value.startswith('file:'):
            manifest['dependencies'][key] = 'file:' + (ROOT / 'unity/Packages' / value[5:]).as_posix()
    (project / 'Packages').mkdir(exist_ok=True)
    (project / 'Packages/manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    equipment = 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'
    compile_dependencies = {}
    if not (project / Path(equipment).relative_to('unity')).exists():
        for name in (equipment, equipment + '.meta'):
            target = project / Path(name).relative_to('unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
            compile_dependencies[name] = sha((ROOT / name).read_bytes())
    for name in ('unity/Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll',
                 'unity/Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll.meta'):
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
        compile_dependencies[name] = sha((ROOT / name).read_bytes())
    targets = [r['path'] for r in plan['outputs']] + [RUNTIME, ASSEMBLY]
    for name in targets:
        destination = project / Path(name).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / 'staged' / name, destination)
    fixture_dir = project / 'Assets/CurrentMinimapConfigurationValidation'
    fixture_dir.mkdir(exist_ok=True)
    for mid in (10, 11, 12, 13, 14, 16):
        target = fixture_dir / 'Definitions' / (str(mid) + '.json')
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / f'unity/Assets/Official/World/Map/{mid}/map{mid}.json', target)
    entity = json.loads((work / 'staged/unity/Assets/Game/Resources/MainlineMiniMap/current-entity-data.json').read_bytes())
    (fixture_dir / 'expected-null-tags.txt').write_text(str(sum(r['AreaTag'] is None for r in entity['Areas'])), encoding='utf-8')
    fixture = ROOT / 'scripts/fixtures/current_minimap_configuration_validation.cs'
    shutil.copyfile(fixture, fixture_dir / 'CurrentMinimapConfigurationValidation.cs')
    (fixture_dir / 'CurrentMinimapConfigurationValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Editor.CurrentMinimapConfigurationValidation', references=['Zjcs.Official.World', 'Zjcs.Offline.World.MainlineMiniMap', 'Unity.Newtonsoft.Json'],
        includePlatforms=['Editor']), indent=2), encoding='utf-8')
    recorded = [p for directory in (runtime, fixture_dir, project / 'Assets/Spine/Runtime', project / 'ProjectSettings', project / 'Packages')
        for p in directory.rglob('*') if p.is_file()]
    recorded += [project / Path(p).relative_to('unity') for p in targets]
    recorded += [project / Path(p).relative_to('unity') for p in compile_dependencies]
    files = {p.relative_to(project).as_posix(): sha(p.read_bytes()) for p in recorded}
    (work / 'validation-inputs.json').write_text(json.dumps(dict(project=str(project), head=head,
        files=files, fixture_sha256=sha(fixture.read_bytes()), compile_dependencies=compile_dependencies), indent=2), encoding='utf-8')
    (work / 'validation-project.txt').write_text(str(project), encoding='utf-8')
    print('Staged current minimap configuration Play Mode validation:', len(files), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work, args.project)
