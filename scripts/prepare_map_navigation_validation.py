"""Stage shared map navigation with the real original world and player model."""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules
from prepare_current_map_character_validation import prepare as prepare_character
from prepare_current_map_root_views import meta


def stage_dynamic_rule_packs(project):
    source = ROOT / 'unity/Assets/Game/Resources'
    index = source / 'Combat/passive-property-packs.json'
    paths = [index]
    paths.extend((source / 'CharacterCreation').glob('*.json'))
    for name in json.loads(index.read_bytes())['resources']:
        paths.extend(source / (name + suffix) for suffix in ('.json', '-source-manifest.json'))
    for path in paths:
        for item in (path, Path(str(path) + '.meta')):
            target = project / item.relative_to(ROOT / 'unity'); target.parent.mkdir(parents=True, exist_ok=True)
            digest = sha(item.read_bytes()); shutil.copy2(item, target)
            if sha(item.read_bytes()) != digest or sha(target.read_bytes()) != digest:
                raise ValueError('Changed passive property input: ' + str(item))


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    project = work / 'world-unity'
    if not (project / 'ProjectSettings/ProjectVersion.txt').is_file(): prepare_character(work)
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', {'Zjcs.Presentation.World'})
    stage_dynamic_rule_packs(project)
    print('Staged runtime modules:', len(modules), flush=True)
    source = ROOT / 'unity'
    files = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', 'unity/Assets'], cwd=ROOT).split(b'\0')
    def identity(name):
        path = ROOT / name.decode('utf8')
        if not name.endswith(b'.meta') or not Path(str(path)[:-5]).is_file():
            return None
        match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', path.read_bytes())
        return (match[1], Path(str(path)[:-5])) if match else None
    with ThreadPoolExecutor(max_workers=16) as pool:
        index = dict(row for row in pool.map(identity, set(files)) if row)
    print('Indexed asset GUIDs:', len(index), flush=True)
    pending = [source / path for path in (
        'Assets/Game/Resources/CharacterCreation/OfficialCharacterCreationAssetCatalog.asset',
        'Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset',
        'Assets/Game/Resources/ProfessionUI/character-textures.asset',
        'Assets/Official/World/Mainline/Visibility/Resources/World/Mainline/Visibility/Map10/visibility.json',
        'Assets/Official/World/Mainline/Visibility/Resources/World/Mainline/Visibility/Map10/bodies.json',
        'Assets/Official/World/Map/10/map10.json', 'Assets/Official/World/Map/10/map10.geom.bytes')]
    pending.extend(ROOT / name.decode('utf8') for name in set(files)
        if b'/Resources/ProfessionUI/NativeSkeletons/' in name and not name.endswith(b'.meta'))
    pending.extend(p for p in (source / 'Assets/Official/World/Map/10/Resources/Map10/Textures').iterdir() if p.is_file() and p.suffix != '.meta')
    records = {}
    while pending:
        path = pending.pop()
        key = path.relative_to(ROOT).as_posix()
        if key in records or path.suffix in ('.cs', '.asmdef', '.asmref'):
            continue
        for item in (path, Path(str(path) + '.meta')):
            if item.is_symlink() or item.is_junction(): raise ValueError('Linked validation asset: ' + str(item))
            digest = sha(item.read_bytes())
            target = project / item.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            if sha(item.read_bytes()) != digest or sha(target.read_bytes()) != digest:
                raise ValueError('Changed navigation validation asset: ' + str(item))
            records[item.relative_to(ROOT).as_posix()] = digest
        for token in set(re.findall(rb'guid: ([0-9a-f]{32})', path.read_bytes() + Path(str(path) + '.meta').read_bytes())):
            if token in index: pending.append(index[token])
    (work / 'navigation-asset-inputs.json').write_text(json.dumps(records, indent=2) + '\n', 'utf8')
    folder = project / 'Assets/Editor/MapNavigationValidation'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'Zjcs.Validation.MapNavigation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.MapNavigation', includePlatforms=['Editor'], references=sorted(modules | {'Unity.ugui'})), indent=2) + '\n', 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/map_navigation_validation.cs', folder / 'MapNavigationValidation.cs')
    print('Staged shared navigation:', len(modules), 'modules,', len(records), 'asset inputs;', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
