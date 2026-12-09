"""Prepare the current background mesh particles and committed runtime dependency closure."""
import argparse
from collections import deque
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_source import ROOT
from inventory_resource_source_versions import sha
from validation_assemblies import resolve_runtime_modules, copy_modules
from stage_current_home_backdrop_mesh_particles import TARGET


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'home-backdrop-mesh-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidates = {row['path']: (ROOT / row['staged']).read_bytes() for row in plan['outputs']}
    for row in plan['outputs']: assert sha(candidates[row['path']]) == row['sha256']
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    copied = {}
    tracked = set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))
    def stage_runtime_modules(project, runtime, roots):
        modules, selected, _ = resolve_runtime_modules(runtime, roots)
        modules = {name:path for name,path in modules.items() if path.relative_to(ROOT).as_posix() in tracked and (str(path.relative_to(ROOT)).replace('\\','/')+'.meta') in tracked}
        assert selected.issubset(modules), ('Required module is not committed',selected-set(modules))
        copy_modules(project,runtime,modules,selected)
    def committed(name):
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty else (ROOT / name).read_bytes()
    project.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    (project / 'ProjectSettings').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Offline.HomeUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    from prepare_current_partner_native import documents
    source_inputs = {}
    def asset(name):
        raw = committed(name);source_inputs[name]=sha(raw)
        return next(iter(documents(raw.decode('utf-8-sig')).values()))['MonoBehaviour']
    background = asset('unity/Assets/Game/Resources/Home/HomeNativeBackdropAssets.asset')
    environment = asset('unity/Assets/Game/Resources/Home/HomeNativeEnvironmentAssets.asset')
    rows = [(environment['Day'],environment['DayClip']), (environment['Night'],environment['NightClip']), (background['Root'],background['Clip'])]
    def path(ref):
        options=lookup[ref['guid']];assert len(options)==1
        return options[0]
    pairs=[dict(prefab=path(a).removeprefix('unity/'),clip=path(b).removeprefix('unity/')) for a,b in rows]
    queue=deque(path(ref) for row in rows for ref in row)
    queue.extend(row['path'] for row in plan['outputs'] if not row['path'].endswith('.meta'))
    pipeline='Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset'
    queue.append('unity/'+pipeline)
    fixture_data=dict(pairs=pairs,duration=environment['Duration'],pipeline=pipeline,meshes=[row['pointer']['guid'] for row in plan['meshes']])
    fixture_json=work/'home-backdrop-mesh-fixture.json'
    fixture_json.write_text(json.dumps(fixture_data,indent=2)+'\n','utf-8')
    tag='unity/ProjectSettings/TagManager.asset'
    tag_data=committed(tag);(project/'ProjectSettings/TagManager.asset').write_bytes(tag_data);source_inputs[tag]=sha(tag_data)
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        raw = candidates[name] if name in candidates else committed(name)
        target = project / Path(name).relative_to('unity')
        if name.endswith('.cs'):
            if not target.exists():
                folder = (ROOT / name).parent
                while not list(folder.glob('*.asmdef')) and folder != ROOT / 'unity/Assets/Game/Runtime':
                    assert not list(folder.glob('*.asmref')), ('Review assembly reference', name)
                    folder = folder.parent
                definition, = folder.glob('*.asmdef')
                assembly = json.loads(committed(definition.relative_to(ROOT).as_posix()))['name']
                stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [assembly])
            assert target.exists(), ('Missing runtime assembly', name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied[name] = sha(raw)
        meta = candidates[name + '.meta'] if name + '.meta' in candidates else committed(name + '.meta')
        Path(str(target) + '.meta').write_bytes(meta)
        copied[name + '.meta'] = sha(meta)
        for key in set(re.findall(rb'guid:\s*([a-f0-9]{32})', raw)):
            options = lookup.get(key.decode(), [])
            if not options:
                continue
            assert len(options) == 1, ('Ambiguous resource', key, options)
            queue.append(options[0])
        if target.suffix in ('.shader', '.hlsl', '.cginc'):
            for include in re.findall(rb'(?m)^\s*#\s*(?:include|include_with_pragmas)\s*["<]([^">]+)[">]', raw):
                path = (ROOT / 'unity' / include.decode() if include.startswith(b'Assets/') else (ROOT / name).parent / include.decode()).resolve()
                if path.is_file() and path.is_relative_to(ROOT / 'unity/Assets'):
                    queue.append(path.relative_to(ROOT).as_posix())
    editor=project/'Assets/Editor/CurrentHomeBackdropMeshValidation';editor.mkdir(parents=True,exist_ok=True)
    fixture=ROOT/'scripts/fixtures/current_home_backdrop_mesh_validation.cs'
    (editor/'CurrentHomeBackdropMeshValidation.cs').write_bytes(fixture.read_bytes())
    refs=['Unity.RenderPipelines.Core.Runtime','Unity.RenderPipelines.Universal.Runtime','Unity.Newtonsoft.Json']
    (editor/'CurrentHomeBackdropMeshValidation.asmdef').write_text(json.dumps(dict(name='CurrentHomeBackdropMeshValidation',references=refs,includePlatforms=['Editor'])),'utf-8')
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if path.is_file() and not (path.suffix == '.meta' and path.with_suffix('').is_dir()):
            name = 'unity/' + path.relative_to(project).as_posix()
            if name not in tracked:
                path.unlink()
                continue
            raw = committed(name)
            if name not in dirty:
                assert path.read_bytes() == raw or path.read_bytes().splitlines() == raw.splitlines(), name
            path.write_bytes(raw)
            copied[name] = sha(raw)
    for path in editor.iterdir():
        if path.is_file(): copied['fixture:' + path.relative_to(project).as_posix()] = sha(path.read_bytes())
    receipt = dict(project=str(project), plan_sha256=sha((work / 'home-backdrop-mesh-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()), fixture_json_sha256=sha(fixture_json.read_bytes()), source_inputs=source_inputs)
    (work / 'home-backdrop-mesh-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared current background mesh validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
