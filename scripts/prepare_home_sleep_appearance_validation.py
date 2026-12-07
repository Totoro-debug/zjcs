"""Stage a verified native player snapshot into an owned warm Unity project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(snapshot, project, work):
    validation = (ROOT / 'output/validation').resolve()
    for path in (snapshot, project, work):
        if not path.is_relative_to(validation) or not any((p / '.zjcs-validation.json').is_file()
                for p in (path, *path.parents) if p.is_relative_to(validation)):
            raise ValueError('An owned validation path is required: ' + str(path))
    records = json.loads((snapshot / 'snapshot-inputs.json').read_bytes())
    copied = {}
    for relative, expected in records.items():
        code_path = Path(relative.removesuffix('.meta'))
        if not relative.startswith('unity/') or (relative.startswith('unity/Assets/Game/Runtime/')
                and code_path.suffix in ('.cs', '.asmdef', '.asmref')):
            continue
        source = snapshot / relative[6:]
        if sha(source) != expected:
            raise ValueError('Prepared native player snapshot changed: ' + relative)
        target = project / relative[6:]
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or sha(target) != expected:
            shutil.copyfile(source, target)
        if sha(target) != expected:
            raise ValueError('Staged native player resource changed: ' + relative)
        copied[relative] = expected
    owned = [
        'Assets/Game/Runtime/Official/ProfessionUI/AppearanceRuntimeDataOverride.cs',
        'Assets/Game/Runtime/Official/ProfessionUI/AppearanceRuntimeDataOverride.cs.meta',
        'Assets/Game/Runtime/Official/HomeFastHangUpProgressUI/PlayerAppearanceOverride.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionBattlePlayerResources.cs',
        'Assets/Game/Resources/Map14/world-alone-preparation.json',
        'Assets/Game/Resources/Map14/world-alone-preparation.json.meta',
        'Assets/Game/Resources/Map16/world-alone-configuration.json',
        'Assets/Game/Resources/Map16/world-alone-configuration.json.meta']
    for relative in owned:
        source = ROOT / 'unity' / relative
        expected = sha(source)
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if sha(source) != expected or sha(target) != expected:
            raise ValueError('Owned sleep appearance code changed during staging')
        copied['unity/' + relative] = expected
    for suffix in ('', '.meta'):
        (project / ('Assets/Game/Runtime/Official/HomeFastHangUpProgressUI/AppearanceRuntimeDataOverride.cs'+suffix)).unlink(missing_ok=True)
    for name in ('HomeStoryPlayerRenderingValidation.cs', 'Validation.asmdef'):
        source = ROOT / 'scripts/fixtures/home_story_player_rendering_validation.cs' if name.endswith('.cs') else snapshot / 'Assets/Editor' / name
        target = project / 'Assets/Editor/HomeSleepAppearanceValidation' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        expected = sha(source)
        shutil.copyfile(source, target)
        if sha(source) != expected or sha(target) != expected:
            raise ValueError('Native sleep appearance fixture changed during staging')
        copied['unity/' + target.relative_to(project).as_posix()] = expected
    (work / 'sleep-appearance-inputs.json').write_text(json.dumps(copied, indent=2)+'\n', 'utf8')
    print('Staged exact native Home resources and sleep appearance:', len(copied), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('snapshot', 'project', 'workspace'):
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    stage(a.snapshot.resolve(), a.project.resolve(), a.workspace.resolve())
