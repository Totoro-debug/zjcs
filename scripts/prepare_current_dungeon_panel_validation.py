"""Assemble the installed panel dependency closure and stage current components."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from stage_committed_asset_closure import stage
from validation_assemblies import stage_runtime_modules


def prepare(work):
    plan = json.loads((work / 'dungeon-panel-plan.json').read_bytes())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    roots = [r['output']['path'] for r in plan['items']]
    roots.append('unity/Assets/UniversalRenderPipelineGlobalSettings.asset')
    roots.extend(p.relative_to(ROOT).as_posix() for p in
        (ROOT / 'unity/Assets/Official/World/Map/13/NativePipeline').rglob('*.asset'))
    copied = stage(work, head, roots)
    project = work / 'world-unity'
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    modules = set()
    for name in copied:
        path = ROOT / name
        if path.suffix != '.cs' or not path.is_relative_to(runtime):
            continue
        parent = path.parent
        while parent.is_relative_to(runtime):
            definition = next(parent.glob('*.asmdef'), None)
            if definition:
                modules.add(json.loads(definition.read_bytes())['name'])
                break
            parent = parent.parent
        else:
            raise ValueError('Missing runtime assembly owner: ' + name)
    selected = stage_runtime_modules(project, runtime, modules)
    for directory in ('ProjectSettings', 'Packages'):
        shutil.copytree(ROOT / 'unity' / directory, project / directory, dirs_exist_ok=True)
    manifest = project / 'Packages/manifest.json'
    data = json.loads(manifest.read_bytes())
    for name, value in data['dependencies'].items():
        if value.startswith('file:'):
            data['dependencies'][name] = 'file:' + (ROOT / 'unity/Packages' / value[5:]).resolve().as_posix()
    manifest.write_text(json.dumps(data, indent=2), encoding='utf8')
    for item in plan['items']:
        baseline = project / 'Assets/Baseline' / (item['name'] + '.prefab')
        baseline.parent.mkdir(exist_ok=True)
        shutil.copyfile(project / item['output']['path'].removeprefix('unity/'), baseline)
        raw = (work / (item['name'] + '-candidate.prefab')).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == item['output']['sha256']
        (project / item['output']['path'].removeprefix('unity/')).write_bytes(raw)
    editor = project / 'Assets/Editor'
    editor.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'scripts/fixtures/current_dungeon_panel_validation.cs', editor / 'CurrentDungeonPanelValidation.cs')
    (editor / 'CurrentDungeonPanelValidation.asmdef').write_text(json.dumps(dict(name='CurrentDungeonPanelValidation',
        includePlatforms=['Editor'], references=sorted(selected | {'Unity.ugui', 'Unity.TextMeshPro'}))), encoding='utf8')
    (work / 'dungeon-panel-overlay.json').write_text(json.dumps(dict(head=head, committed_inputs=copied,
        plan_sha256=hashlib.sha256((work / 'dungeon-panel-plan.json').read_bytes()).hexdigest(),
        runtime_modules=sorted(selected)), indent=2), encoding='utf8')
    print('Prepared focused panel validation:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work.resolve())
