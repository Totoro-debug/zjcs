"""Stage actual current island popup/container restoration and native waits."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_map10_native_audio_validation import prepare as prepare_audio
from prepare_map10_native_windows import build
from validation_assemblies import stage_runtime_modules

SOURCES = [
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs',
    'Assets/Game/Runtime/Presentation/World/NativeStoryNpcScope.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeStoryNpcs.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeStoryNpcSpawning.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryPlayables.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Story.cs',
    'Assets/Game/Resources/Map10/NativeStoryPlayables/story-registry.json',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Lifecycle.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeGround.cs',
    'Assets/Game/Runtime/Presentation/World/NativeMap12/OfficialMap12NativeWorldAssets.cs',
    'Assets/Game/Resources/Map12/Native/world-assets.asset',
    'Assets/Game/Resources/Map13/Native/map-env-data.asset',
    'Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic.asset',
    'Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic.mat',
    'Assets/Official/World/Map/13/NativeText/FZY4K.ttf',
    'Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic-Atlas.texture.asset',
    'Assets/Official/World/Map/10/Resources/Map10/Entities/catalog.json',
    'Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/MainlineSharedWorld.cs',
    'Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/MainlineSharedEntityCreation.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.SharedWorld.cs',
    'Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs',
    'Assets/Game/Runtime/Official/EntityWorldInput/WorldWillBeFollowerEntityInput.cs',
    'Assets/Game/Runtime/Official/EntityMapViews/SpineShallowEffectStatic.cs',
    'Assets/Game/Runtime/Official/EntityMapViews/ECEntityFoucsControllerView.cs',
    'Assets/Game/Runtime/Official/EntityMapViews/Zjcs.Official.EntityMapViews.asmdef',
    'Assets/Game/Runtime/Offline/NativeSpine/NativeSpineActorFadeRenderer.cs',
    'Assets/Game/Runtime/Offline/NativeSpine/Zjcs.Offline.NativeSpine.asmdef',
    'Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowBindings.cs',
    'Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowFactoryHost.cs',
    'Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowRuntime.cs',
    'Assets/Game/Runtime/Offline/StoryUI/NativePopupWindowDriver.cs',
    'Assets/Game/Runtime/Offline/StoryUI/NativeStorySceneUi.cs',
    'Assets/Game/Runtime/Offline/StoryUI/Zjcs.Offline.StoryUI.asmdef',
    'Assets/Game/Runtime/Official/StoryUiEnvironment/StoryPlayEnvMainUI.cs',
    'Assets/Game/Runtime/Official/StoryUiEnvironment/StoryPlayEnvOtherUI.cs',
    'Assets/Game/Runtime/Official/StoryUiEnvironment/Zjcs.Official.StoryUiEnvironment.asmdef',
    'Assets/Game/Runtime/Official/WindowOperations/PopupWindowOperationExtensions.cs',
    'Assets/Game/Runtime/Official/WindowOperations/PopupWindowException.cs',
    'Assets/Game/Runtime/Official/WindowOperations/PopupWindowCancelException.cs',
    'Assets/Game/Runtime/Official/WindowOperations/Zjcs.Official.WindowOperations.asmdef',
    'Assets/Game/Runtime/Official/WorldUI/IWorldPopupWindowDriver.cs',
    'Assets/Game/Runtime/Official/WorldUI/WorldPopupWindow.cs',
    'Assets/Game/Runtime/Official/WorldUI/WorldCostItemConfirmDialog.cs',
    'Assets/Game/Runtime/Presentation/World/NativeMapWindowScope.cs',
    'Assets/Game/Runtime/Presentation/World/Zjcs.Presentation.World.asmdef',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialWorldUiRenderer.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialWorldUiRenderer.NativeWindows.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeWindows.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryUiEnvironment.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryUI.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.State.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.Functions.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.HudControls.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMiniMapModule.MiniMap.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryValues.cs',
    'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeCamera.cs',
    'Assets/Game/Runtime/Official/World/Map13MiniMapWindows/WindowMask.cs']


def prepare(work):
    prepare_audio(work)
    stage_runtime_modules(work / 'world-unity', ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Offline.World.NativeMapNpcPresentation', 'Zjcs.Offline.World.NativeMap14ClientEntities', 'Zjcs.Offline.World.NativeMap14VisibilityHandlers', 'Zjcs.Official.StoryEntityMovement', 'Zjcs.Official.StoryNpcRequests', 'Zjcs.Offline.World.MainlinePlayerState'])
    for relative in ('Assets/Official/World/Map/10/NativeNpcViewsCurrent', 'Assets/Official/World/Map/10/NativeNpcPlayablesCurrent', 'Assets/Game/Resources/Map10/NativeStoryPlayables', 'Assets/Official/World/Shared/NativeEntityStoryConfigurationCurrent', 'Assets/Official/World/Shared/NativeMapLogicCompletionCurrent'):
        shutil.copytree(ROOT / 'unity' / relative, work / 'world-unity' / relative, dirs_exist_ok=True)
    build(work)
    project = work / 'world-unity'
    ground_proof = ROOT / 'assets/reference/official-map/current-island-ground-source-manifest.json'
    if ground_proof.is_file():
        ground = json.loads(ground_proof.read_bytes())
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        modules = set()
        for relative, digest in ground['outputs'].items():
            source = ROOT / relative
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise ValueError('Changed installed original island ground: ' + relative)
            destination = project / source.relative_to(ROOT / 'unity')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        for row in ground['scripts'].values():
            source = ROOT / row['path']
            if not source.is_relative_to(runtime): continue
            parent = source.parent
            while parent.is_relative_to(runtime):
                definitions = list(parent.glob('*.asmdef'))
                if definitions:
                    definition, = definitions
                    modules.add(json.loads(definition.read_bytes())['name'])
                    break
                parent = parent.parent
        stage_runtime_modules(project, runtime, sorted(modules))
    chick = ROOT / 'unity/Assets/Official/World/Map/10/NativeChickViewsCurrent'
    if chick.is_dir():
        destination = project / chick.relative_to(ROOT / 'unity')
        shutil.copytree(chick, destination, dirs_exist_ok=True)
        shutil.copy2(Path(str(chick) + '.meta'), Path(str(destination) + '.meta'))
        proof = json.loads((ROOT / 'assets/reference/official-map/current-island-chick-views-source-manifest.json').read_bytes())
        modules = {row['target']['asm'] for row in proof['managed_bindings']}
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        for row in proof['native_scripts'].values():
            source = ROOT / row['path']
            if not source.is_relative_to(runtime):
                continue
            parent = source.parent
            while parent.is_relative_to(runtime):
                definitions = list(parent.glob('*.asmdef'))
                if definitions:
                    definition, = definitions
                    modules.add(json.loads(definition.read_bytes())['name'])
                    break
                parent = parent.parent
        stage_runtime_modules(project, runtime, sorted(modules))
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_native_windows_validation.cs', folder / 'Map10NativeWindowsValidation.cs')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = '            Debug.Log("Opening island: creating isolated character");'
    if text.count(marker) != 1:
        raise ValueError('Review changed island entry before adding source container exercise')
    text = text.replace(marker, '            yield return Map10NativeWindowsValidation.Check();\n' + marker)
    marker = 'yield return Map10NativeAudioValidation.CheckEntry(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review changed audio entry before checking actual native window readiness')
    text = text.replace(marker, 'yield return Map10NativeWindowsValidation.CheckEntry(runtime);\n                ' + marker)
    marker = 'yield return StoryCameraDragRuntimeValidation.Check(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review changed camera guide before checking the native scene popup lifecycle')
    text = text.replace(marker, marker + '\n                    yield return Map10NativeWindowsValidation.CheckAfterStory(runtime);')
    # The entry observer exits immediately; persist its diagnostic before the
    # native logger can be interrupted by that exit.
    text = text.replace('            failure = message;', '            failure = message;\n'
        '            File.AppendAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-window-error.txt"), message + "\\n" + stack + "\\n");')
    entry.write_text(text, 'utf8')
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {
        'Zjcs.Offline.StoryUI', 'Zjcs.Official.WindowContainers', 'Zjcs.Official.WindowOperations',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryMasks', 'Zjcs.Official.StoryUiEnvironment', 'UniTask'})
    fixture_references = {
        'Map10NativeGroundValidation.cs': {'Zjcs.Official.World.NativeEnvironment', 'spine-unity', 'spine-csharp'},
        'Map10SavingChickValidation.cs': {'Zjcs.Offline.HomeExperienceUI', 'Zjcs.Official.HomeExperienceRules'},
        'Map10ChickRunPlayableValidation.cs': {'Zjcs.Official.StoryAnimation', 'Zjcs.Official.StoryPlayables',
            'Zjcs.Official.StoryPlayableManager', 'Zjcs.Offline.World.MainlineStoryPlayables'},
        'Map10ChickModelValidation.cs': {'Zjcs.Official.EntityViews', 'Zjcs.Official.StorySourceFade', 'Zjcs.Offline.NativeSpine',
            'spine-unity', 'spine-csharp', 'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime',
            'Zjcs.Offline.World.MainlineStoryPlayables', 'Zjcs.Official.StoryPlayables', 'Zjcs.Official.StoryPlayableManager'},
    }
    for name, references in fixture_references.items():
        if (folder / name).is_file():
            definition['references'] = sorted(set(definition['references']) | references)
    assembly.write_text(json.dumps(definition), 'utf8')
    inputs = []
    for relative in SOURCES:
        source = ROOT / 'unity' / relative
        meta = Path(str(source) + '.meta')
        if not meta.exists():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs:map10-native-windows:' + relative).hex + '\n').encode())
        for original in (source, meta):
            target = project / original.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target)
            # Field-binding provenance does not pin unrelated scene adapters or
            # other sessions' working changes in their large shared assemblies.
            if (relative.startswith('Assets/Game/Runtime/Offline/StoryUI/')
                    or relative.startswith('Assets/Game/Runtime/Official/StoryUiEnvironment/')
                    or relative.startswith('Assets/Game/Runtime/Official/WindowOperations/') or relative.endswith('/WindowMask.cs')):
                inputs.append(dict(path=original.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(original.read_bytes()).hexdigest()))
    for relative in ('Assets/Game/Runtime/Official/WindowContainers', 'Assets/Game/Runtime/Official/WindowOperations',
        'Assets/Game/Runtime/Official/World/Map13MiniMapWindows', 'Assets/Game/Runtime/Offline/StoryUI'):
        shutil.copytree(ROOT / 'unity' / relative, project / relative, dirs_exist_ok=True)
    for suffix in ('', '.meta'):
        relative = 'Assets/Official/World/Shared/WindowQueueCurrent/Resources/Window/WindowQueuePrioritySettings.asset' + suffix
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'unity' / relative, target)
    target = project / 'Assets/Game/Resources/Map10/Windows/window-bindings.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(work / 'map10-native-windows/bindings.json', target)
    validation = dict(inputs=inputs, payload_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    (work / 'map10-native-windows/validation-inputs.json').write_bytes((json.dumps(validation, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace.resolve())
