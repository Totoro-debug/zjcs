"""Snapshot shared native player code and actual asset dependencies for rendered Home tests."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import uuid

from official_apk import ROOT
from validation_assemblies import resolve_runtime_modules, stage_runtime_modules

MODULE_ROOTS = ['Zjcs.Offline.ProfessionUI', 'Zjcs.Official.BattleSkillPlayables']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_code(path):
    path = Path(path)
    suffix = Path(str(path)[:-5]).suffix if path.suffix == '.meta' else path.suffix
    return suffix in ('.cs', '.asmdef', '.asmref')


def code_inputs(runtime, modules, selected):
    guids = {re.search(r'(?m)^guid: ([0-9a-f]{32})', Path(str(path) + '.meta').read_text('utf8'))[1]: name
             for name, path in modules.items()}
    folders = {modules[name].parent for name in selected}
    for reference in runtime.rglob('*.asmref'):
        name = json.loads(reference.read_bytes())['reference']
        name = guids.get(name[5:]) if name.startswith('GUID:') else name
        if name in selected:
            folders.add(reference.parent)
    result = {}
    for folder in folders:
        for path in folder.rglob('*'):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Linked native player code input: ' + str(path))
            if not path.is_file() or path.suffix not in ('.cs', '.asmdef', '.asmref', '.meta'):
                continue
            parent = path.parent
            while parent != folder and not list(parent.glob('*.asmdef')) and not list(parent.glob('*.asmref')):
                parent = parent.parent
            if parent != folder or path.suffix == '.meta' and Path(str(path)[:-5]).suffix not in ('.cs', '.asmdef', '.asmref'):
                continue
            result[path] = sha(path)
    return result


def verify_code(project, runtime, modules, selected, before):
    after = code_inputs(runtime, modules, selected)
    if after != before:
        raise RuntimeError('Native player code inputs changed during preparation')
    actual = {ROOT / 'unity' / path.relative_to(project) for path in (project / 'Assets/Game/Runtime').rglob('*')
        if path.is_file() and is_code(path)}
    if actual != set(before):
        raise RuntimeError('Native player copied code file list differs from the shared assembly closure')
    for source, digest in before.items():
        if sha(project / source.relative_to(ROOT / 'unity')) != digest:
            raise RuntimeError('Native player copied code differs: ' + str(source))
    return {source.relative_to(ROOT).as_posix(): digest for source, digest in before.items()}


def sync_dynamic_assets(project, records):
    catalogs = [ROOT / name for name in (
        'unity/Assets/Game/Resources/Combat/SceneCharacters/appearance-resources.asset',
        'unity/Assets/Official/Combat/WeaponTextures/Resources/Combat/Weapons/texture-resources.asset')]
    before = {path: sha(path) for path in catalogs}
    needed = {name for path in catalogs for name in re.findall(r'\bResource: ([^\s},]+)', path.read_text('utf8'))}
    needed.update(('Combat/player-animation-binding', 'Combat/player-attachments',
        'Map14/world-alone-preparation', 'Map16/world-alone-configuration'))
    raw = subprocess.run(['git', 'ls-files', '-z', 'unity/Assets', 'unity/Packages'], cwd=ROOT, check=True, capture_output=True).stdout
    found, guids, metadata_paths = {}, {}, []
    for entry in raw.split(b'\0'):
        relative = entry.decode()
        if relative.endswith('.meta'):
            metadata_paths.append(ROOT / relative)
        if '/Resources/' not in relative or relative.endswith('.meta'):
            continue
        name = relative.split('/Resources/', 1)[1].rsplit('.', 1)[0]
        if name.startswith('Combat/GameAnimators/'):
            needed.add(name)
        if name in needed:
            if name in found:
                raise ValueError('Ambiguous dynamic player resource: ' + name)
            found[name] = ROOT / relative
    if set(found) != needed:
        raise ValueError('Unbound dynamic player resources: ' + repr(sorted(needed - set(found))))
    missing = [path for path in found.values() if path.relative_to(ROOT).as_posix() not in records
        or Path(str(path) + '.meta').relative_to(ROOT).as_posix() not in records]
    if missing:
        for path in metadata_paths:
            if not Path(str(path)[:-5]).is_file():
                continue
            match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', path.read_bytes())
            if match:
                guids.setdefault(match[1], []).append(Path(str(path)[:-5]))
    pending, visited = list(found.values()), set()
    while pending:
        source = pending.pop()
        if source in visited:
            continue
        visited.add(source)
        if source.suffix in ('.cs', '.asmdef', '.asmref') or source.is_relative_to(ROOT / 'unity/Packages'):
            continue
        if source.relative_to(ROOT).as_posix() in records and Path(str(source) + '.meta').relative_to(ROOT).as_posix() in records:
            continue
        for path in (source, Path(str(source) + '.meta')):
            relative = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or path.is_junction():
                raise ValueError('Linked dynamic player resource: ' + str(path))
            value = sha(path)
            target = project / path.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            if sha(path) != value or sha(target) != value:
                raise RuntimeError('Dynamic player resource changed during copy: ' + str(path))
            records[relative] = value
        data = source.read_bytes()
        if data.startswith(b'%YAML'):
            for key in set(re.findall(rb'guid: ([0-9a-f]{32})', data)):
                if key.startswith(b'000000'):
                    continue
                candidates = guids.get(key, [])
                if not candidates or len({sha(path) for path in candidates}) != 1:
                    raise ValueError('Unbound or conflicting dynamic resource GUID: ' + key.decode())
                pending.append(sorted(candidates)[0])
    if any(sha(path) != digest for path, digest in before.items()):
        raise RuntimeError('Dynamic player resource catalog changed during refresh')


def sync_sdk(project, records):
    root = ROOT / 'unity/Assets/Spine'
    paths = list(root.rglob('*'))
    files = {path for path in paths if path.is_file()}
    if any(path.is_symlink() or path.is_junction() for path in paths):
        raise ValueError('Linked SDK input in native player validation')
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        if relative in records:
            continue
        digest = sha(path)
        target = project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        if sha(path) != digest or sha(target) != digest:
            raise RuntimeError('SDK input changed while copying: ' + str(path))
        records[relative] = digest
    if {path for path in root.rglob('*') if path.is_file()} != files:
        raise RuntimeError('SDK input list changed while copying')


def prepare(work, additional_roots=()):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    project = work / ('home-player-unity-' + uuid.uuid4().hex[:8])
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    roots = MODULE_ROOTS + list(additional_roots)
    modules, selected, _ = resolve_runtime_modules(runtime, roots)
    if set(roots) - selected:
        raise ValueError('Requested player validation module is unavailable')
    code = code_inputs(runtime, modules, selected)
    package_root = ROOT / 'unity/Packages'
    packages_before = {}
    for path in package_root.rglob('*'):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Linked native player package input: ' + str(path))
        if path.is_file():
            packages_before[path] = sha(path)
    fixture = ROOT / 'scripts/fixtures/home_story_player_rendering_validation.cs'
    fixture_hash = sha(fixture)
    stage_runtime_modules(project, runtime, roots)
    raw = subprocess.run(['git', 'ls-files', '-z', 'unity/Assets', 'unity/Packages'], cwd=ROOT, check=True, capture_output=True).stdout
    files = {path.decode() for path in raw.split(b'\0') if path}
    proof = json.loads((ROOT / 'assets/reference/character-creation/home-native-player-source-manifest.json').read_bytes())
    files.update(proof['outputs'])
    files.update(path for path in proof['inputs'] if path.startswith('unity/Assets/'))
    index, resources = {}, {}
    for relative in files:
        path = ROOT / relative
        if relative.endswith('.meta') and path.is_file() and Path(str(path)[:-5]).is_file():
            match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', path.read_bytes())
            if match:
                index.setdefault(match[1], []).append(Path(str(path)[:-5]))
        elif not relative.endswith('.meta') and '/Resources/' in relative and path.is_file():
            name = relative.split('/Resources/', 1)[1].rsplit('.', 1)[0]
            resources[name] = None if name in resources and resources[name] != path else path
    names = ['Home/NativePlayer/assets', 'Combat/SceneAppearance/PlayerModel_Game',
        'Map14/world-alone-preparation', 'Map16/world-alone-configuration',
        'Home/ActorGraphs/animation-clips',
        'Combat/SceneCharacters/appearance-resources', 'ProfessionUI/scene-weapon-sources',
        'Combat/Weapons/texture-resources', 'Combat/SceneAppearance/AppearanceConfig',
        'Combat/SceneAppearance/AppearanceAnimNameCombineRule', 'Combat/SceneAppearance/appearance-tables',
        'Combat/SceneAppearance/skin-defaults', 'Combat/PlayerEffects/catalog',
        'Combat/player-animation-binding', 'Combat/player-attachments']
    names += re.findall(r'\bResource: ([^\s},]+)', resources['Combat/SceneCharacters/appearance-resources'].read_text('utf8'))
    if any(not resources[name] for name in names):
        raise ValueError('Ambiguous required native player resource')
    pending = [resources[name] for name in names]
    clip_path = ROOT / 'unity/Assets/Game/Resources/Home/ActorGraphs/animation-clips.json'
    clip_proof = json.loads((ROOT / 'assets/reference/home-actor-animation-clips-source-manifest.json').read_bytes())
    if clip_proof['manifest'] != current_version():
        raise ValueError('Original actor animation clip source changed')
    for relative, digest in clip_proof['outputs'].items():
        if sha(ROOT / relative) != digest:
            raise ValueError('Original actor animation clip output changed: ' + relative)
    pending.extend(ROOT / binding['path'] for binding in json.loads(clip_path.read_bytes())['clips'].values())
    visited, copied = set(), {}
    while pending:
        source = pending.pop()
        if source in visited:
            continue
        visited.add(source)
        if source.suffix in ('.cs', '.asmdef', '.asmref'):
            continue
        if source.is_relative_to(package_root):
            continue
        if source.is_symlink() or source.is_junction():
            raise ValueError('Linked native player asset input: ' + str(source))
        for path in (source, Path(str(source) + '.meta')):
            digest = sha(path)
            target = project / path.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            if sha(path) != digest or sha(target) != digest:
                raise RuntimeError('Native player asset changed while copying: ' + str(path))
            copied[path.relative_to(ROOT).as_posix()] = digest
        data = source.read_bytes()
        if data.startswith(b'%YAML'):
            for key in set(re.findall(rb'guid: ([0-9a-f]{32})', data)):
                if not key.startswith(b'000000'):
                    if key not in index:
                        raise ValueError('Unbound native player asset GUID: ' + key.decode() + ' from ' + str(source))
                    candidates = index[key]
                    if len(candidates) > 1 and len({sha(path) for path in candidates}) > 1:
                        raise ValueError('Conflicting native player GUID: ' + key.decode() + ': ' + repr(candidates))
                    pending.append(sorted(candidates)[0])
    packages = project / 'Packages'
    shutil.copytree(ROOT / 'unity/Packages', packages)
    packages_after = {path for path in package_root.rglob('*') if path.is_file()}
    if packages_after != set(packages_before):
        raise RuntimeError('Native player package file list changed during preparation')
    for source, digest in packages_before.items():
        target = project / source.relative_to(ROOT / 'unity')
        if sha(source) != digest or sha(target) != digest:
            raise RuntimeError('Native player package changed during snapshot: ' + str(source))
        copied[source.relative_to(ROOT).as_posix()] = digest
    copied.update(verify_code(project, runtime, modules, selected, code))
    sync_dynamic_assets(project, copied)
    sync_sdk(project, copied)
    for relative, digest in copied.items():
        if sha(ROOT / relative) != digest:
            raise RuntimeError('Native player input changed before snapshot completion: ' + relative)
    for directory in ('Assets/Editor', 'ProjectSettings'):
        (project / directory).mkdir(parents=True, exist_ok=True)
    for name in ('ProjectVersion.txt', 'TagManager.asset'):
        source = ROOT / 'unity/ProjectSettings' / name
        digest = sha(source)
        target = project / 'ProjectSettings' / name
        shutil.copyfile(source, target)
        if sha(source) != digest or sha(target) != digest:
            raise RuntimeError('Native player project settings changed during snapshot')
        copied[source.relative_to(ROOT).as_posix()] = digest
    shutil.copyfile(fixture, project / 'Assets/Editor/HomeStoryPlayerRenderingValidation.cs')
    if sha(fixture) != fixture_hash or sha(project / 'Assets/Editor/HomeStoryPlayerRenderingValidation.cs') != fixture_hash:
        raise RuntimeError('Native player validation fixture changed during snapshot')
    copied[fixture.relative_to(ROOT).as_posix()] = fixture_hash
    (project / 'Assets/Editor/Validation.asmdef').write_text(json.dumps(dict(name='HomeNativePlayerValidation',
        includePlatforms=['Editor'], references=sorted(selected | {'Unity.ugui', 'Unity.TextMeshPro',
            'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'}))), 'utf8')
    (project / 'snapshot-inputs.json').write_text(json.dumps(copied, indent=2), 'utf8')
    print('Prepared', len(selected), 'shared modules and', len(copied), 'actual input files:', project, flush=True)


def sync(work, project, additional_roots=()):
    work, project = work.resolve(), project.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file() \
            or project.parent != work or not project.name.startswith('home-player-unity-'):
        raise ValueError('An owned native Home player snapshot is required')
    records = json.loads((project / 'snapshot-inputs.json').read_bytes())
    fixture = ROOT / 'scripts/fixtures/home_story_player_rendering_validation.cs'
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    roots = MODULE_ROOTS + list(additional_roots)
    modules, selected, _ = resolve_runtime_modules(runtime, roots)
    if set(roots) - selected:
        raise ValueError('Requested player validation module is unavailable')
    before = code_inputs(runtime, modules, selected)
    for relative, digest in records.items():
        if relative.startswith('unity/Assets/Game/Runtime/') and is_code(relative) or relative.startswith('scripts/fixtures/'):
            continue
        source = ROOT / relative
        target = project / source.relative_to(ROOT / 'unity')
        if sha(source) != digest or sha(target) != digest:
            raise RuntimeError('Native player asset/package snapshot changed; prepare a new snapshot: ' + relative)
    stage_runtime_modules(project, runtime, roots)
    copied = {relative: digest for relative, digest in records.items()
        if not (relative.startswith('unity/Assets/Game/Runtime/') and is_code(relative))}
    copied.update(verify_code(project, runtime, modules, selected, before))
    sync_dynamic_assets(project, copied)
    sync_sdk(project, copied)
    for name in ('player-animation-binding', 'player-attachments'):
        source = ROOT / 'unity/Assets/Game/Resources/Combat' / (name + '.json')
        for path in (source, Path(str(source) + '.meta')):
            digest = sha(path)
            target = project / path.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            if sha(path) != digest or sha(target) != digest:
                raise RuntimeError('Original Game application binding changed during refresh')
            copied[path.relative_to(ROOT).as_posix()] = digest
    old = project / 'Assets/Editor/HomeNativePlayerValidation.cs'
    if old.exists():
        if sha(old) != records[fixture.relative_to(ROOT).as_posix()]:
            raise RuntimeError('Previous owned native Home fixture changed')
        old.unlink()
        Path(str(old) + '.meta').unlink(missing_ok=True)
    digest = sha(fixture)
    target = project / 'Assets/Editor/HomeStoryPlayerRenderingValidation.cs'
    shutil.copyfile(fixture, target)
    if sha(fixture) != digest or sha(target) != digest:
        raise RuntimeError('Native Home fixture changed during snapshot refresh')
    copied[fixture.relative_to(ROOT).as_posix()] = digest
    (project / 'Assets/Editor/Validation.asmdef').write_text(json.dumps(dict(name='HomeNativePlayerValidation',
        includePlatforms=['Editor'], references=sorted(selected | {'Unity.ugui', 'Unity.TextMeshPro',
            'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'}))), 'utf8')
    for relative, digest in copied.items():
        if sha(ROOT / relative) != digest:
            raise RuntimeError('Native player input changed before refreshed snapshot completion: ' + relative)
    (project / 'snapshot-inputs.json').write_text(json.dumps(copied, indent=2), 'utf8')
    print('Refreshed verified native Home code and fixture:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--sync-project', type=Path)
    parser.add_argument('--module-root', action='append', default=[])
    args = parser.parse_args()
    sync(args.workspace, args.sync_project, args.module_root) if args.sync_project else prepare(args.workspace, args.module_root)
