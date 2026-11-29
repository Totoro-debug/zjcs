"""Port the original decoration panel's modal and category lifecycle."""
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha
from prepare_home_decoration_content import clean, replace_once


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in
        ('HomeSkinPanel', 'HomeCharacterType', 'IHomeEnvironmentManager')])
    template = ROOT / 'scripts/templates/home_decoration_items/IHomeDecorationPanelServices.cs'
    shared_enum = ROOT / 'unity/Assets/Game/Runtime/Official/HomeEntityBindings/HomeCharacterType.cs'
    enum_source = (code / 'HomeCharacterType.cs').read_text('utf-8-sig')
    declarations = [re.findall(r'public enum HomeCharacterType\s*\{([^}]+)\}', text, re.S)
                    for text in (enum_source, shared_enum.read_text('utf8'))]
    if any(len(value) != 1 for value in declarations) or re.sub(r'\s+', '', declarations[0][0]).rstrip(',') != re.sub(r'\s+', '', declarations[1][0]).rstrip(','):
        raise ValueError('Shared home character enum differs from current official source')
    for path in (Path(__file__), template, shared_enum, ROOT / 'scripts/prepare_home_decoration_content.py',
                 ROOT / 'scripts/prepare_home_auto_increase_runtime.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    body = clean((code / 'HomeSkinPanel.cs').read_text('utf-8-sig'))
    body = replace_once(body, '[UIWindow("Home/Skin/HomeSkinPanel")]\n', '')
    body, count = re.subn(r'\t\[Inject\]\n\tprivate [^\n]+ \{ get; set; \}\n', '', body)
    if count != 9:
        raise ValueError('Review original decoration panel dependency injections')
    if 'ResourceLoader' in body:
        raise ValueError('Review newly consumed decoration panel resource lifetime')
    position = body.index('\n\tpublic Button CloseBtn;')
    body = body[:position] + '\n\tpublic IHomeDecorationPanelServices Services { private get; set; }\n' + body[position:]
    body = body.replace('StateSwitcher<HomeSkinType>', 'WorldStateSwitcher<HomeSkinType>')
    body = body.replace('DragControllerManager.CurrentController', 'Services.CurrentDragController')
    body = body.replace('HomeEnvironmentManager.ForceExecuteBehaviour(', 'Services.ForceExecuteBehaviour(')
    body = body.replace('UIRootManager.SetActiveUIVisible(', 'Services.SetActiveUIVisible(')
    body = body.replace('TipDotSystem.SetShowTipDot(isShow:', 'Services.SetShowTipDot(show:')
    body = body.replace('InputOperationModule.Block(InputOperationLayer.GameObjectInput)', 'Services.BlockGameObjectInput()')
    body = body.replace('InputOperationModule.Unblock(', 'Services.UnblockInput(')
    body = body.replace('HomeViewControlConfig.Value.', 'Services.ViewControlConfig.')
    body = body.replace('PerformanceSetting.BloomEnabled', 'Services.BloomEnabled')
    body = body.replace('WindowManager.Instance.Close(', 'Services.CloseWindow(')
    body = body.replace('MeManager.MainPlayer.IsFunctionLimit(', 'Services.IsFunctionLimit(')
    body = body.replace('Parsers.Instance.ItemInfoParser.Get(mPreviewItem).ItemType', 'Services.GetItemType(Services.GetItemInfo(mPreviewItem))')
    body = body.replace('TryGetComponent<CameraSceneLayerCuller>(ref cameraSceneLayerCuller)',
                        'TryGetComponent<CameraSceneLayerCuller>(out cameraSceneLayerCuller)')
    body, count = re.subn(r'Publisher.Publish\(new SetHomeSceneUIActiveData\s*\{\s*IsActive = (true|false)\s*\}\);',
                         r'Services.SetHomeSceneUIActive(\1);', body)
    if count != 2:
        raise ValueError('Review original decoration scene UI visibility publications')
    header = ('// Original decoration panel orchestration; explicit existing host services.\n'
        'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\nusing UnityEngine.UI;\nusing UnityEngine.Events;\n'
        'using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\nusing Zjcs.Official.HomeCamera;\n'
        'using Zjcs.Official.HomeEntityBindings;\nusing Object = UnityEngine.Object;\n'
        'using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;\nusing TabItem = Zjcs.Official.WorldUI.WorldTabItem;\n'
        'using DragControllerBase = Zjcs.Official.HomeCamera.DragControllerBase;\n'
        'using CameraUtils = Zjcs.Official.HomeCamera.CameraUtils;\n'
        'using CameraSceneLayerCuller = Zjcs.Official.HomeCamera.CameraSceneLayerCuller;\n'
        'using CameraAttrs = Zjcs.Official.HomeCamera.CameraAttrs;\n'
        'using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;\nnamespace Zjcs.Official.HomeDecorationUI\n{\n')
    folder = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
    receipt = ROOT / 'assets/reference/home-decoration-panel-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    payloads = {folder / 'HomeSkinPanel.cs': (header + body + '\n}\n').encode('utf8'),
                folder / 'IHomeDecorationPanelServices.cs': template.read_bytes()}
    for path, raw in payloads.items():
        if path.exists() and path.read_bytes() != raw and previous.get('outputs', {}).get(path.relative_to(ROOT).as_posix()) != sha(path):
            raise ValueError('Preserve changed decoration panel source: ' + str(path))
    outputs = {}
    for path, raw in payloads.items():
        path.write_bytes(raw)
        for item in (path, metadata(path)):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        adaptation='Original category gate/preview override, content initialization and close order, scene/HUD/tip visibility, input token lifetime, camera attribute scope and actor/pet behaviour calls retained; typed services replace injected managers and unused resource injection is removed.',
        scope='Original panel controller only; offline host and native prefab integration pending.'), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_PANEL_PORTED', flush=True)


if __name__ == '__main__':
    build()
