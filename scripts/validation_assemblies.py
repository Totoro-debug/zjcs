"""Assemble runtime code and implicit inputs for isolated Unity validation projects."""
import json
import hashlib
from pathlib import Path
import re
import shutil
import subprocess


RETIRED_VALIDATION_INPUTS = {
    'Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll':
        ('b0bd31eaebe859d95699f34d0ccbb1aa2f30e691d6e201c3ac548e3a9db49193',
         '300cee10321900718936909da2f4e39b60f8f8d156b1e617c603d7fc31d96913')
}


def stage_runtime_modules(project, runtime, roots, *, allowed_external=None, excluded=(),
                          runtime_destination='Assets/Game/Runtime'):
    """Copy a dependency closure and return its runtime assembly names.

    None preserves fixtures that delegate external dependencies to their packages.
    An allowlist rejects unknown externals before any files are copied. Exclusions
    take precedence over runtime definitions (used by the startup package fixture).
    Asset/prefab roots, Unity packages and Editor fixtures remain with the caller.
    """
    modules, selected, external = resolve_runtime_modules(runtime, roots, excluded=excluded)
    if allowed_external is not None and external - set(allowed_external):
        raise ValueError("Unresolved validation assemblies: " + repr(sorted(external - set(allowed_external))))
    copy_modules(project, runtime, modules, selected, runtime_destination=runtime_destination)
    return selected


def resolve_runtime_modules(runtime, roots, *, excluded=()):
    """Resolve code roots; callers with external payloads retain their own adapter."""
    modules = {json.loads(path.read_bytes())["name"]: path
               for path in runtime.rglob("*.asmdef")}
    selected, external, pending = set(), set(), list(roots)
    while pending:
        name = pending.pop()
        if name in excluded or name in selected:
            continue
        if name not in modules:
            external.add(name)
            continue
        selected.add(name)
        pending.extend(json.loads(modules[name].read_bytes()).get("references", []))
    return modules, selected, external


def copy_modules(project, runtime, modules, selected, *, runtime_destination='Assets/Game/Runtime'):
    destination = (project / runtime_destination).resolve()
    if not destination.is_relative_to((project / 'Assets').resolve()):
        raise ValueError('Runtime modules must stay inside the validation project Assets')
    module_guids = {re.search(r'(?m)^guid: ([0-9a-f]{32})', Path(str(path) + '.meta').read_text('utf8'))[1]: name
                    for name, path in modules.items()}
    folders = [modules[name].parent for name in selected]
    for reference in runtime.rglob('*.asmref'):
        target = json.loads(reference.read_bytes())['reference']
        target = module_guids.get(target[5:]) if target.startswith('GUID:') else target
        if target in selected:
            folders.append(reference.parent)
    for folder in folders:
        for source in folder.rglob('*'):
            if not source.is_file() or source.suffix not in ('.cs', '.meta', '.asmdef', '.asmref'):
                continue
            parent = source.parent
            while parent != folder and not list(parent.glob('*.asmdef')) and not list(parent.glob('*.asmref')):
                parent = parent.parent
            if parent != folder:
                continue
            if source.suffix == '.meta' and Path(str(source)[:-5]).suffix not in ('.cs', '.asmdef', '.asmref'):
                continue
            target = destination / source.relative_to(runtime)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    stage_implicit_inputs(project, runtime, selected)


def stage_implicit_inputs(project, runtime, selected):
    # These assemblies load their local inputs at runtime; asmdef references
    # alone do not include the native plug-in or Resources configuration.
    inputs = []
    if 'Zjcs.Official.SharedSerialization' in selected:
        inputs.append('Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll')
    if 'Zjcs.Offline.Progression' in selected:
        inputs.append('Assets/Game/Resources/Home/item-auto-increase.json')
        inputs.append('Assets/Game/Resources/Map14/world-alone-preparation.json')
        inputs.append('Assets/Game/Resources/Map16/world-alone-configuration.json')
        inputs.append('Assets/Game/Resources/Treasure/treasure-task-data.json')
        index = 'Assets/Game/Resources/Combat/passive-property-packs.json'
        inputs.append(index)
        for resource in json.loads((runtime.parents[2] / index).read_bytes())['resources']:
            inputs.extend('Assets/Game/Resources/' + resource + suffix
                          for suffix in ('.json', '-source-manifest.json'))
    for relative in inputs:
        for suffix in ('', '.meta'):
            source = runtime.parents[2] / (relative + suffix)
            target = project / (relative + suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_file():
                shutil.copy2(source, target)
                continue
            if relative not in RETIRED_VALIDATION_INPUTS:
                raise FileNotFoundError(source)
            removed = subprocess.run(['git', 'log', '-1', '--diff-filter=D', '--format=%H', '--',
                                      'unity/' + relative.replace('\\', '/')],
                cwd=runtime.parents[3], check=True, capture_output=True, text=True, encoding='utf8').stdout.strip()
            if not removed:
                raise FileNotFoundError(source)
            parent = subprocess.run(['git', 'rev-parse', removed + '^'], cwd=runtime.parents[3], check=True,
                capture_output=True, text=True, encoding='utf8').stdout.strip()
            payload = subprocess.run(['git', 'show', parent + ':unity/' + (relative + suffix).replace('\\', '/')],
                cwd=runtime.parents[3], check=True, capture_output=True).stdout
            expected = RETIRED_VALIDATION_INPUTS[relative][0 if not suffix else 1]
            actual = hashlib.sha256(payload).hexdigest()
            if actual != expected:
                raise ValueError('Historical validation input differs: ' + relative + suffix
                    + ' (expected ' + expected + ', got ' + actual + ')')
            target.write_bytes(payload)
