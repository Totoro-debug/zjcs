"""Stage actual entry resources and their GUID dependencies in an owned project."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from collections import deque
from pathlib import Path

from official_apk import ROOT
from prepare_current_world_camera_validation import prepare as prepare_camera
from validation_assemblies import stage_runtime_modules, resolve_runtime_modules

COMMON_COMBAT_RESOURCES = (
    'Boss/Resources/Combat/Boss/HpAndShieldBar.prefab',
    'NpcMecanim/Resources/Combat/NpcMecanim/catalog.asset',
    'Timeline/Resources/Combat/OfficialBattleTimelineAssets.asset',
    'PartnerHpBars/Resources/Combat/PartnerHpBars/ScriptableConfig/Modules/Fight/GamePlayManagerConfig.asset',
    'RoundUI/Resources/Combat/RoundUI/GameRoundScene.prefab',
    'RoundUI/Resources/Combat/RoundUI/PortraitAssets.asset',
    'RoundUI/Resources/Combat/RoundUI/RoundUI.prefab',
    'SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceConfig.asset',
    'SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceAnimNameCombineRule.asset',
    'SceneCharacterAppearance/Resources/Combat/SceneAppearance/PlayerModel_Game.prefab',
    'SceneCharacterAppearance/Resources/Combat/SceneAppearance/player-animators.asset',
    'WeaponTextures/Resources/Combat/Weapons/texture-resources.asset',
    'PlayerEffects/Resources/Combat/PlayerEffects/catalog.asset',
    'Speed/Resources/Combat/Speed/FightMainPanelSpeedUI.prefab',
    'StageStatusUI/Resources/Combat/StageStatusUI/FightStageStatusDialog.prefab',
    'StageStatusUI/Resources/Combat/StageStatusUI/StageStatus.prefab',
    'Status/Resources/Combat/Status/BattleStatusItem.prefab',
    'SummonRoleViews/Resources/Combat/SummonRoleViews/Graphs/Prefabs/Playables/playable_die_1.prefab',
    'CommonMovementSkillGraphs/Resources/Combat/CommonMovementSkillGraphs/Prefabs/EcEntity/Fight/FightSkill/Move/19810/19810.prefab',
    'SkillGraphRuntime/Resources/Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/Move/19810/19810.prefab',
    'SkillGraphRuntime/Resources/Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/16020/16020.prefab',
    'SkillGraphRuntime/Resources/Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/16020/16021.prefab',
    'SkillGraphRuntime/Resources/Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/16020/16022.prefab',
)


def copy_current(source, target):
    target = Path(target)
    if target.exists() and source.stat().st_size == target.stat().st_size and source.stat().st_mtime_ns == target.stat().st_mtime_ns:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def resolved_package_caches(project):
    # A fresh validation project has not run Package Manager yet. Only borrow
    # GUID identities from the exact registry versions in its copied lockfile.
    lock = json.loads((project / 'Packages/packages-lock.json').read_bytes())
    for name, entry in lock['dependencies'].items():
        if entry.get('source') != 'registry':
            continue
        for cache in (project / 'Library/PackageCache', ROOT / 'unity/Library/PackageCache'):
            folder = cache / (name + '@' + entry['version'])
            if folder.is_dir():
                yield folder
                break


def stage_story_graph(project):
    relative = 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
    proof = json.loads((ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json').read_bytes())
    source = ROOT / relative
    if proof['output']['path'] != relative or hashlib.sha256(source.read_bytes()).hexdigest() != proof['output']['sha256']:
        raise ValueError('Current island story graph differs from its source receipt')
    copy_current(source, project / 'Assets/Resources/StoryCameraValidation/island-stories.json')


def island_battle_scene_resources():
    catalog_path = ROOT / 'unity/Assets/Official/Combat/Scenes/Resources/BattleScenes/catalog.json'
    scenes = json.loads(catalog_path.read_bytes())['scenes']
    battles = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/map10-battle-runtime.json').read_bytes())
    resource_root = catalog_path.parent.parent
    result = {catalog_path}
    for battle in battles['battleScenes']:
        scene, = [row for row in scenes if row['gameId'] == battle['GameId']]
        if scene['sceneName'] != battle['FightComponent']['SceneName']:
            raise ValueError('The island battle scene and environment binding differ')
        result.add(resource_root / (scene['geometryResource'] + '.bytes'))
        for key in ('dayLayers', 'nightLayers'):
            result.update(resource_root / (row['geometryResource'] + '.bytes') for row in scene[key])
        result.update(resource_root / (row['resource'] + '.png') for row in scene['textures'])
    return sorted(result)


def shared_battle_graph_resources(playback_source=None):
    source = playback_source or ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleSkillGraphPlayback.cs'
    body = source.read_text('utf-8-sig').split('public void BindGridEntities(', 1)[1].split('public void BindPlayerClonePrefabs(', 1)[0]
    catalogs = {'Combat/grid-entities', 'Combat/air-combo', *re.findall(r'"(Combat/[^"\n]+)"', body)}
    files = subprocess.run(['rg', '--files', 'unity/Assets', '-g', '*.prefab'], cwd=ROOT,
                           check=True, capture_output=True, text=True, encoding='utf8').stdout.splitlines()
    prefabs = {}
    for name in files:
        path = ROOT / name
        if 'Resources' not in path.parts: continue
        key = Path(*path.parts[path.parts.index('Resources') + 1:]).with_suffix('').as_posix()
        prefabs.setdefault(key, []).append(path)
    result = set()
    for catalog in sorted(catalogs):
        path = ROOT / 'unity/Assets/Game/Resources' / (catalog + '.json')
        data = json.loads(path.read_bytes())
        result.add(path)
        for graph in data['graphs']:
            if 'resource' not in graph: continue
            matches = prefabs.get(graph['resource'], [])
            if len(matches) != 1: raise ValueError('Resolve original battle graph resource: ' + graph['resource'])
            result.add(matches[0])
    return sorted(result)


def island_battle_skill_resources():
    # Native entity catalogs use string addresses. A GUID-only walk from the
    # entry UI cannot discover skills first used by later island monsters.
    base = ROOT / 'unity/Assets/Game/Resources'
    battle = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/map10-battle-runtime.json').read_bytes())
    required = {skill['EntityId'] for roster in battle['monsterRosters'] for wave in roster['Waves']
        for unit in wave['Units'] for kind in ('ActiveSkills', 'PassiveSkills')
        for skill in unit.get(kind, []) if isinstance(skill, dict) and skill.get('EntityId', 0) > 0}
    index = json.loads((base / 'Combat/skill-native-graph-sources.json').read_bytes())
    bindings = {}
    for resource in index['resources']:
        path = base / (resource + '.json')
        metadata = json.loads(Path(str(path.with_suffix('')) + '-source-manifest.json').read_bytes())
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != metadata['output_sha256']:
            raise ValueError('Changed native island skill catalog: ' + str(path))
        bindings.update({row['skill_entity_id']: row['entity_resource'] for row in json.loads(raw)['skills']})
    prefix = ROOT / 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources'
    result = set()
    for identity in sorted(required):
        # A baseline folder includes that skill's original skill, hit, damage,
        # move-action and playable prefabs; their remaining GUID dependencies
        # continue through the shared asset-closure resolver below.
        resource = bindings[identity]
        candidates = [prefix / (resource + '.prefab')]
        if not candidates[0].is_file():
            files = subprocess.run(['rg', '--files', 'unity/Assets', '-g', Path(resource).name + '.prefab'],
                cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf8').stdout.splitlines()
            suffix = '/Resources/' + resource + '.prefab'
            candidates = [ROOT / path for path in files if Path(path).as_posix().endswith(suffix)]
        if len(candidates) != 1 or not candidates[0].is_file():
            raise ValueError('Resolve actual island monster native skill: ' + resource)
        result.update(path for path in candidates[0].parent.rglob('*') if path.is_file() and path.suffix != '.meta')
    warlock = ROOT / 'unity/Assets/Official/Combat/WarlockExplosionSkillGraphs/Resources'
    if warlock.is_dir():
        result.update(path for path in warlock.rglob('*') if path.is_file() and path.suffix != '.meta')
    shared_global = ROOT / ('unity/Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/'
        'Prefabs/EcEntity/Fight/FightSkill/Global')
    if shared_global.is_dir():
        result.update(path for path in shared_global.rglob('*') if path.is_file() and path.suffix != '.meta')
    return sorted(result)


def prepare(work, prune_unused_combat=False, resources_only=None):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    assembly_path = project / 'Assets/Editor/OpeningIslandEntryValidation/OpeningIslandEntryValidation.asmdef'
    retained_references = set(json.loads(assembly_path.read_bytes()).get('references', [])) if assembly_path.is_file() else set()
    if not resources_only: prepare_camera(work)
    elif not project.is_dir(): raise ValueError('Stage the owned entry project before adding resources')
    result = subprocess.run(['rg', '-n', '--no-heading', '--color', 'never',
        '^guid: [a-f0-9]{32}', 'unity/Assets', 'unity/Packages', '-g', '*.meta'],
        cwd=ROOT, check=False, capture_output=True, text=True, encoding='utf8')
    if result.returncode not in (0, 1): raise RuntimeError(result.stderr)
    index = {}
    for line in result.stdout.splitlines():
        match = re.match(r'(.+):\d+:guid: ([a-f0-9]{32})$', line)
        if not match: raise ValueError('Unexpected GUID index record: ' + line)
        path = ROOT / match[1][:-5]
        index.setdefault(match[2], []).append(path)
    package_guids = set()
    for folder in (*resolved_package_caches(project),
                   Path('D:/Tool/Unity/Editor/Data/Resources/PackageManager/BuiltInPackages')):
        if not folder.is_dir(): continue
        found = subprocess.run(['rg', '--no-ignore', '--hidden', '--no-filename', '--only-matching',
            '^guid: [a-f0-9]{32}', str(folder), '-g', '*.meta'], check=False, capture_output=True, encoding='utf8')
        if found.returncode not in (0, 1): raise RuntimeError(found.stderr)
        package_guids.update(line.partition('guid: ')[2] for line in found.stdout.splitlines())
    seeds = []
    shaders = {}
    for choices in index.values():
        for path in choices:
            if path.suffix == '.shader' and path.is_file():
                shader_name = re.search(r'\bShader\s+"([^"]+)"', path.read_text('utf8'))
                if shader_name: shaders.setdefault(shader_name[1], []).append(path)
            if resources_only:
                continue
            relative = path.relative_to(ROOT / 'unity')
            if 'Resources' in relative.parts:
                at = relative.parts.index('Resources')
                if len(relative.parts) > at + 1 and relative.parts[at + 1] in ('ProfessionUI', 'Map10', 'StoryUI', 'Story', 'MapTracking', 'MainlineMiniMap') and path.is_file():
                    seeds.append(path)
                if Path(*relative.parts[at + 1:]).as_posix() in (
                    'Map13/Native/native-text-catalog.asset', 'Map13/Native/combat-rating-config.asset',
                    'Home/OfflineHomeCurrencyAssets.asset', 'Home/OfflineHomeCurrencyImages.asset',
                    'Partners/appearance-resources.asset', 'Partners/appearance-asset-manager-config.asset'):
                    seeds.append(path)
                if path.name == 'OfficialBattleHudMaterialAssets.asset': seeds.append(path)
                if relative.as_posix().endswith('/Resources/World/Mainline/Fog/Map10.prefab'): seeds.append(path)
                if relative.as_posix() == 'Assets/Game/Resources/Map14/Native/entity-sprite-catalog.asset': seeds.append(path)
                # Shared progression uses string-loaded configuration catalogs.
                if path.suffix == '.json' and path.is_file(): seeds.append(path)
    for relative in ('Assets/Game/Resources/Character', 'Assets/Game/Resources/CharacterCreation',
                     'Assets/Game/Resources/Equipment', 'Assets/Game/Resources/Partners',
                     'Assets/Game/Resources/Skills', 'Assets/Game/Resources/Startup',
                     'Assets/Game/Resources/World', 'Assets/Game/Resources/Commerce',
                     'Assets/Game/Resources/ProfessionUI', 'Assets/Game/Resources/Combat',
                     'Assets/Official/World/Map/10/Resources', 'Assets/StreamingAssets',
                     'Assets/Official/Combat/NativeSound/Packages'):
        if resources_only:
            break
        folder = ROOT / 'unity' / relative
        if not folder.is_dir(): continue
        seeds.extend(path for path in folder.rglob('*') if path.is_file() and path.suffix != '.meta')
    # Map10 uses the shared task row and award list. Award list children and
    # icon templates are loaded by string, so prefab GUID traversal cannot
    # discover them. Include the same runtime assets as ShowStaminaAward.
    seeds.append(ROOT / 'unity/Assets/Game/Resources/Map11/UI/TaskListItem.prefab')
    seeds.extend(ROOT / 'unity/Assets/Game/Resources/Map11/UI' / name for name in (
        'AwardListPanel.prefab', 'AwardListPanelItem.prefab', 'ItemAwardIcon.prefab',
        'ItemIconDefault.prefab', 'ItemIconEquip.prefab', 'ItemIconSkill.prefab',
        'ItemIconTreasure.prefab', 'DynamicItems.asset'))
    seeds.append(ROOT / 'unity/Assets/TextMesh Pro/Resources/TMP Settings.asset')
    seeds.append(ROOT / 'unity/Assets/Official/Partners/Appearance/Resources/Partners/appearance-asset-manager-config.asset')
    seeds.append(ROOT / 'unity/Assets/Official/Combat/NpcPortraits/Resources/Combat/OfficialBattleNpcPortraitCatalog.asset')
    seeds.append(ROOT / 'unity/Assets/Official/Shared/SystemMessages/Resources/UI/SystemMessages/SystemMsgPanel.prefab')
    seeds.append(ROOT / 'unity/Assets/Official/Combat/EmbeddedMonsterMecanim/Resources/Combat/EmbeddedMonsterMecanim/catalog.asset')
    seeds.extend(path for path in (ROOT / 'unity/Assets/Official/Combat/DamageUI/Resources').rglob('*')
                 if path.is_file() and path.suffix != '.meta')
    seeds.extend(path for path in (ROOT / 'unity/Assets/Official/Combat/HUD/Resources').rglob('*')
                 if path.is_file() and path.suffix != '.meta')
    seeds.extend(path for path in (ROOT / 'unity/Assets/Official/Combat/SceneCharacterTextures/Resources').rglob('*')
                 if path.is_file() and path.suffix != '.meta')
    seeds.extend(path for folder in ('WeaponTextures/Resources', 'CharacterShadows/Resources', 'CharacterDeath/Resources', 'GroundEffects/Resources',
                                     'NativeMonsters/Resources', 'NativeMonsterAppearance/Resources', 'CommonMovementSkillGraphs/Resources')
                 for path in (ROOT / 'unity/Assets/Official/Combat' / folder).rglob('*')
                 if path.is_file() and path.suffix != '.meta')
    seeds.extend(ROOT / 'unity/Assets/Official/Combat' / path for path in COMMON_COMBAT_RESOURCES)
    # Shared map gathering mounts authored model and award bindings by string.
    seeds.extend(path for folder in ('GatheringNativeCurrent', 'GatheringCurrent')
                 for path in (ROOT / 'unity/Assets/Official/World/Shared' / folder / 'Resources').rglob('*')
                 if path.is_file() and path.suffix != '.meta')
    if not resources_only: seeds.extend(island_battle_scene_resources())
    if not resources_only: seeds.extend(island_battle_skill_resources())
    if not resources_only: seeds.extend(shared_battle_graph_resources())
    if resources_only:
        seeds = [(ROOT / 'unity' / path).resolve() for path in resources_only]
        if any(not path.is_relative_to(ROOT / 'unity/Assets') for path in seeds):
            raise ValueError('Additional validation resources must come from repository Unity assets')
        if any(not path.exists() or path.is_symlink() for path in seeds):
            raise ValueError('Additional validation resource paths must exist and must not be links')
        seeds = [file for path in seeds for file in (path.rglob('*') if path.is_dir() else [path])
                 if file.is_file() and file.suffix != '.meta']
    # The camera-only fixture starts with the built-in renderer. Full map entry
    # must use the same pipeline and quality settings as the actual game.
    seeds.extend(ROOT / 'unity/ProjectSettings' / name for name in ('GraphicsSettings.asset', 'QualitySettings.asset'))
    pending = deque(seeds); seen = set(); modules = {'Zjcs.Presentation.World'}
    cache_path = work / 'opening-island-entry-dependencies.json'
    cache_key = hashlib.sha256(json.dumps({key: [p.relative_to(ROOT).as_posix() for p in paths]
        for key, paths in index.items()}, sort_keys=True).encode()).hexdigest()
    cache = json.loads(cache_path.read_bytes()) if cache_path.exists() else {}
    if cache.get('index') != cache_key: cache = {'index': cache_key, 'files': {}}
    script_root = ROOT / 'unity/Assets/Game/Runtime'
    binary = {'.png', '.jpg', '.ogg', '.wav', '.pck', '.bytes', '.ttf', '.otf', '.dll', '.mp4'}
    refs = re.compile(rb'guid: ([a-f0-9]{32})')
    while pending:
        path = pending.popleft()
        if path in seen: continue
        if not path.is_file() or path.is_symlink(): raise ValueError('Missing or linked entry dependency: ' + str(path))
        seen.add(path)
        if path.suffix == '.cs' and path.is_relative_to(script_root):
            for parent in path.parents:
                definitions = list(parent.glob('*.asmdef'))
                references = list(parent.glob('*.asmref'))
                if definitions or references:
                    if len(definitions) + len(references) != 1: raise ValueError('Ambiguous assembly owner: ' + str(path))
                    if definitions: name = json.loads(definitions[0].read_bytes())['name']
                    else:
                        name = json.loads(references[0].read_bytes())['reference']
                        if name.startswith('GUID:'):
                            owners = index.get(name[5:], [])
                            if len(owners) != 1: raise ValueError('Resolve assembly reference: ' + str(references[0]))
                            name = json.loads(owners[0].read_bytes())['name']
                    modules.add(name); break
                if parent == script_root: raise ValueError('Entry script has no assembly owner: ' + str(path))
        metadata = Path(str(path) + '.meta')
        relative = path.relative_to(ROOT).as_posix()
        stamp = [path.stat().st_size, path.stat().st_mtime_ns]
        if metadata.exists(): stamp.extend([metadata.stat().st_size, metadata.stat().st_mtime_ns])
        cached = cache['files'].get(relative)
        if cached and cached['stamp'] == stamp:
            pending.extend(ROOT / name for name in cached['dependencies'])
            continue
        dependencies = []
        texts = [metadata.read_bytes()] if metadata.exists() else []
        if path.suffix not in binary:
            if relative == 'unity/Assets/Game/Resources/World/OfficialWorldMapAssetCatalog.asset':
                catalog_text = path.read_text('utf-8-sig')
                rows = re.findall(r'(?ms)^  - ClassId: (\d+)\n(.*?)(?=^  - ClassId: |\Z)', catalog_text)
                map10_rows = [body for class_id, body in rows if int(class_id) == 10]
                if len(map10_rows) != 1:
                    raise ValueError('Official world map catalog must contain exactly one Map10 entry')
                texts.append(map10_rows[0].encode('utf8'))
            else:
                texts.append(path.read_bytes())
        if path.suffix in ('.shader', '.cginc', '.hlsl'):
            source = path.read_text('utf8')
            for include in re.findall(r'#include\s+"([^"]+)"', source):
                dependency = (path.parent / include).resolve()
                if dependency.is_file() and dependency.is_relative_to(ROOT / 'unity'):
                    dependencies.append(dependency)
            for fallback in re.findall(r'\bFallback\s+"([^"]+)"', source, re.I):
                candidates = shaders.get(fallback, [])
                if len(candidates) > 1: raise ValueError('Ambiguous shader fallback: ' + fallback)
                dependencies.extend(candidates)
        # OfficialWorldMapAssetCatalog is a lazy directory: LoadMap reads only
        # the requested ClassId. The opening island acceptance executes Map10,
        # so unrelated map rows must not drag their retired definitions into
        # this isolated dependency closure. Keep the production catalog itself
        # byte-for-byte intact in the staged project.
        for text in texts:
            for key in set(refs.findall(text)):
                key = key.decode()
                if key.startswith('0000000000000000'): continue
                choices = index.get(key, [])
                if not choices:
                    if key in package_guids: continue
                    raise ValueError('Resolve entry GUID dependency ' + key + ' from ' + str(path))
                if len(choices) != 1:
                    raise ValueError('Resolve ambiguous entry GUID ' + key + ': ' + str(choices))
                dependencies.append(choices[0])
        cache['files'][relative] = dict(stamp=stamp, dependencies=[p.relative_to(ROOT).as_posix() for p in dependencies])
        pending.extend(dependencies)
    cache_path.write_text(json.dumps(cache), 'utf8')
    print('Entry asset closure:', len(seen), 'files,', round(sum(p.stat().st_size for p in seen) / 1024 ** 2), 'MiB', flush=True)
    if prune_unused_combat:
        # Remove only excess source copies from this owned validation clone;
        # never touch repository inputs, package caches or another project.
        removed = 0
        for relative in ('Assets/Official/Combat', 'Assets/Game/Resources/Combat'):
            folder = (project / relative).resolve()
            if not folder.is_relative_to(project.resolve()): raise ValueError('Unsafe validation asset target')
            for copied in folder.rglob('*'):
                if not copied.is_file() or copied.suffix == '.meta': continue
                original = ROOT / 'unity' / copied.relative_to(project)
                if original.is_relative_to(ROOT / 'unity/Assets/Official/Combat/NativeSound/Plugins') \
                    or original.is_relative_to(ROOT / 'unity/Assets/Official/Combat/NativeSound/Resources'):
                    continue
                if original in seen or not original.is_file(): continue
                if copied.is_symlink() or not copied.resolve().is_relative_to(project.resolve()):
                    raise ValueError('Preserve linked validation asset: ' + str(copied))
                copied.unlink(); removed += 1
                metadata = Path(str(copied) + '.meta')
                if metadata.is_file() and not metadata.is_symlink(): metadata.unlink()
        print('Removed excess owned validation combat copies:', removed, flush=True)
    for path in seen:
        destination = project / path.relative_to(ROOT / 'unity')
        copy_current(path, destination)
        metadata = Path(str(path) + '.meta')
        if metadata.exists(): copy_current(metadata, str(destination) + '.meta')
    if resources_only:
        _, existing, _ = resolve_runtime_modules(script_root, ['Zjcs.Presentation.World'])
        installed = {json.loads(path.read_bytes())['name'] for path in (project / 'Assets/Game/Runtime').rglob('*.asmdef')}
        if modules - existing - installed:
            raise ValueError('Stage added entry assemblies first: ' + repr(sorted(modules - existing - installed)))
        return
    else:
        stage_runtime_modules(project, script_root, sorted(modules))
    stage_story_graph(project)
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/opening_island_entry_validation.cs', folder / 'OpeningIslandEntryValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/map10_dialogue_gap_validation.cs', folder / 'Map10DialogueGapValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/story_world_camera_motion_validation.cs', project / 'Assets/Editor/StoryWorldCameraMotionValidation.cs')
    (folder / 'OpeningIslandEntryValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.OpeningIslandEntry', includePlatforms=['Editor'], references=sorted(retained_references | {
            'Zjcs.Presentation.World', 'Zjcs.Presentation.Character', 'Zjcs.Offline.CharacterCreation', 'Zjcs.Offline.Equipment',
            'Zjcs.Offline.Progression', 'Zjcs.Offline.State', 'Zjcs.Offline.World', 'Zjcs.Official.World', 'Zjcs.Offline.World.NativeCamera',
            'Zjcs.Offline.World.MapGridVisibility', 'Zjcs.Official.World.NativeTerrain', 'Unity.Newtonsoft.Json',
            'Zjcs.Official.HomeCameraInput',
            'Zjcs.Official.World.NativeCamera', 'Zjcs.Official.WorldUI', 'Unity.ugui', 'Unity.TextMeshPro', 'Cinemachine'}))), 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--prune-unused-combat', action='store_true')
    parser.add_argument('--resource', action='append', help='Add only this Unity-relative resource or folder and its dependencies')
    args = parser.parse_args()
    if args.resource and args.prune_unused_combat: parser.error('Resource-only staging cannot prune the entry closure')
    prepare(args.workspace, args.prune_unused_combat, args.resource)
