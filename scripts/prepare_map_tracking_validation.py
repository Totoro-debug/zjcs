"""Stage the original direction HUD and its real local services in an owned project."""
import argparse
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules


def prepare(work, code_only=False, play=False, extra=None):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    project = work / 'world-unity'
    if not (project / 'ProjectSettings/ProjectVersion.txt').is_file():
        raise ValueError('Prepare the shared map navigation project first')
    roots = {
        'Zjcs.Offline.World.MapTracking', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.TeamUI', 'Zjcs.Official.MainlandUI', 'Zjcs.Offline.CharacterCreation',
        'Zjcs.Presentation.World'}
    proof = json.loads((ROOT / 'assets/reference/official-map/current-map-tracking-assets-source-manifest.json').read_bytes())
    for binding in proof['native_scripts'].values():
        directory = (ROOT / binding['path']).parent
        while directory.is_relative_to(ROOT / 'unity/Assets/Game/Runtime'):
            definitions = list(directory.glob('*.asmdef'))
            if definitions:
                roots.add(json.loads(definitions[0].read_bytes())['name']); break
            directory = directory.parent
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', roots)
    folder = project / 'Assets/Editor/MapTrackingValidation'; folder.mkdir(parents=True, exist_ok=True)
    (folder / 'Zjcs.Validation.MapTracking.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapTracking',
        includePlatforms=['Editor'], references=sorted(modules | {'Unity.ugui', 'Unity.TextMeshPro', 'Zjcs.Official.WorldUI',
        'Zjcs.Offline.World.NativeMap14SharedEntities', 'Zjcs.Offline.World.MainlinePlayerState',
        'Zjcs.Offline.World.NativeMapRootPresentation', 'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'})), indent=2) + '\n', 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/map_tracking_validation.cs', folder / 'MapTrackingValidation.cs')
    if code_only: return
    source = ROOT / 'unity'
    files = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', 'unity/Assets'], cwd=ROOT).split(b'\0')
    def identity(name):
        path = ROOT / name.decode('utf8')
        if not name.endswith(b'.meta') or not Path(str(path)[:-5]).is_file(): return None
        with path.open('rb') as stream: match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', stream.read(256))
        return (match[1], Path(str(path)[:-5])) if match else None
    with ThreadPoolExecutor(max_workers=16) as pool:
        index = dict(row for row in pool.map(identity, set(files)) if row)
    paths = ['Assets/Game/Resources/' + p for p in (
        'WorldCameraAssets.asset',
        'Home/home-mainline-task-data.json', 'Home/home-mainline-task-data-hash.json',
        'Home/home-task-map-data.json', 'Home/home-task-map-data-hash.json',
        'Home/home-task-map-entry.json', 'Home/home-task-map-entry-hash.json',
        'Home/experience-rules.json', 'Home/level-up-properties.json',
        'Home/no-bless-properties.json', 'Home/no-bless-property-chunks.json', 'Home/no-bless-property-chunks-hash.json',
        'Map11/UI/WorldCanvas.prefab', 'Map13/Native/native-text-catalog.asset', 'Home/OfflineHomeCurrencyAssets.asset', 'Home/OfflineHomeCurrencyImages.asset',
        'Official/Progression/mainline-tasks.json', 'Official/Progression/mainline-tasks-source-manifest.json',
        'Official/Progression/material-gathering.json', 'Official/Progression/material-gathering-source-manifest.json',
        'Equipment/gem-forge-rules.json', 'Equipment/gem-forge-source-manifest.json',
        'Partners/OfficialPartnerPlayerPortraitResources.asset', 'Partners/OfficialPartnerAssetCatalog.asset',
        'ProfessionUI/scene-weapon-sources.asset', 'Partners/OfficialPartnerNpcRuntimeCatalog.asset',
        'Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
        'Treasure/treasure-task-data.json')]
    paths.extend('Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/' + p
        for p in ('AppearanceAnimNameCombineRule.asset', 'appearance-tables.json', 'skin-defaults.json'))
    paths.extend('Assets/Official/Partners/Appearance/Resources/Partners/' + p
        for p in ('appearance-resources.asset','appearance-asset-manager-config.asset'))
    pending = [source / p for p in paths]
    if play:
        prefixes = ('unity/Assets/Game/Resources/Map10/', 'unity/Assets/Official/World/Map/10/',
            'unity/Assets/Game/Resources/Map11/', 'unity/Assets/Official/World/Map/11/',
            'unity/Assets/Game/Resources/World/', 'unity/Assets/Official/World/Mainline/',
            'unity/Assets/Official/Combat/NativeSound/', 'unity/Assets/Official/World/Shared/',
            'unity/Assets/Official/Combat/HudMaterials/', 'unity/Assets/Official/Combat/HUD/',
            'unity/Assets/Official/Combat/DamageUI/', 'unity/Assets/Official/Combat/Numbers/',
            'unity/Assets/Official/Combat/Presentation/', 'unity/Assets/Official/Combat/Preparation/',
            'unity/Assets/Official/Gathering/', 'unity/Assets/Official/StoryUI/',
            'unity/Assets/Official/UI/', 'unity/Assets/Official/ProfessionAudio/',
            'unity/Assets/Game/Resources/Gathering/', 'unity/Assets/Game/Resources/MainlineMiniMap/',
            'unity/Assets/Game/Resources/Combat/', 'unity/Assets/Game/Resources/Skills/',
            'unity/Assets/Game/Resources/StoryUI/', 'unity/Assets/Game/Resources/Equipment/',
            'unity/Assets/Game/Resources/Character/', 'unity/Assets/StreamingAssets/',
            'unity/Assets/Game/Resources/Map14/Native/', 'unity/Assets/Game/Resources/Map14/UI/',
            'unity/Assets/Game/Resources/Map13/Native/', 'unity/Assets/Game/Resources/ProfessionUI/')
        catalogs = ('OfficialCommerceAssetCatalog.asset', 'OfficialCombatAssetCatalog.asset',
            'OfficialEquipmentAssetCatalog.asset', 'OfficialWorldMapAssetCatalog.asset')
        pending.extend(ROOT / name.decode('utf8') for name in set(files)
            if not name.endswith(b'.meta') and (name.decode('utf8').startswith(prefixes)
                or any(name.decode('utf8').endswith('/'+catalog) for catalog in catalogs)))
    pending.extend((source / 'Assets/Official/Combat/SceneCharacterTextures/Resources/Combat/SceneTexturePayloads').glob('*.asset'))
    for folder in ('MapTrackingNativeCurrent', 'MapTrackingDataCurrent', 'MapTrackingResourcePointsCurrent'):
        pending.extend(p for p in (source / 'Assets/Official/World/Shared' / folder).rglob('*') if p.is_file() and p.suffix != '.meta')
    if extra: pending=[ROOT / name for name in extra]
    records = {}
    while pending:
        path = pending.pop()
        key = path.relative_to(ROOT).as_posix()
        if key in records or path.suffix in ('.cs', '.asmdef', '.asmref'): continue
        for item in (path, Path(str(path) + '.meta')):
            if item.is_symlink() or item.is_junction(): raise ValueError('Linked validation input')
            digest = sha(item.read_bytes()); target = project / item.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_file() or sha(target.read_bytes()) != digest: shutil.copy2(item, target)
            if sha(item.read_bytes()) != digest or sha(target.read_bytes()) != digest: raise ValueError('Changed input: ' + str(item))
            records[item.relative_to(ROOT).as_posix()] = digest
        for token in set(re.findall(rb'guid: ([0-9a-f]{32})', path.read_bytes() + Path(str(path) + '.meta').read_bytes())):
            if token in index: pending.append(index[token])
    (work / 'tracking-asset-inputs.json').write_text(json.dumps(records, indent=2) + '\n', 'utf8')
    print('Staged tracking:', len(modules), 'modules,', len(records), 'asset inputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True); parser.add_argument('--code-only', action='store_true'); parser.add_argument('--play', action='store_true'); parser.add_argument('--asset', action='append')
    args = parser.parse_args(); prepare(args.workspace, args.code_only, args.play, args.asset)
