"""Prepare the current standalone panel panel and committed runtime dependency closure."""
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
from stage_current_partner_panel_prefab import TARGETS
TARGET, = TARGETS


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'partner-panel-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidate = (work / 'partner-panel-candidate.prefab').read_bytes()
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
        'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    queue = deque([TARGET, 'unity/Assets/Official/Skills/NativeText/FZY4K.ttf'])
    for name in ('OfficialPartnerStarGodAssetCatalog', 'OfficialPartnerPanelAssetCatalog', 'OfficialPartnerFriendshipAssetCatalog',
                 'OfficialPartnerAssetCatalog', 'OfficialPartnerGiftAssetCatalog', 'OfficialPartnerGiftPageAssetCatalog',
                 'OfficialPartnerRosterAssetCatalog', 'OfficialPartnerTipDotAssetCatalog'):
        queue.append('unity/Assets/Game/Resources/Partners/' + name + '.asset')
    for name in ('Character/character-progression.json', 'Character/item-time-limits.json',
                 'CharacterCreation/wardrobe.json', 'CharacterCreation/wardrobe-rules.json', 'Character/character-overview.json'):
        queue.append('unity/Assets/Official/' + name)
    queue.extend(['unity/Assets/Official/Partners/partner-rules.json', 'unity/Assets/Official/Partners/partner-properties.json',
                  'unity/Assets/Game/Resources/Official/Progression/mainline-tasks.json',
                  'unity/Assets/Game/Resources/Official/Progression/mainline-tasks-source-manifest.json'])
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / 'unity/Assets/TextMesh Pro/Resources').rglob('*') if path.is_file() and not path.name.endswith('.meta'))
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
    editor = project / 'Assets/Editor/PartnerPanelValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/partner_panel_host_validation.cs'
    fixture_text = fixture.read_text('utf-8-sig').replace('PartnerPanelHostValidation', 'CurrentPartnerPanelValidation')
    fixture_text = fixture_text.replace('        EditorSceneManager.NewScene(',
        '        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");\n        EditorSceneManager.NewScene(')
    a = fixture_text.index('        float resolutionDeadline = ')
    b = fixture_text.index('        string work = ', a)
    fixture_text = fixture_text[:a] + fixture_text[b:]
    fixture_text = fixture_text.replace('Path.Combine(repo, "unity/Assets/Official", name)', 'Path.Combine(Application.dataPath, "Official", name)')
    fixture_text = fixture_text.replace('Path.Combine(repo, "unity/Assets/Game/Resources/Official/Progression/', 'Path.Combine(Application.dataPath, "Game/Resources/Official/Progression/')
    a = fixture_text.index('        var font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>')
    b = fixture_text.index('        var pipeline = ', a)
    fixture_text = fixture_text[:a] + ('        var giftAssets = OfficialPartnerGiftPageAssetCatalog.LoadDefault();\n'
        '        var font = Object.Instantiate((TMP_FontAsset)giftAssets.RegionFont);\n'
        '        font.atlasTextures = font.atlasTextures.Select(texture => Object.Instantiate(texture)).ToArray();\n'
        '        font.material = Object.Instantiate(font.material); font.material.mainTexture = font.atlasTexture;\n'
        '        Set(font, "m_SourceFontFile", giftAssets.SourceFont); font.fallbackFontAssetTable.Clear();\n') + fixture_text[b:]
    anchor = '        var words = assets.Texts.ToDictionary(row => row.key, row => row.text);'
    assert fixture_text.count(anchor) == 1
    fixture_text = fixture_text.replace(anchor, anchor + '\n' +
        '        Zjcs.Official.World.NativeLabelUI.Framework.LanguageManager.Initialize(new CurrentPartnerPanelLocalization(key => words.TryGetValue(key, out var text) ? text : localizeRoster(key)));')
    anchor = '        view.Open(OfficialPartnerPanelAssetCatalog.Load(), context);'
    assert fixture_text.count(anchor) == 1
    fixture_text = fixture_text.replace(anchor, anchor + '\n' +
        '        Require(AssetDatabase.GetAssetPath(OfficialPartnerPanelAssetCatalog.Load().PanelPrefab) == "' + TARGET.removeprefix('unity/') + '", "exact current complete panel candidate loaded");\n' +
        '        Require(view.Content.GetComponentsInChildren<WorldUIBloomGroup>(true).Length == 0, "current removed bloom group absent");\n' +
        '        foreach (var component in view.Content.GetComponentsInChildren<MonoBehaviour>(true)) Require(component && !SerializationUtility.HasManagedReferencesWithMissingTypes(component), "all native scripts and managed states resolve");')
    anchor = '        if (error != null) Debug.LogException(error);'
    assert fixture_text.count(anchor) == 1
    fixture_text = fixture_text.replace(anchor, anchor + '\n        else Debug.Log("CURRENT_PARTNER_PANEL_PASSED: exact current native panel, actual tab pointers, roster and empty dialogue/star pages, function limits, original window animations, close/reopen, tip display and scoped disposal.");')
    (editor / 'CurrentPartnerPanelValidation.cs').write_text(fixture_text, 'utf-8')
    shutil.copy2(ROOT / 'scripts/fixtures/current_partner_panel_localization.cs', editor / 'CurrentPartnerPanelLocalization.cs')
    refs = ['Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.PartnerRosterUI', 'Zjcs.Official.Partners', 'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.World.NativeLabelUI', 'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables', 'UniTask', 'Zjcs.Official.WorldUI', 'Unity.TextMeshPro', 'Unity.ugui', 'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    refs.extend(['Zjcs.Offline.State', 'Zjcs.Official.PartnerGiftControllerUI', 'Zjcs.Official.PartnerGiftUI'])
    (editor / 'PartnerPanelValidation.asmdef').write_text(json.dumps(dict(name='PartnerPanelValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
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
    receipt = dict(project=str(project), plan_sha256=sha((work / 'partner-panel-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()))
    (work / 'partner-panel-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared partner panel validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
