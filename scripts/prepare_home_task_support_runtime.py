"""Port current original task-window currency, interception and counter controls."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_home_income_item_details import write_generated

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI'
RECEIPT = ROOT / 'assets/reference/home-task-support-runtime-source-manifest.json'
NAMES = ('FunctionDisabledInterceptor', 'TabItemTopBarSwitcher', 'FlickerCounter', 'ITopBarShowTypeProvider')
PREFIX = '''// Migrated from the fixed official source; dependency services are bound by the window host.
namespace Zjcs.Official.ProfessionUI
{
using Object = UnityEngine.Object;
using NoDrawingRayCast = Zjcs.Official.WorldUI.NoDrawingRayCast;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def migrate(name, text):
    text = re.sub(r'^using (?:Common|Framework(?:\.DependencyInjection)?|NaughtyAttributes|GFrameCore\.Extensions\.ZLogger|Microsoft\.Extensions\.Logging|ZLogger|UnityEngine\.UI\.Ext);\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^\s*\[SearchableEnum\]\n', '\n', text, flags=re.M)
    if name == 'FunctionDisabledInterceptor':
        text = text.replace('public class FunctionDisabledInterceptor : MonoBehaviour\n{',
            'public class FunctionDisabledInterceptor : MonoBehaviour\n{\n\tpublic IProfessionFunctionDisabledServices Services { get; set; }')
        text = text.replace('ServerInfoManager.Instance.OnFunctionDisabledUpdate', 'Services.OnFunctionDisabledUpdate')
        text = text.replace('ServerInfoManager.Instance.CheckFunctionDisabled(MeManager.MainPlayer, mServerFunctionType)',
            'Services.CheckFunctionDisabled(mServerFunctionType)')
        text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText(mDisabledTipKey));',
            'Services.SystemMessage(mDisabledTipKey);')
        text = text.replace('ServerFunctionType functionType, bool isDiable, HashSet<FunctionsDisabledKeyBase> ids',
            'ServerFunctionType functionType')
    if name == 'TabItemTopBarSwitcher':
        text, count = re.subn(r'\s*\[Inject\]\n\s*private ILogger<TabItemTopBarSwitcher> Logger \{ get; set; \}\n', '\n', text)
        if count != 1:
            raise ValueError('Review original tab logger injection')
        text, count = re.subn(r'\t\t\tILogger logger = .*?GZLoggerExtensions.Error\([^\n]+;',
            '\t\t\tDebug.LogError("物体上未挂载TabItem组件，请检查");', text, flags=re.S)
        if count != 1:
            raise ValueError('Review original tab diagnostic')
    if re.search(r'\b(?:ServerInfoManager|MeManager|BroadcastManager|LanguageManager|FunctionsDisabledKeyBase|ILogger|GZLoggerExtensions|SearchableEnum|Inject)\b', text):
        raise ValueError('Unbound original dependency: ' + name)
    return (PREFIX + text + '\n}\n').encode('utf8')


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    originals = [code / 'client-source' / (name + '.cs') for name in NAMES]
    originals.append(code / 'common-source/Common/ServerFunctionType.cs')
    inputs = source.verify_code_files(originals)
    outputs = {}
    for name, path in zip(NAMES, originals):
        outputs[(DEST / (name + '.cs')).relative_to(ROOT).as_posix()] = migrate(name, path.read_text('utf-8-sig'))
    path = DEST / 'ServerFunctionType.cs'
    outputs[path.relative_to(ROOT).as_posix()] = (originals[-1].read_text('utf-8-sig')
        .replace('namespace Common;', 'namespace Zjcs.Official.ProfessionUI\n{') + '}\n').encode('utf8')
    for name in list(outputs):
        outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-support:' + name).encode()).hexdigest() + '\n').encode()
    adapter = DEST / 'IProfessionFunctionDisabledServices.cs'
    outputs[adapter.with_name(adapter.name + '.meta').relative_to(ROOT).as_posix()] = ('fileFormatVersion: 2\nguid: '
        + hashlib.md5(b'zjcs:home-task-support:IProfessionFunctionDisabledServices').hexdigest() + '\n').encode()
    for path in (Path(__file__), ROOT / 'scripts/official_source.py', adapter,
                 DEST / 'TopBarHandler.cs', ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldTabItem.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={name: sha(raw) for name, raw in outputs.items()},
        scope='Original task-window tab currency selection, disabled-function raycast interception and numeric flicker controls. '
              'Serialized enum IDs, lifecycle order, counter arithmetic and animation triggers are retained. '
              'The host projects disabled-record changes to their consumed function type and supplies native messages; full TaskPanel binding is separate.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for path, raw in outputs.items():
            if (ROOT / path).read_bytes() != raw:
                raise ValueError('Task support runtime differs: ' + path)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Task support provenance differs')
    else:
        for path, raw in outputs.items():
            write_generated(ROOT / path, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_SUPPORT_RUNTIME_VERIFIED')
