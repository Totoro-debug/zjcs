"""Stage the real player graph and scene dependencies into an owned warm project."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from stage_committed_asset_closure import stage


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(project, work):
    project, work = Path(project).resolve(), Path(work).resolve()
    if project.parent.parent != ROOT / 'output/validation' or not (project.parent / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation project')
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned invocation workspace')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    roots = [
        'unity/Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset',
        'unity/Assets/Game/Resources/Home/HomeNativeEnvironmentAssets.asset',
        'unity/Assets/Official/Home/CurrentFruitTree/Resources/Home/FruitTree/Particles.prefab']
    index_path = 'unity/Assets/Game/Resources/Combat/passive-property-packs.json'
    index = json.loads(subprocess.check_output(['git', 'show', head + ':' + index_path], cwd=ROOT))
    roots.append(index_path)
    for resource in index['resources']:
        roots.extend('unity/Assets/Game/Resources/' + resource + suffix
                     for suffix in ('.json', '-source-manifest.json'))
    closure = stage(work, head, roots)
    for relative in closure:
        if Path(relative.removesuffix('.meta')).suffix in ('.cs', '.asmdef', '.asmref'):
            continue
        source = work / 'world-unity' / relative.removeprefix('unity/')
        target = project / relative.removeprefix('unity/')
        if target.is_file() and digest(target) == closure[relative]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    files = {}
    for name in ('home-player-graph-host', 'home-actor-graph-runtime', 'home-actor-schedule',
                 'home-house-native', 'home-house-outside-native', 'home-bed-native',
                 'home-native-prefab-references', 'home-actor-playables-native'):
        proof = json.loads((ROOT / f'assets/reference/{name}-source-manifest.json').read_bytes())
        if name != 'home-native-prefab-references' and proof.get('manifest') != current_version():
            raise ValueError('Selected player graph source required: ' + name)
        for key in ('outputs', 'borrowed_outputs'):
            for relative, expected in proof.get(key, {}).items():
                if relative.startswith('unity/'):
                    # The address receipt predates additional shared native
                    # services. Keep the warm project's current assembly graph.
                    if name == 'home-native-prefab-references' and relative.endswith('.asmdef'):
                        continue
                    if digest(ROOT / relative) != expected:
                        raise ValueError('Changed player graph source: ' + relative)
                    files[relative] = expected
    for relative in ('Home/home-environment-time.json', 'Home/native-theme-slots.json'):
        for suffix in ('', '.meta'):
            path = ROOT / 'unity/Assets/Game/Resources' / (relative + suffix)
            files[path.relative_to(ROOT).as_posix()] = digest(path)
    for path in (ROOT / 'unity/Assets/StreamingAssets/Home').rglob('*'):
        if path.is_file(): files[path.relative_to(ROOT).as_posix()] = digest(path)
    for relative, expected in files.items():
        source, target = ROOT / relative, project / relative.removeprefix('unity/')
        if target.is_file() and digest(target) == expected:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if digest(target) != expected: raise ValueError('Player graph staging changed: ' + relative)
    # Keep the existing project and shared actor closure; snapshot every actual
    # input so import, play and cleanup cannot silently rewrite any tested asset.
    inputs = {'unity/' + path.relative_to(project).as_posix(): digest(path)
              for path in (project / 'Assets').rglob('*') if path.is_file()}
    (work / 'player-graph-inputs.json').write_text(json.dumps(inputs, sort_keys=True), 'utf8')
    print('Staged real player graph; recorded', len(inputs), 'project inputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', required=True)
    parser.add_argument('--workspace', required=True)
    args = parser.parse_args()
    prepare(args.project, args.workspace)
