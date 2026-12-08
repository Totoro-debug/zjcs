"""Import staged map data using the production map loader in an owned cached project."""
import argparse
import json
from pathlib import Path
import shutil

from official_source import ROOT
from stage_current_map16_configuration import sha, encode
from validation_assemblies import stage_runtime_modules
from mainline_entity_catalog import project_entities


def prepare(work, project):
    assert work.parent == ROOT / 'output/validation'
    assert project.is_relative_to(ROOT / 'output/validation')
    assert Path(json.loads((project.parent / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    plan_raw = (work / 'map16-installation-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    files = []
    for row in plan['outputs']:
        source = work / 'package' / row['path']
        assert sha(source.read_bytes()) == row['sha256']
        if not row['path'].startswith('unity/Assets/'):
            continue
        target = project / row['path'].removeprefix('unity/')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        shutil.copyfile(ROOT / (row['path'] + '.meta'), Path(str(target) + '.meta'))
        files.append(dict(path=target.relative_to(project).as_posix(), sha256=row['sha256']))
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    selected = stage_runtime_modules(project, runtime, ['Zjcs.Official.World'], allowed_external=set())
    editor = project / 'Assets/Map16ConfigurationValidation'
    editor.mkdir(exist_ok=True)
    providers = project / 'Assets/Map16ConfigurationRuntime'
    providers.mkdir(exist_ok=True)
    (providers / 'Map16ConfigurationRuntime.asmdef').write_bytes(encode(dict(name='Map16ConfigurationRuntime',
        references=sorted(selected))))
    fixture_inputs = {}
    for name in ('WorldMapAssets.cs', 'OfficialWorldMapAssetCatalog.cs', 'OfficialWorldMapAssetProvider.cs'):
        path = runtime / 'Presentation/World' / name
        raw = path.read_bytes()
        (providers / name).write_bytes(raw)
        shutil.copyfile(Path(str(path) + '.meta'), providers / (name + '.meta'))
        for obsolete in (editor / name, editor / (name + '.meta')):
            if obsolete.exists():
                obsolete.unlink()
        fixture_inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
    for path in (project / 'Assets/Game/Runtime/Official/World').glob('*.cs'):
        source = runtime / path.relative_to(project / 'Assets/Game/Runtime')
        assert source.read_bytes() == path.read_bytes()
        fixture_inputs[source.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    fixture_path = ROOT / 'scripts/fixtures/current_map16_configuration_validation.cs'
    shutil.copyfile(fixture_path, editor / 'CurrentMap16ConfigurationValidation.cs')
    fixture_inputs[fixture_path.relative_to(ROOT).as_posix()] = sha(fixture_path.read_bytes())
    (editor / 'CurrentMap16ConfigurationValidation.asmdef').write_bytes(encode(dict(name='CurrentMap16ConfigurationValidation',
        includePlatforms=['Editor'], references=sorted(selected | {'Unity.Newtonsoft.Json', 'Map16ConfigurationRuntime'}))))
    definition = json.loads((work / 'package/unity/Assets/Official/World/Map/16/map16.json').read_bytes())
    components = json.loads((work / 'entities.json').read_bytes())
    catalog = json.loads((ROOT / 'unity/Assets/Game/Resources/Map16/Entities/catalog.json').read_bytes())
    projected = dict(catalog, entities=project_entities(definition, components, catalog['models'][0]['modelPath']))
    assert projected == catalog, 'Review changes to the runtime entity projection'
    fixture = dict(files=files, entityCount=len(definition['Entities']),
        sourceManifest='Assets/Official/World/Map/16/source-manifest.json', definition='Assets/Official/World/Map/16/map16.json',
        templates='Assets/Official/World/Map/16/Source/templates.json')
    (work / 'map16-configuration-fixture.json').write_bytes(encode(fixture))
    for name in ('scripts/prepare_current_map16_configuration_validation.py', 'scripts/validation_assemblies.py',
                 'scripts/mainline_entity_catalog.py', 'scripts/prepare_unity_map10_entities.py'):
        fixture_inputs[name] = sha((ROOT / name).read_bytes())
    (work / 'map16-validation-overlay.json').write_bytes(encode(dict(project=str(project), fixture_inputs=fixture_inputs,
        installation_plan_sha256=sha(plan_raw), files=files)))
    print('Prepared production map16 data loading and added-field validation in:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve())
