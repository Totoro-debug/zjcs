"""Port the fixed native visitor entrance and reuse its common count base."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_visitor_views import lower_logs, replace


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorEntrance'
RECEIPT = ROOT / 'assets/reference/home-visitor-entrance-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def lower_entrance(text):
    # ILSpy emits the async state machine separately. Keep the original component
    # members and lower the verified MoveNext sequence back to its awaited form.
    text = 'public class HomeVisitor : ClickableHomeObj\n{\n' + text[text.index('\t[SerializeField]'):]
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    text = replace(text, '\n{', '\n{\n    public IHomeVisitorEntranceServices Services { get; set; }\n    private IDisposable mNpcRefreshSubscription;')
    text = replace(text, '[Inject]\n\tprivate IHomeNpcManager HomeNpcManager { get; set; }',
                   'private IHomeVisitorNpcSource HomeNpcManager => Services.NpcSource;')
    start = text.index('\t[AsyncStateMachine(')
    opening = text.index('{', text.index('private UniTaskVoid WaitForRefresh', start))
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    body = ('\tprivate async UniTaskVoid WaitForRefresh(CancellationToken token)\n\t{\n'
            '\t\tawait UniTask.WaitUntil(() => HomeNpcManager != null, (PlayerLoopTiming)8, token, false);\n'
            '\t\tmNpcRefreshSubscription = HomeNpcManager.SubscribeRefresh(Refresh);\n'
            '\t\tHomeNpcManager.Refresh();\n\t}')
    text = text[:start] + body + text[end:]
    text = replace(text, 'if (HomeNpcManager != null)\n\t\t{\n\t\t\tHomeNpcManager.OnHomeNpcRefresh.RemoveListener(Refresh);\n\t\t}',
                   'mNpcRefreshSubscription?.Dispose();\n        mNpcRefreshSubscription = null;')
    text = replace(text, 'WindowManager.Instance.Popup((VisitorTipDialog dialog) =>\n\t\t\t{\n\t\t\t\tdialog.Init(HomeNpcManager.NotSetNPCs);\n\t\t\t});',
                   'Services.PopupVisitorTip(HomeNpcManager);')
    text = replace(text, 'MeManager.MainPlayer.IsHomeVisitFuncionLimited()', 'Services.IsHomeVisitFunctionLimited')
    text = replace(text, 'ServerInfoManager.Instance.CheckFunctionDisabled(MeManager.MainPlayer, ServerFunctionType.HomeVisit)',
                   'Services.IsHomeVisitServerDisabled')
    text = replace(text, 'BroadcastManager.ShowErrText(53892, null, false);', 'Services.ShowError(53892);')
    text = replace(text, 'WindowManager.Instance.Popup((HomeVisitListPanel panel) =>\n\t\t\t{\n\t\t\t\tpanel.Init();\n\t\t\t});',
                   'Services.PopupHomeVisitList();')
    return text


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor entrance source')
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in ('HomeVisitor', 'CountRedDotSprite', 'CountRedDotBase', 'ClickableHomeObj')]
    inputs = source.verify_code_files(originals)
    entrance = originals[0].read_text('utf-8-sig')
    for sequence in ('UniTask.WaitUntil((Func<bool>)(() => CS_0024_003C_003E8__locals4.HomeNpcManager != null), (PlayerLoopTiming)8, token, false)',
        'CS_0024_003C_003E8__locals4.HomeNpcManager.OnHomeNpcRefresh.AddListener(CS_0024_003C_003E8__locals4.Refresh);\n\t\t\t\tCS_0024_003C_003E8__locals4.HomeNpcManager.Refresh();'):
        if sequence not in entrance:
            raise ValueError('Recheck the original visitor entrance async callback order')
    texts = {'HomeVisitor': lower_entrance(entrance)}
    count = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', originals[1].read_text('utf-8-sig'))
    count = lower_logs(count, 1)
    count = replace(count, 'StateSwitcher<bool>', 'WorldStateSwitcher<bool>')
    count = replace(count, 'Debug.LogError("CountRedDotSprite set count error");',
                    'Debug.LogError("CountRedDotSprite set count error: " + exception);')
    texts['CountRedDotSprite'] = count
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-entrance edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-entrance:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for name, text in texts.items():
        target = DEST / (name + '.cs')
        write(target, ('// Selected official native visitor entrance; see its source receipt.\n'
            'using System;\nusing System.Threading;\nusing Cysharp.Threading.Tasks;\nusing UnityEngine;\nusing Spine.Unity;\n'
            'using Zjcs.Official.HomeSceneInput;\nusing Zjcs.Official.MapTracking;\nusing Zjcs.Official.WorldUI;\n'
            'namespace Zjcs.Official.HomeVisitorEntrance\n{\n' + text.strip() + '\n}\n').encode())
        meta(target)
    template = ROOT / 'scripts/templates/home_visitor_entrance/HomeVisitorEntranceServices.cs'
    target = DEST / template.name
    write(target, template.read_bytes()); meta(target)
    definition = DEST / 'Zjcs.Official.HomeVisitorEntrance.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeVisitorEntrance', references=[
        'Zjcs.Official.HomeSceneInput', 'Zjcs.Official.MapTracking', 'Zjcs.Official.WorldUI',
        'UniTask', 'spine-unity']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_visitor_views.py',
        ROOT / 'unity/Assets/Game/Runtime/Official/MapTracking/CountRedDotBase.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeSceneInput/ClickableHomeObj.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldStateSwitcher.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageText.cs',
        ROOT / 'unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonAnimation.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / path for path in ('scripts/fixtures/home_visitor_entrance_validation.cs',
        'scripts/test_home_visitor_entrance.ps1', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1',
        'assets/reference/home-house-native-source-manifest.json')]
    result = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original candidate-NPC and home-visit branches, count threshold, error text, Spine animation names and lifecycle are retained.',
            'The decompiled async state machine is lowered to the same awaited Update-loop wait and register-then-refresh sequence.',
            'The original count base, scene click base, world state switcher, labels and Spine SDK are reused.',
            'Only injection, logging and window/data service calls cross explicit local host boundaries.'],
        scope='Original visitor entrance and sprite-count controllers. Native Ground resources, candidate NPC ownership and original window interaction remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original native visitor entrance:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
