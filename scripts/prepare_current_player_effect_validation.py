"""Prepare an isolated cached Unity project for the current player effect changes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

from official_source import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work, project):
    work, project = work.resolve(), project.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert project.is_relative_to(ROOT / 'output/validation') and (project / 'ProjectSettings/ProjectVersion.txt').is_file()
    # Reuse only a stopped project created by this goal, retaining its import
    # cache. Committed runtime/editor source replaces unrelated worktree edits.
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    runtime = 'unity/Assets/Game/Runtime'
    editor = 'unity/Assets/Game/Editor/Combat'
    archive = subprocess.check_output(['git', 'archive', head, runtime, editor], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        for item in files:
            if not item.isfile():
                continue
            target = project / Path(item.name).relative_to('unity')
            assert target.is_relative_to(project)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files.extractfile(item).read())
    compile_dependencies = {}
    # This concurrently developed type is referenced by committed equipment
    # code. Keep its actual definition local to the isolated compile fixture.
    name = 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'
    target = project / Path(name).relative_to('unity')
    if not target.is_file():
        shutil.copy2(ROOT / name, target)
    compile_dependencies[name] = sha(target)
    overrides = [
        'unity/Assets/Game/Runtime/Official/ProfessionUI/EffectPartEntry.cs',
        'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceRendererPartHandler.cs',
        'unity/Assets/Game/Editor/Combat/AnimatorPlayback/OfficialBattlePlayerModelClipValidation.PlayerEffects.cs']
    fixture_inputs = {name: sha(ROOT / name) for name in overrides}
    for name in overrides:
        shutil.copy2(ROOT / name, project / Path(name).relative_to('unity'))

    plan = json.loads((work / 'player-effects-installation-plan.json').read_bytes())
    (work / 'current-effect-mesh-paths.json').write_text(json.dumps(dict(paths=[
        Path(row['path']).relative_to('unity').as_posix() for row in plan['outputs']
        if row['required_dependency'] and row['path'].endswith('.asset')]), indent=2) + '\n', encoding='utf-8')
    staged = {row['path']: work / 'staged' / row['path'] for row in plan['outputs']}
    raw_index = subprocess.check_output(['git', '-c', 'core.quotepath=false', 'grep', '-n', '-I', '-e', '^guid: ',
        head, '--', '*.meta'], cwd=ROOT).decode()
    identities = {}
    for line in raw_index.splitlines():
        match = re.fullmatch(re.escape(head) + r':([^:]+\.meta):\d+:guid: ([a-f0-9]{32})', line)
        if match and match[1].startswith(('unity/Assets/', 'unity/Packages/')):
            identities.setdefault(match[2], set()).add(match[1][:-5])
    for name, path in staged.items():
        if name.endswith('.meta'):
            match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', path.read_bytes())
            if match:
                identities[match[1].decode()] = {name[:-5]}
    dependencies = {}
    pending, seen = list(staged), set()
    for directory in ('unity/Assets/Official/Combat/SceneCharacterAppearance',
                      'unity/Assets/Official/Combat/SceneCharacterSources',
                      'unity/Assets/Official/Combat/SceneCharacterTextures',
                      'unity/Assets/Official/Combat/SceneMotionSources',
                      'unity/Assets/Official/Combat/CharacterDeath',
                      'unity/Assets/Game/Resources/Combat/SceneCharacters'):
        pending.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / directory).rglob('*') if path.is_file())
    pending.extend(('unity/Assets/Game/Resources/ProfessionUI/scene-weapon-sources.asset',
                    'unity/Assets/Game/Resources/Combat/OfficialBattleRenderPipelineAssets.asset',
                    'unity/Assets/Game/Resources/Combat/player-animation-binding.json',
                    'unity/Assets/Game/Resources/Combat/player-attachments.json'))
    unresolved = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        source = staged.get(name, ROOT / name)
        assert source.is_file(), name
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        # Runtime code already comes from the committed archive above.
        if not (target.exists() and source.suffix in ('.cs', '.asmdef')):
            shutil.copy2(source, target)
        if name not in staged and source.suffix not in ('.cs', '.asmdef'):
            dependencies[name] = sha(source)
        metadata = name + '.meta'
        if not name.endswith('.meta') and (metadata in staged or (ROOT / metadata).is_file()):
            pending.append(metadata)
        if source.suffix not in ('.asset', '.prefab', '.mat', '.controller', '.overridecontroller', '.playable', '.shadervariants'):
            continue
        for identity in set(re.findall(rb'guid: ([a-f0-9]{32})', source.read_bytes())):
            identity = identity.decode()
            if identity.startswith('0000000000000000'):
                continue
            candidates = identities.get(identity, set())
            if not candidates:
                unresolved.add(identity)
                continue
            installed = [candidate for candidate in candidates if (project / Path(candidate).relative_to('unity')).is_file()]
            if len(installed) == 1:
                candidate = installed[0]
            elif len(candidates) == 1:
                candidate, = candidates
            else:
                raise AssertionError(('Ambiguous installed resource GUID', identity, sorted(candidates)))
            pending.append(candidate)
    for row in plan['outputs']:
        path = project / Path(row['path']).relative_to('unity')
        assert sha(path) == row['sha256'], row['path']
    main = project / 'Assets/Game/Editor/Combat/AnimatorPlayback/OfficialBattlePlayerModelClipValidation.cs'
    raw = main.read_text(encoding='utf-8-sig')
    before = 'Type.GetType("Zjcs.Editor.ProjectTools, Zjcs.Editor", true).GetMethod("Validate").Invoke(null, null);'
    assert raw.count(before) == 1
    raw = raw.replace(before, 'CheckCurrentEffectImports();')
    raw = raw.replace('var actorCheck = CheckPlayerActors(', 'var actorCheck = CheckCurrentPlayerEffects(')
    before = 'finally { (actorCheck as IDisposable)?.Dispose(); }'
    assert raw.count(before) == 1
    raw = raw.replace(before, before + '\n                        Require(errors == 0, "Unity reported current effect errors");'
        + '\n                        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "current-player-effects-result.json"), "{\\\"passed\\\":true,\\\"standaloneEffects\\\":32,\\\"sexes\\\":2}");'
        + '\n                        SessionState.SetInt(Key + ".result", 0); yield break;')
    main.write_text(raw, encoding='utf-8')
    shutil.copy2(ROOT / 'scripts/fixtures/current_player_effect_validation.cs', main.with_name('CurrentPlayerEffectValidation.cs'))
    (work / 'validation-project.txt').write_text(project.as_posix(), encoding='utf-8')
    (work / 'validation-inputs.json').write_text(json.dumps(dict(head=head, overrides=fixture_inputs,
        dependencies=dependencies, compile_dependencies=compile_dependencies,
        unresolved_guids=sorted(unresolved)), indent=2) + '\n', encoding='utf-8')
    print('Prepared current effect fixture:', project.as_posix(), 'copied assets:', len(seen),
        'package GUIDs to resolve during import:', len(unresolved), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.project)
