"""Prepare the current background mesh particles and committed runtime dependency closure."""
import argparse
from collections import deque
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_source import ROOT
from inventory_resource_source_versions import sha
from validation_assemblies import resolve_runtime_modules, copy_modules
from stage_current_home_quick_buy_window import TARGETS
TARGET,=TARGETS


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'home-quick-buy-window-plan.json').read_bytes())
    data_plan=json.loads((work/'home-quick-buy-data-plan.json').read_bytes())
    plan['outputs'].extend(data_plan['outputs']);plan['inputs'].update(data_plan['inputs'])
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    candidates = {row['path']: (ROOT / row['staged']).read_bytes() for row in plan['outputs']}
    for row in plan['outputs']: assert sha(candidates[row['path']]) == row['sha256']
    lookup = json.loads((work / 'catalog-reference-guid-paths.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    owned=set(json.loads((work/'quick-buy-code-preimages.json').read_bytes()))
    for name in ('HomeQuickBuyLimitRules','QuickBuyItemOptions'):
        path='unity/Assets/Game/Runtime/Official/HomeCurrencyWindowsUI/'+name+'.cs';owned.update((path,path+'.meta'))
    for name in ('OfflineHomeQuickBuyGroupCatalog','OfflineWishQuickBuyOperations'):
        path='unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/'+name+'.cs';owned.update((path,path+'.meta'))
    path='unity/Assets/Game/Runtime/Offline/Progression/IOfflineWishQuickBuyOperations.cs';owned.update((path,path+'.meta'))
    for name in owned:
        if name.endswith('.meta'):
            guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/name).read_bytes())[1].decode();lookup[guid]=[name[:-5]]
    for name,raw in candidates.items():
        if name.endswith('.meta'):
            guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',raw)[1].decode();lookup[guid]=[name[:-5]]
    copied = {}
    tracked = set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))
    def stage_runtime_modules(project, runtime, roots):
        modules, selected, _ = resolve_runtime_modules(runtime, roots)
        modules = {name:path for name,path in modules.items() if path.relative_to(ROOT).as_posix() in tracked and (str(path.relative_to(ROOT)).replace('\\','/')+'.meta') in tracked}
        assert selected.issubset(modules), ('Required module is not committed',selected-set(modules))
        copy_modules(project,runtime,modules,selected)
    def committed(name):
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty and name not in owned else (ROOT / name).read_bytes()
    project.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    (project / 'ProjectSettings').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Offline.HomeCurrencyUI', 'Zjcs.Offline.CharacterCreation', 'Zjcs.Offline.HomeHudUI', 'Zjcs.Offline.HomeUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.Progression', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.PartnerFriendshipDialogUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryPlayables'])
    for base in ('Assets/Spine',):
        for path in (ROOT / 'unity' / base).rglob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
                target = project / path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(committed(path.relative_to(ROOT).as_posix()))
    queue=deque([TARGET,'unity/Assets/Game/Resources/Home/OfflineHomeCurrencyAssets.asset',
        'unity/Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
        'unity/Assets/Game/Resources/Home/OfficialHomeTopBarAssetCatalog.asset',
        'unity/Assets/Game/Resources/Home/OfficialCurrentHomeRuleAssetCatalog.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerAssetCatalog.asset'])
    queue.extend(name for name in candidates if not name.endswith('.meta'))
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT/'unity/Assets/TextMesh Pro/Resources').rglob('*') if path.is_file() and not path.name.endswith('.meta'))
    # Original fixture loads these Resources catalogs dynamically.
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT/'unity/Assets/Game/Resources/CharacterCreation').glob('*') if path.is_file() and not path.name.endswith('.meta'))
    queue.extend(path.relative_to(ROOT).as_posix() for path in (ROOT/'unity/Assets/Game/Resources/Home').glob('*.asset'))
    queue.append('unity/Assets/Game/Resources/Wishes/wishes-runtime.json')
    queue.append('unity/Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset')
    queue=deque(name for name in queue if name in candidates or (ROOT/name).is_file())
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
        meta = candidates[name + '.meta'] if name + '.meta' in candidates else committed(name + '.meta')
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
    editor=project/'Assets/Editor/CurrentHomeQuickBuyValidation';editor.mkdir(parents=True,exist_ok=True)
    fixture=ROOT/'scripts/fixtures/home_currency_windows_native_validation.cs'
    text=fixture.read_text('utf-8-sig').replace('const string Key="Zjcs.HomeCurrencyWindowsNativeValidation"','const string Key="Zjcs.CurrentHomeQuickBuyValidation"')
    text='using UnityEngine.Rendering;\nusing UnityEngine.Rendering.Universal;\n'+text
    a=text.index('        assets.images=ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();');b=text.index('        soundScope=',a)
    text=text[:a]+'        assets.images=Resources.Load<OfflineProfessionImageCatalog>("Home/OfflineHomeCurrencyImages");\n'+text[b:]
    text=text.replace('changed?.Invoke(new ItemData(item.Id,new IconInfo(assets.ItemRow(item.Id)),item.Count),previous,source);','{if(assets.Item(item.Id)!=null)changed?.Invoke(new ItemData(item.Id,new IconInfo(assets.ItemRow(item.Id)),item.Count),previous,source);};')
    text=text.replace('@RULES_PATH@','Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json').replace('@TEXT_PATH@','Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-texts.json')
    text=text.replace('target=new RenderTexture(608,1080,24);','target=new RenderTexture(450,800,24);')
    text=text.replace('        cameraUi=new GameObject(', '        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;\n        cameraUi=new GameObject(')
    text=text.replace('cameraUi.Render();','RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});')
    (editor/'HomeCurrencyWindowsNativeValidation.cs').write_bytes(text.encode())
    (editor/'OfficialDungeonPopupMask.cs').write_bytes(committed('unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonPopupMask.cs'))
    (editor/'CurrentHomeQuickBuyValidation.cs').write_bytes((ROOT/'scripts/fixtures/current_home_quick_buy_validation.cs').read_bytes())
    refs=['Zjcs.Official.HomeConditions','Zjcs.Offline.HomeCurrencyUI','Zjcs.Official.HomeCurrencyWindowsUI','Zjcs.Official.HomeCountControlsUI','Zjcs.Official.HomeCurrencyUI','Zjcs.Official.HomeScreenUI','Zjcs.Official.HomeHudUI','Zjcs.Official.Partners','Zjcs.Official.PartnersUI','Zjcs.Official.PartnerDetailUI','Zjcs.Official.PartnerFriendshipDialogUI','Zjcs.Official.PartnerGiftControllerUI','Zjcs.Official.PartnerGiftUI','Zjcs.Offline.HomeUI','Zjcs.Offline.HomeHudUI','Zjcs.Offline.PartnersUI','Zjcs.Offline.ProfessionUI','Zjcs.Offline.CharacterCreation','Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.World.Map13MiniMapWindows','Zjcs.Official.World.NativeLabelUI','UniTask','Unity.Newtonsoft.Json','Unity.TextMeshPro','Unity.ugui','Unity.RenderPipelines.Core.Runtime','Unity.RenderPipelines.Universal.Runtime']
    (editor/'CurrentHomeQuickBuyValidation.asmdef').write_text(json.dumps(dict(name='CurrentHomeQuickBuyValidation',references=refs,includePlatforms=['Editor'])),'utf-8')
    fixture_json=project/'Assets/HomeCurrencyWindowsNativeValidation/fixture.json';fixture_json.parent.mkdir(exist_ok=True)
    fixture_json.write_bytes((ROOT/'assets/reference/home-currency-windows-native-source-manifest.json').read_bytes())
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if path.is_file() and not (path.suffix == '.meta' and path.with_suffix('').is_dir()):
            name = 'unity/' + path.relative_to(project).as_posix()
            if name not in tracked and name not in owned:
                path.unlink()
                continue
            raw = committed(name)
            if name not in dirty:
                assert path.read_bytes() == raw or path.read_bytes().splitlines() == raw.splitlines(), name
            path.write_bytes(raw)
            copied[name] = sha(raw)
    for path in editor.iterdir():
        if path.is_file(): copied['fixture:' + path.relative_to(project).as_posix()] = sha(path.read_bytes())
    receipt = dict(project=str(project), plan_sha256=sha((work / 'home-quick-buy-window-plan.json').read_bytes()), data_plan_sha256=sha((work/'home-quick-buy-data-plan.json').read_bytes()), copied=copied,
                   fixture_sha256=sha(fixture.read_bytes()), fixture_json_sha256=sha(fixture_json.read_bytes()), owned_inputs={name:sha((ROOT/name).read_bytes()) for name in owned})
    (work / 'home-quick-buy-validation-inputs.json').write_text(json.dumps(receipt, indent=2) + '\n', 'utf-8')
    print('Prepared current quick-buy validation:', len(copied), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
