"""Prepare existing quantity-control input/render validation with current native data."""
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
from stage_current_home_count_slider import TARGETS
TARGET, = TARGETS


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'home-count-slider-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidate = (work / 'home-count-slider-candidate.prefab').read_bytes()
    assert sha(candidate) == plan['outputs'][0]['sha256']
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    copied = {}
    def committed(name):
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty else (ROOT / name).read_bytes()
    project.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    (project / 'ProjectSettings').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Official.HomeCountControlsUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    queue = deque([TARGET, 'unity/Assets/Official/Skills/NativeText/FZY4K.ttf'])
    queue.extend([
        'unity/Assets/Official/Home/UI/CountControls/HomeCountButtons.prefab',
        'unity/Assets/Official/Home/UI/CountControls/home-count-controls-texts.json',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerGiftPageAssetCatalog.asset'])
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / 'unity/Assets/TextMesh Pro/Resources').rglob('*') if path.is_file() and not path.name.endswith('.meta'))
    sound_history = json.loads(committed('assets/reference/home-count-controls-native-source-manifest.json'))
    sound, = sound_history['audio'].values()
    sound_path, = lookup[sound['pointer']['guid']]
    queue.append(sound_path)
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        raw = candidate if name == TARGET else committed(name)
        target = project / Path(name).relative_to('unity')
        if name.endswith('.cs'):
            if not target.exists():
                folder = (ROOT / name).parent
                while not list(folder.glob('*.asmdef')) and folder != ROOT / 'unity/Assets/Game/Runtime':
                    assert not list(folder.glob('*.asmref')), ('Review assembly reference', name)
                    folder = folder.parent
                definition, = folder.glob('*.asmdef')
                assembly = json.loads(committed(definition.relative_to(ROOT).as_posix()))['name']
                stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [assembly])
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
    editor = project / 'Assets/Editor/HomeCountSliderValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/home_count_controls_native_validation.cs'
    fixture_text = fixture.read_text('utf-8-sig').replace('using Zjcs.Offline.HomeHudUI;', '')
    fixture_text = 'using UnityEngine.Rendering;\nusing UnityEngine.Rendering.Universal;\n' + fixture_text
    fixture_text = fixture_text.replace('        cameraUi=new GameObject(', '        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;\n        cameraUi=new GameObject(')
    fixture_text = fixture_text.replace('cameraUi.Render();', 'RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});')
    fixture_text = fixture_text.replace('@COUNT_SLIDER_PREFAB@', TARGET.removeprefix('unity/'))
    fixture_text = fixture_text.replace('@COUNT_BUTTONS_PREFAB@', 'Assets/Official/Home/UI/CountControls/HomeCountButtons.prefab')
    fixture_text = fixture_text.replace('@TEXT_PATH@', 'Assets/Official/Home/UI/CountControls/home-count-controls-texts.json')
    fixture_text = fixture_text.replace('target=new RenderTexture(Screen.width,Screen.height,24);', 'target=new RenderTexture(450,800,24);')
    old = '        var catalog=OfflineHomeHudAssets.LoadDefault();var soundScope=new OfflinePartnerUiSoundScope(catalog.Sound);var fonts=catalog.CreateFontService();fonts.Initialize();var clip=catalog.Sound(@SOUND_ID@u);Require(clip,"original PCM bound");'
    assert fixture_text.count(old) == 1
    history = json.loads(committed('assets/reference/home-count-controls-native-source-manifest.json'))
    audio, = history['audio'].values()
    fixture_text = fixture_text.replace(old,
        '        var assets=OfficialPartnerGiftPageAssetCatalog.LoadDefault();\n'
        '        var font=Object.Instantiate((TMP_FontAsset)assets.RegionFont);\n'
        '        font.atlasTextures=font.atlasTextures.Select(texture=>Object.Instantiate(texture)).ToArray();\n'
        '        font.material=Object.Instantiate(font.material);font.material.mainTexture=font.atlasTexture;\n'
        '        typeof(TMP_FontAsset).GetField("m_SourceFontFile",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(font,assets.SourceFont);font.fallbackFontAssetTable.Clear();\n'
        '        WorldMultiLanguageText.LanguageFont=()=>font;\n'
        '        var clip=AssetDatabase.LoadAssetAtPath<AudioClip>(AssetDatabase.GUIDToAssetPath("' + audio['pointer']['guid'] + '"));Require(clip,"original PCM bound");\n'
        '        var soundScope=new OfflinePartnerUiSoundScope(id=>id==' + str(audio['event']['id']) + 'u?clip:null);')
    fixture_text = fixture_text.replace('if(text.font)fonts.SetupFont(text.font);', 'text.font=font;')
    fixture_text = fixture_text.replace('fonts.Dispose();', 'Object.Destroy(font);')
    anchor = '        var control=sliderObject.GetComponent<SetCountSlider>();'
    assert fixture_text.count(anchor) == 1
    fixture_text = fixture_text.replace(anchor,
        '        Require(Field<string>(sliderObject.GetComponent<SetCountSlider>(),"mCountFormatKey")=="ui_common_contrast_1"&&Field<string>(sliderObject.GetComponent<SetCountSlider>(),"mZeroCountFormatKey")==string.Empty,"current serialized format keys imported");\n' + anchor)
    (editor / 'HomeCountControlsNativeValidation.cs').write_text(fixture_text, 'utf-8')
    refs = ['Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.PartnerRosterUI', 'Zjcs.Official.Partners', 'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.World.NativeLabelUI', 'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables', 'UniTask', 'Zjcs.Official.WorldUI', 'Unity.TextMeshPro', 'Unity.ugui', 'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    refs.extend(['Zjcs.Official.HomeCountControlsUI', 'Zjcs.Offline.State', 'Zjcs.Official.PartnerGiftControllerUI', 'Zjcs.Official.PartnerGiftUI'])
    (editor / 'HomeCountSliderValidation.asmdef').write_text(json.dumps(dict(name='HomeCountSliderValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if path.is_file() and not (path.suffix == '.meta' and path.with_suffix('').is_dir()):
            name = 'unity/' + path.relative_to(project).as_posix()
            raw = committed(name)
            if name not in dirty:
                assert path.read_bytes() == raw or path.read_bytes().splitlines() == raw.splitlines(), name
            path.write_bytes(raw)
            copied[name] = sha(raw)
    for path in editor.iterdir():
        if path.is_file(): copied['fixture:' + path.relative_to(project).as_posix()] = sha(path.read_bytes())
    receipt = dict(project=str(project), plan_sha256=sha((work / 'home-count-slider-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()))
    (work / 'home-count-slider-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared current quantity slider validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
