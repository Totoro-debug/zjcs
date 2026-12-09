"""Prepare an isolated native input-dialog project and actual dependency closure."""
import argparse
from collections import deque
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_source import ROOT
from inventory_resource_source_versions import sha
from validation_assemblies import stage_runtime_modules
from stage_current_partner_input_dialog import TARGET


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'input-dialog-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidate = (work / 'input-dialog-candidate.prefab').read_bytes()
    assert sha(candidate) == plan['output']['sha256']
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    copied = {}
    def committed(name):
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty else (ROOT / name).read_bytes()
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    (project / 'ProjectSettings').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Official.WorldUI'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    queue = deque([TARGET, 'unity/Assets/Official/Skills/NativeText/FZY4K.ttf', 'unity/Assets/Official/Partners/UI/Input/partner-input-texts.json'])
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / 'unity/Assets/TextMesh Pro/Resources').rglob('*') if path.is_file() and not path.name.endswith('.meta'))
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        raw = candidate if name == TARGET else committed(name)
        target = project / Path(name).relative_to('unity')
        if name.endswith('.cs'):
            assert target.exists(), ('Missing runtime assembly', name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied[name] = sha(raw)
        meta = committed(name + '.meta')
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
    editor = project / 'Assets/Editor/InputDialogValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/current_partner_input_dialog_validation.cs'
    (editor / 'CurrentPartnerInputDialogValidation.cs').write_bytes(fixture.read_bytes())
    host = (ROOT / 'scripts/fixtures/partner_panel_host_validation.cs').read_text('utf-8')
    start = host.index('    static void SetGameViewSize(')
    brace = host.index('{', start)
    end, depth = brace + 1, 1
    while depth:
        depth += (host[end] == '{') - (host[end] == '}')
        end += 1
    (editor / 'PartnerPanelHostValidation.cs').write_text('using System;\nusing System.Reflection;\nusing UnityEditor;\nusing UnityEngine;\npublic static class PartnerPanelHostValidation {\n' + host[start:end] + '\n}\n', 'utf-8')
    refs = ['Zjcs.Official.WorldUI', 'Unity.TextMeshPro', 'Unity.ugui', 'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    (editor / 'InputDialogValidation.asmdef').write_text(json.dumps(dict(name='InputDialogValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if path.is_file() and not (path.suffix == '.meta' and path.with_suffix('').is_dir()):
            name = 'unity/' + path.relative_to(project).as_posix()
            raw = committed(name)
            assert path.read_bytes() == raw or path.read_bytes().splitlines() == raw.splitlines(), name
            path.write_bytes(raw)
            copied[name] = sha(raw)
    receipt = dict(project=str(project), plan_sha256=sha((work / 'input-dialog-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()))
    (work / 'input-dialog-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared input dialog validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
