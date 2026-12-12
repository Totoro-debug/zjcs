"""Lower the selected original native visitor views and their service boundaries."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorViews'
RECEIPT = ROOT / 'assets/reference/home-visitor-views-source-manifest.json'
NAMES = ('HomeVisitorView', 'HomeNpcVisitorView', 'HomePlayerVisitorView', 'HomeVisitConfig',
         'IHomeVisitorData', 'IHomeNpcVisitorData', 'HomeNpcVisitorData', 'HomeVisitorType')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError('Recheck original visitor source: ' + old)
    return text.replace(old, new)


def lower_logs(text, count):
    text = re.sub(r'(?m)^\s*GLoggerErrorInterpolatedStringHandler message;\n|^\s*bool enabled;\n', '\n', text)
    pattern = (r'(?:GLoggerErrorInterpolatedStringHandler message = |message = )new GLoggerErrorInterpolatedStringHandler\([^;]+;\s*'
               r'if \(enabled\)\s*\{(?P<body>.*?)\}\s*Log\.Error\([^;]+;')
    def lower(match):
        pieces = re.findall(r'message\.AppendLiteral\(("(?:\\.|[^"\\])*")\);|'
                            r'message\.AppendFormatted\((.*?), 0, null, "[^"\n]*"\);', match['body'])
        if not pieces:
            raise ValueError('Recheck original visitor diagnostic')
        return 'Debug.LogError(' + ' + '.join(literal or '(' + value + ')' for literal, value in pieces) + ');'
    text, found = re.subn(pattern, lower, text, flags=re.S)
    if found != count or 'GLogger' in text or 'Log.Error' in text:
        raise ValueError('Recheck original visitor diagnostics: ' + str(found))
    return text


def lower_view(name, text):
    text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', text)
    if name in ('HomeVisitorView', 'HomeNpcVisitorView'):
        text = re.sub(r'\s*\[Inject\]\s*private [^\n]+ \w+ \{ get; set; \}', '', text)
        anchor = 'public abstract class HomeVisitorView : MonoBehaviour' if name == 'HomeVisitorView' else 'public class HomeNpcVisitorView : HomeVisitorView'
        text = replace(text, anchor, anchor + (', IHomeVisitorMotionView' if name == 'HomeVisitorView' else ''))
        if name == 'HomeVisitorView':
            text = replace(text, '\n{', '\n{\n    public IHomeVisitorViewServices Services { get; set; }\n    private IDisposable mClickSubscription;')
            text = replace(text, 'InputOperationModule.HookOnInput<OnGameObjectClickResult>(OnGameObjectClick);',
                           'mClickSubscription = Services.SubscribeGameObjectClick(OnGameObjectClick);')
            text = replace(text, 'InputOperationModule.UnhookOnInput<OnGameObjectClickResult>(OnGameObjectClick);',
                           'mClickSubscription?.Dispose();\n        mClickSubscription = null;')
            text = replace(text, 'OnGameObjectClick(OnGameObjectClickResult result)', 'OnGameObjectClick(GameObject target)')
            text = replace(text, 'IsClickThis(result.Value.Target)', 'IsClickThis(target)')
            text = replace(text, 'WindowManager.Instance.Popup((HomeVisitReceiveBlessingCardPanel panel) =>\n\t\t\t{\n\t\t\t\tpanel.Init(mIndex);\n\t\t\t});',
                           'Services.PopupReceiveBlessingCard(mIndex);')
            text = replace(text, 'Parsers.Instance.ItemInfoParser.Get(key)', 'Services.GetItemInfo(key)')
            text = replace(text, 'Quality quality = Quality.None;', 'int quality = 0;')
            text = replace(text, 'ItemInfo itemInfo', 'HomeVisitorItemInfo itemInfo')
            text = lower_logs(text, 3)
        else:
            text = replace(text, 'mSlot.DestroyChildren();',
                           'for (int i = mSlot.childCount - 1; i >= 0; i--) Object.Destroy(mSlot.GetChild(i).gameObject);')
            text = replace(text, 'NpcInfo npcInfo = Parsers.Instance.NpcInfoParser.Get(homeNpcVisitorData.NpcId);',
                           'HomeVisitorNpcInfo npcInfo = Services.GetNpcInfo(homeNpcVisitorData.NpcId);')
            text = replace(text, 'ServiceProviderExtensions.Instantiate(ServiceProvider, mHandle.Result, mSlot, false)',
                           'Services.Instantiate(mHandle.Result, mSlot, false)')
            text = lower_logs(text, 2)
        text = text.replace('AssetOperationHandle<', 'IHomeVisitorAsset<').replace('ResourceLoader.', 'Services.')
        text = text.replace('PlayableManager.Play(', 'Services.Play(').replace('HomeData.InMyHome', 'Services.InMyHome')
        text = text.replace('HomeVisitConfig.Value', 'Services.Config')
    elif name == 'HomePlayerVisitorView':
        text = replace(text, 'private PlayerAppearance mPlayerAppearance;', 'private Component mPlayerAppearance;')
        text = replace(text, 'mPlayerAppearance.Init(homePlayerVisitorData.PlayerId, forceUpdateInfo: false, OnLoadComplete);',
                       'Services.InitPlayerAppearance(mPlayerAppearance, homePlayerVisitorData.PlayerId, forceUpdateInfo: false, OnLoadComplete);')
    elif name == 'HomeVisitConfig':
        text = replace(text, '[ScriptableObjectConfig]\n', '')
        text = text.replace('NpcBodyType', 'int').replace('Quality', 'int')
        text = text.replace('MonoDictionary<', 'Zjcs.Official.ProfessionUI.MonoDictionary<')
    return text


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor source')
    code = source.prepared_path / 'official-code'
    originals = [code / 'client-source' / (name + '.cs') for name in NAMES]
    extra = [code / 'client-source/HomePlayerVisitorData.cs', code / 'client-source/IHomePlayerVisitorData.cs',
             code / 'common-source/Common/Quality.cs', code / 'common-source/Common/NpcBodyType.cs',
             code / 'common-source/Common/NpcInfo.cs', code / 'common-source/Common/ItemInfo.cs',
             code / 'framework-source/Framework/TransformExtensions.cs']
    inputs = source.verify_code_files(originals + extra)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-view edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-views:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for path in originals + extra[:2]:
        text = lower_view(path.stem, path.read_text('utf-8-sig'))
        if path.stem == 'HomePlayerVisitorData':
            text = replace(text, 'Dictionary<int, long> awardDict)', 'Dictionary<int, long> awardDict, long mainPlayerId)')
            text = replace(text, 'MeManager.MainPlayer.Id == playerId', 'mainPlayerId == playerId')
        raw = ('// Selected official visitor view/data; see its source receipt.\n'
            'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\nusing UnityEngine.Rendering;\n'
            'using Zjcs.Official.HomeEntityBindings;\nusing Zjcs.Official.HomeVisitorMotion;\n'
            'using Object = UnityEngine.Object;\n'
            'namespace Zjcs.Official.HomeVisitorViews\n{\n' + text.strip() + '\n}\n').encode()
        target = DEST / path.name
        write(target, raw); meta(target)
    template = ROOT / 'scripts/templates/home_visitor_views/HomeVisitorServices.cs'
    target = DEST / template.name
    write(target, template.read_bytes()); meta(target)
    definition = DEST / 'Zjcs.Official.HomeVisitorViews.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeVisitorViews', references=[
        'Zjcs.Official.HomeVisitorMotion', 'Zjcs.Official.HomeEntityBindings', 'Zjcs.Official.ProfessionUI']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), template, ROOT / 'assets/reference/home-visitor-motion-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeEntityBindings/AssetGuidProxy.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/MonoDictionary.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / path for path in ('scripts/fixtures/home_visitor_views_validation.cs',
        'scripts/test_home_visitor_views.ps1', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original native view fields, model/gift lifecycle, input matching, animation and effect ordering are retained.',
            'Resource handles, input subscription, existing appearance, Playable and window services use explicit host interfaces.',
            'Configuration projections preserve original numeric enum values; logging metadata and injection syntax are lowered.',
            'Player data receives the actual host player ID explicitly; the port does not create visitors or fictional players.'],
        scope='Original visitor views/data and configuration. Native Ground binding, local visitor ownership and full scene verification remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original native visitor views:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
