"""Prepare the current hang-up repair windows and committed runtime dependency closure."""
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
from stage_current_home_hangup_repair_prefabs import TARGETS


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'home-hangup-repair-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidates = {row['path']: (ROOT / row['staged']).read_bytes() for row in plan['outputs']}
    assert set(candidates) == set(TARGETS)
    for row in plan['outputs']: assert sha(candidates[row['path']]) == row['sha256']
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
        'Zjcs.Offline.HomeUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    queue = deque(TARGETS)
    queue.extend(['unity/Assets/Game/Resources/Home/OfficialHomeRepairAssetCatalog.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerGiftPageAssetCatalog.asset',
        'unity/Assets/Official/Partners/partner-property-ui.json'])
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / 'unity/Assets/TextMesh Pro/Resources').rglob('*') if path.is_file() and not path.name.endswith('.meta'))
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        raw = candidates[name] if name in candidates else committed(name)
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
    editor = project / 'Assets/Editor/CurrentHomeHangUpRepairValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/home_repair_native_validation.cs'
    fixture_text = fixture.read_text('utf-8-sig')
    fixture_text = 'using UnityEngine.Rendering.Universal;\nusing Zjcs.Official.World.NativeLabelUI.Framework;\n' + fixture_text
    fixture_text = fixture_text.replace('HomeRepairNativeValidation', 'CurrentHomeHangUpRepairValidation')
    fixture_text = fixture_text.replace('HomeRepairNativeRunner', 'CurrentHomeHangUpRepairRunner')
    fixture_text = fixture_text.replace('HOME_REPAIR_NATIVE_PASSED', 'CURRENT_HOME_HANGUP_REPAIR_PASSED')
    start = fixture_text.index('        var pipeline = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>')
    end = fixture_text.index('        Require(assets.icons.Length', start)
    fixture_text = fixture_text[:start] + '        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;\n' + fixture_text[end:]
    start = fixture_text.index('        var source = Resources.Load<Font>')
    end = fixture_text.index('        cameraUi = ', start)
    fixture_text = fixture_text[:start] + '        var fontAssets=OfficialPartnerGiftPageAssetCatalog.LoadDefault();\n        var font=Object.Instantiate((TMP_FontAsset)fontAssets.RegionFont);font.atlasTextures=font.atlasTextures.Select(texture=>Object.Instantiate(texture)).ToArray();font.material=Object.Instantiate(font.material);font.material.mainTexture=font.atlasTexture;\n        typeof(TMP_FontAsset).GetField("m_SourceFontFile",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).SetValue(font,fontAssets.SourceFont);font.fallbackFontAssetTable.Clear();WorldMultiLanguageText.LanguageFont=()=>font;\n' + fixture_text[end:]
    anchor = '        var assets = OfficialHomeRepairAssetCatalog.LoadDefault();'
    assert fixture_text.count(anchor) == 1
    fixture_text = fixture_text.replace(anchor, anchor + '\n        assets=Object.Instantiate(assets);\n' +
        '        assets.repairPrefab=AssetDatabase.LoadAssetAtPath<GameObject>("' + TARGETS[0].removeprefix('unity/') + '");\n' +
        '        assets.repairedNotifyPrefab=AssetDatabase.LoadAssetAtPath<GameObject>("' + TARGETS[1].removeprefix('unity/') + '");\n' +
        '        Require(assets.repairPrefab && assets.repairedNotifyPrefab,"exact current candidates load");\n' +
        '        Require(!assets.repairPrefab.GetComponentsInChildren<MonoBehaviour>(true).Any(c=>c&&c.GetType().Name=="UIBloomGroup") && !assets.repairedNotifyPrefab.GetComponentsInChildren<MonoBehaviour>(true).Any(c=>c&&c.GetType().Name=="UIBloomGroup"),"removed current bloom groups absent");')
    fixture_text = fixture_text.replace('        var localization = new OfflinePartnerLocalizationService(assets.texts);', '        var localization = new OfflinePartnerLocalizationService(assets.texts);LanguageManager.Initialize(localization);')
    fixture_text = fixture_text.replace('yield return new WaitForSeconds(0.6f);', 'yield return WaitForPopupReady();')
    check = '    private IEnumerator Check()'
    assert fixture_text.count(check) == 1
    fixture_text = fixture_text.replace(check, """    private IEnumerator WaitForPopupReady()
    {
        float deadline=Time.realtimeSinceStartup+20f;
        var popup=active.GetComponent<WorldPopupWindow>();
        while(popup.State!=WorldPopupWindow.EState.Show && Time.realtimeSinceStartup<deadline) yield return null;
        Require(popup.State==WorldPopupWindow.EState.Show,"native current popup reaches Show");
        yield return new WaitForSeconds(.55f);
    }
""" + check)
    fixture_text = fixture_text.replace('new RenderTexture(608, 1080, 24)', 'new RenderTexture(450, 800, 24)')
    fixture_text = fixture_text.replace('cameraUi.Render();', 'RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});')
    (editor / 'CurrentHomeHangUpRepairValidation.cs').write_text(fixture_text, 'utf-8')
    (editor / 'OfficialDungeonPopupMask.cs').write_bytes(committed('unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonPopupMask.cs'))
    refs = ['Zjcs.Offline.HomeUI', 'Zjcs.Official.HomeUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.PartnerGiftUI', 'spine-unity', 'spine-csharp', 'Zjcs.Official.World.NativeLabelUI', 'Unity.TextMeshPro', 'Unity.ugui', 'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    (editor / 'CurrentHomeHangUpRepairValidation.asmdef').write_text(json.dumps(dict(name='CurrentHomeHangUpRepairValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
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
    receipt = dict(project=str(project), plan_sha256=sha((work / 'home-hangup-repair-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()))
    (work / 'home-hangup-repair-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared current hang-up repair validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
