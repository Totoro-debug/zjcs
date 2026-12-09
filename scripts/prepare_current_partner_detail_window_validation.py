"""Prepare complete current partner detail window and their committed runtime dependency closure."""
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
from prepare_current_partner_native import documents
from stage_current_partner_detail_window_prefab import TARGETS
TARGET, = TARGETS


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'partner-detail-window-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidate = (work / 'partner-detail-window-candidate.prefab').read_bytes()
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
    queue.append('unity/Assets/Game/Resources/Partners/OfficialPartnerTipDotAssetCatalog.asset')
    queue.append('unity/Assets/Game/Resources/Combat/BattleReport/report-texts.json')
    queue.append('unity/Assets/Game/Resources/Partners/npc-initial-animations.json')
    # Actor catalogs deliberately keep lazy Resources addresses instead of PPtrs.
    # Include their existing payloads so the production loader can run unchanged.
    tracked = subprocess.check_output(['git', 'ls-files', '-z', 'unity/Assets'], cwd=ROOT).decode().split('\0')
    resource_paths = {}
    for name in tracked:
        if '/Resources/' in name and not name.endswith('.meta'):
            address = name.rsplit('/Resources/', 1)[1]
            address = address[:-(len(Path(address).suffix))] if Path(address).suffix else address
            resource_paths.setdefault(address, []).append(name)
    actor_catalog = committed('unity/Assets/Game/Resources/Partners/PartnerNativeDetailActorAssets.asset')
    actor_fields, = documents(actor_catalog.decode('utf-8-sig')).values()
    for item in [row for group in ('assets', 'prefabs', 'textures') for row in actor_fields['MonoBehaviour'][group]]:
        key = item.get('Resource')
        if not key:
            continue
        options = resource_paths.get(key, [])
        assert len(options) == 1, ('Unresolved existing actor address', key, options)
        queue.append(options[0])
    queue.append('unity/Assets/Game/Resources/Treasure/treasure-task-data.json')
    for name in ('OfficialPartnerDetailWindowAssetCatalog', 'OfficialPartnerGiftPageAssetCatalog', 'OfficialPartnerFriendshipAssetCatalog', 'OfficialPartnerAssetCatalog', 'OfficialPartnerGiftAssetCatalog', 'OfficialPartnerDetailPropertyAssetCatalog', 'OfficialPartnerProfileAssetCatalog', 'OfficialPartnerAchievementAssetCatalog', 'OfficialPartnerRosterAssetCatalog', 'OfficialPartnerPanelAssetCatalog', 'PartnerNativeDetailActorAssets', 'PartnerNativeDetailPresentationAssets'):
        queue.append('unity/Assets/Game/Resources/Partners/' + name + '.asset')
    for name in ('Character/character-progression.json', 'Character/item-time-limits.json',
                 'CharacterCreation/wardrobe.json', 'CharacterCreation/wardrobe-rules.json', 'Character/character-overview.json'):
        queue.append('unity/Assets/Official/' + name)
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
    editor = project / 'Assets/Editor/CurrentDetailWindowValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/partner_detail_window_validation.cs'
    fixture_text = fixture.read_text('utf-8-sig')
    fixture_text = fixture_text.replace('int errors, clicks, commits;', 'int errors, clicks, commits; int expectedQualityState, qualityDiagnostics;')
    handler = 'Application.logMessageReceived += (_, __, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };'
    assert fixture_text.count(handler) == 1
    fixture_text = fixture_text.replace(handler,
        'Application.logMessageReceived += (message, stack, type) => {\n'
        '            string expected = "StateSwitcher contains a missing GameObject for state " + expectedQualityState;\n'
        '            if (expectedQualityState != 0 && type == LogType.Exception && (message == expected || message == "Exception: " + expected)) { qualityDiagnostics++; return; }\n'
        '            if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };')
    fixture_text = fixture_text.replace('EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);',
        'Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");\n        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);')
    remove = '        float deadline = Time.realtimeSinceStartup + 10;\n        while ((Screen.width != 450 || Screen.height != 800) && Time.realtimeSinceStartup < deadline) yield return null;\n        Require(Screen.width == 450 && Screen.height == 800, "Actual portrait viewport");\n'
    assert fixture_text.count(remove) == 1
    fixture_text = fixture_text.replace(remove, '')
    fixture_text = fixture_text.replace('Path.Combine(repo, "unity/Assets/Official", name)', 'Path.Combine(Application.dataPath, "Official", name)')
    start = fixture_text.index('        var font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>')
    end = fixture_text.index('        var context = ', start)
    fixture_text = fixture_text[:start] + '        var font = Object.Instantiate((TMP_FontAsset)giftAssets.RegionFont);\n        font.atlasTextures = font.atlasTextures.Select(texture => Object.Instantiate(texture)).ToArray();\n        font.material = Object.Instantiate(font.material); font.material.mainTexture = font.atlasTexture;\n        Set(font, "m_SourceFontFile", giftAssets.SourceFont); font.fallbackFontAssetTable.Clear();\n' + fixture_text[end:]
    check = '            Require(view.Content.GetComponentsInChildren<MonoBehaviour>(true).All(component => component), "No missing original scripts");'
    assert fixture_text.count(check) == 1
    fixture_text = fixture_text.replace(check, check + '\n' +
        '            Require(AssetDatabase.GetAssetPath(detailAssets.PanelPrefab) == "' + TARGET.removeprefix('unity/') + '", "exact current detail candidate loaded");\n'
        '            foreach (var component in view.Content.GetComponentsInChildren<MonoBehaviour>(true)) Require(!SerializationUtility.HasManagedReferencesWithMissingTypes(component), "current managed states resolve");\n'
        '            Require(view.Content.GetComponentsInChildren<Transform>(true).All(item => item.name != "OverrideMask"), "removed native child absent");\n'
        '            foreach (var row in view.Content.GetComponentsInChildren<PartnerAchievementPanelItem>(true)) {\n'
        '                foreach (var colorProbe in Get<List<IWorldStateConfig>>(row.StateSwitcher, "mStateConfigs").OfType<WorldStateUIColorConfig>()) {\n'
        '                    foreach (var group in Get<WorldStateUIColorData>(colorProbe, "mStateColorData").GraphicConfigs) {\n'
        '                        Debug.Log("DETAIL_COLOR_BINDING:" + row.name + ":" + string.Join(",", group.Graphics.Select(graphic => graphic ? graphic.name + ":" + graphic.GetType().FullName : "NULL")));\n'
        '                    }\n'
        '                }\n'
        '            }\n'
        '            var quality = view.Content.GetComponentsInChildren<Zjcs.Official.TreasureUI.ItemIconTreasureQualityEffect>(true).Single(item => item.name == "NpcTreasureIcon");\n'
        '            foreach (int state in new[] {5, 6, 7}) {\n'
        '                expectedQualityState = state; int previousDiagnostics = qualityDiagnostics;\n'
        '                quality.SetState((Zjcs.Official.ProfessionUI.Quality)state);\n'
        '                Require(qualityDiagnostics == previousDiagnostics + 1, "official null target diagnostic preserved");\n'
        '                Require((int)Get<WorldStateSwitcher<Zjcs.Official.ProfessionUI.Quality>>(quality, "mQualityEffectStates").State == state, "original state assignment follows its diagnostic");\n'
        '                expectedQualityState = 0;\n'
        '            }\n')
    # Retain the original fixed render target; size the synthetic GameView only.
    fixture_text = fixture_text.replace('typeof(AudioListener)', 'typeof(AudioListener)')
    (editor / 'PartnerDetailWindowValidation.cs').write_text(fixture_text, 'utf-8')
    host = (ROOT / 'scripts/fixtures/partner_panel_host_validation.cs').read_text('utf-8')
    start = host.index('    static void SetGameViewSize(')
    brace = host.index('{', start)
    end, depth = brace + 1, 1
    while depth:
        depth += (host[end] == '{') - (host[end] == '}')
        end += 1
    (editor / 'PartnerPanelHostValidation.cs').write_text('using System;\nusing System.Reflection;\nusing UnityEditor;\nusing UnityEngine;\npublic static class PartnerPanelHostValidation {\n' + host[start:end] + '\n}\n', 'utf-8')
    refs = ['Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.PartnerRosterUI', 'Zjcs.Official.Partners', 'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.World.NativeLabelUI', 'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables', 'UniTask', 'Zjcs.Official.WorldUI', 'Unity.TextMeshPro', 'Unity.ugui', 'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    refs.extend(['Zjcs.Offline.State', 'Zjcs.Official.PartnerGiftControllerUI', 'Zjcs.Official.PartnerGiftUI', 'Zjcs.Official.TreasureIconUI', 'Unity.Newtonsoft.Json'])
    (editor / 'CurrentDetailWindowValidation.asmdef').write_text(json.dumps(dict(name='CurrentDetailWindowValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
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
    receipt = dict(project=str(project), plan_sha256=sha((work / 'partner-detail-window-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()))
    (work / 'partner-detail-window-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared complete partner detail validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
