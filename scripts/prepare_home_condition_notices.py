"""Port the selected original furniture notices and recover their sort/text data."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import method
from prepare_home_mainline_task_data import read_texts

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeConditionNotices'
DATA = ROOT / 'unity/Assets/Game/Resources/Home/home-condition-notices.json'
RECEIPT = ROOT / 'assets/reference/home-condition-notices-source-manifest.json'
NAMES = ('ConditionNotice', 'ConditionNoticeFactory', 'CompositeAndNotice', 'CompositeOrNotice',
         'RegisterDaysNotice', 'SubRankNotice', 'MaxProfessionRankNotice', 'HasItemTypeNotice',
         'PlayerRankConditionNotice', 'PlayerRankAtServerRankNotice', 'HomeNoticeSortHelper')
ALIASES = '\n'.join('using ' + name + ' = Zjcs.Official.HomeConditions.HomeConditionRules.' + name + ';'
                    for name in ('ConditionType', 'ItemType', 'Rank', 'SubRank'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original furniture notice source')
    code = source.prepared_path / 'official-code'
    originals = [code / 'client-source' / (name + '.cs') for name in (*NAMES, 'IConditionNotice')]
    originals += [code / 'common-source/HomeSettings.cs',
                  code / 'common-source/Common/ConditionInfoParser.cs',
                  *[code / 'common-source/Common' / (name + '.cs') for name in
                    ('CompositeAndCondition', 'CompositeOrCondition', 'LevelCondition', 'LanguageUtils', 'Rank', 'SubRank', 'ItemType')]]
    inputs = source.verify_code_files(originals)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        name = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(name):
            raise ValueError('Preserve another notice edit: ' + name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[name] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-condition-notices:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'TextScriptImporter' if path.suffix == '.json' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    def wrapped(text):
        return ('// Selected original notice control flow; see its source receipt.\nusing System;\nusing System.Collections.Generic;\n'
            'using Zjcs.Official.HomeFurniture;\n' + ALIASES + '\nnamespace Zjcs.Official.HomeConditionNotices\n{\n' + text.strip() + '\n}\n').encode()

    meta(DEST, True)
    for name in NAMES:
        text = (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig')
        text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', text)
        text = re.sub(r'\bICondition\b|\b(?:CompositeAndCondition|CompositeOrCondition|RegisteredDaysCondition|SubRankCondition|MaxProfessionRankCondition|HasItemTypeCondition|RankCondition|PlayerRankAtServerRankCondition)\b', 'IHomeNoticeCondition', text)
        text = text.replace('Condition.GetProgress(MeManager.MainPlayer)', 'Condition.GetProgress()').replace('Condition.IsMet(MeManager.MainPlayer)', 'Condition.IsMet()')
        text = text.replace('LanguageManager.Instance.GetTextFormated', 'Services.Format').replace('LanguageManager.Instance.GetText', 'Services.Text')
        text = re.sub(r'LanguageUtils.GetEnumKey\(([^()]+)\)', r'HomeNoticeLanguage.EnumKey(\1)', text)
        text = text.replace('new CultureTextArg(', 'Services.CultureTextArg(')
        text = text.replace('MeManager.MainPlayer.MyPlanesRank', 'Services.MyPlanesRank').replace('MeManager.MainPlayer.CreateTime', 'Services.CreateTime')
        text = text.replace('TimeManager.Instance.GetDateTime()', 'Services.GetDateTime()')
        if name == 'ConditionNotice':
            text = text.replace('public T Condition { get; }', 'protected readonly IHomeNoticeServices Services;\n\n\tpublic T Condition { get; }')
            text = text.replace('ConditionNotice(IHomeNoticeCondition condition)', 'ConditionNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)')
            text = text.replace('Condition = (T)condition;', 'Services = services ?? throw new ArgumentNullException(nameof(services));\n\t\tCondition = (T)condition;')
            text, count = re.subn(r'GLoggerErrorInterpolatedStringHandler message = .*?Log.Error\([^\n]+;', 'Services.ReportFailure(exception);', text, flags=re.S)
            assert count == 1
        elif name == 'ConditionNoticeFactory':
            text = text.replace('IServiceProvider serviceProvider', 'IHomeNoticeServices services').replace('(serviceProvider, condition)', '(services, condition)')
            for leaf in ('RegisterDaysNotice', 'SubRankNotice', 'MaxProfessionRankNotice', 'HasItemTypeNotice', 'PlayerRankAtServerRankNotice', 'PlayerRankConditionNotice', 'ConditionNotice<IHomeNoticeCondition>'):
                text = text.replace('new ' + leaf + '(condition)', 'new ' + leaf + '(services, condition)')
            text, count = re.subn(r'GLoggerDebugInterpolatedStringHandler message = .*?return null;', 'services.UnsupportedCondition(condition.Type);\n\t\t\treturn null;', text, flags=re.S)
            assert count == 1
        elif name == 'HomeNoticeSortHelper':
            text = text.replace('HomeSettings homeSettings', 'HomeNoticeSettings homeSettings')
        else:
            text = text.replace('IServiceProvider serviceProvider, IHomeNoticeCondition condition', 'IHomeNoticeServices services, IHomeNoticeCondition condition')
            text = text.replace(name + '(IHomeNoticeCondition condition)', name + '(IHomeNoticeServices services, IHomeNoticeCondition condition)')
            text = text.replace(': base(condition)', ': base(services, condition)')
            text = text.replace('ConditionInfoParser conditionInfoParser = Parsers.Instance.ConditionInfoParser;', 'HomeNoticeConditionParser conditionInfoParser = new HomeNoticeConditionParser();')
            text = text.replace('ConditionNoticeFactory.Create(serviceProvider,', 'ConditionNoticeFactory.Create(services,')
            text = re.sub(r'HomeSettings homeSettings = ServiceProviderServiceExtensions[^\n]+;\n\s*if \(\(Object\)\(object\)homeSettings != \(Object\)null\)', 'HomeNoticeSettings homeSettings = services.Settings;\n\t\tif (homeSettings != null)', text)
        assert not re.search(r'\b(?:MeManager|Parsers|LanguageManager|GLogger\w*|ServiceProviderServiceExtensions|IServiceProvider|TimeManager)\b', text), name
        path = DEST / (name + '.cs')
        write(path, wrapped(text)); meta(path)

    parser = (code / 'common-source/Common/ConditionInfoParser.cs').read_text('utf-8-sig')
    methods = '\n'.join(method(parser, signature) for signature in (
        'public void Expand(ICondition condition, List<ICondition> result)',
        'public void Distinct(List<ICondition> list)')).replace('ICondition', 'IHomeNoticeCondition').replace('(condition as CompositeCondition).GetConditions()', 'condition.GetConditions()')
    path = DEST / 'HomeNoticeConditionParser.cs'
    write(path, wrapped('public sealed class HomeNoticeConditionParser\n{\n' + methods + '\n}')); meta(path)
    settings = (code / 'common-source/HomeSettings.cs').read_text('utf-8-sig')
    get_order = method(settings, 'public int GetHomeNoticeSortOrder(ConditionType conditionType)')
    path = DEST / 'HomeNoticeSettings.cs'
    write(path, wrapped('public sealed class HomeNoticeSettings\n{\nreadonly List<ConditionType> mHomeNoticeSortList;\n'
        'public HomeNoticeSettings(IEnumerable<ConditionType> order) { mHomeNoticeSortList = new List<ConditionType>(order); }\n' + get_order + '\n}')); meta(path)
    path = DEST / 'HomeNoticeServices.cs'
    write(path, (ROOT / 'scripts/templates/home_condition_notices/HomeNoticeServices.cs').read_bytes()); meta(path)
    path = DEST / 'Zjcs.Official.HomeConditionNotices.asmdef'
    write(path, (json.dumps(dict(name='Zjcs.Official.HomeConditionNotices', references=['Zjcs.Official.HomeConditions', 'Zjcs.Official.HomeFurniture']), indent=2) + '\n').encode()); meta(path)

    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        obj, = [obj for obj in apk.objects('scriptableconfig_modules_home') if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Name == 'HomeSettings']
        settings = schemas.read(obj)
        native = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), sort_order=settings['mHomeNoticeSortList'])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    # Current buildings require level, profession, rank and item-type notices.
    # Preserve the remaining original notice controllers for later real owners.
    enum = (code / 'common-source/Common/Rank.cs').read_text('utf8')
    sub = (code / 'common-source/Common/SubRank.cs').read_text('utf8')
    keys = {'home_notice_' + kind + suffix for kind in ('Level', 'MaxProfessionRank', 'Rank', 'SubRank', 'PlayerRankAtServerRank', 'CompositeAnd', 'CompositeOr', 'minute', 'hour', 'day') for suffix in ('_ui', '_tip')}
    for kind, text in (('Rank', enum), ('SubRank', sub)):
        keys.update(kind + '.' + row.strip().rstrip(',') for row in text.split('{', 1)[1].split('}', 1)[0].splitlines() if row.strip())
    payload = ROOT / 'unity/Assets/Official/Home/home-rules-current.json'
    current = json.loads(payload.read_bytes())['tables']
    item_types = {int(row['Condition']['ItemType']) for row in current['conditions'] if row['Condition']['_type'] == 'HasItemTypeCondition'}
    enum_text = (code / 'common-source/Common/ItemType.cs').read_text('utf8')
    # Values are explicit in the original generated ItemType enumeration.
    names = {int(value): name for name, value in re.findall(r'\b(\w+)\s*=\s*(\d+)', enum_text)}
    for value in item_types:
        keys.update('home_notice_itemType_' + names[value] + suffix for suffix in ('_ui', '_tip'))
    texts, language = {}, {}
    with Apk.current() as apk:
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile', 'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance), payload_sha256=sha(verified.data))
    required = {'home_notice_' + kind + suffix for kind in ('Level', 'MaxProfessionRank', 'Rank') for suffix in ('_ui', '_tip')}
    condition_rows = {row['ClassId']: row['Condition'] for row in current['conditions']}
    def notice_types(node):
        if not node:
            return set()
        values = {int(node['ItemType'])} if node['_type'] == 'HasItemTypeCondition' else set()
        for identity in node.get('Ids') or []:
            values |= notice_types(condition_rows[identity])
        return values
    selected_types = set().union(*(notice_types(row['UnlockCondition']) for row in current['furniture']))
    required |= {'home_notice_itemType_' + names[value] + suffix for value in selected_types for suffix in ('_ui', '_tip')}
    assert required <= texts.keys(), sorted(required - texts.keys())
    write(DATA, (json.dumps(dict(manifest=source.version, sortOrder=native['sort_order'], texts=[dict(key=key, value=value) for key, value in sorted(texts.items())]), ensure_ascii=False, indent=2) + '\n').encode()); meta(DATA)
    for p in (Path(__file__), ROOT / 'scripts/templates/home_condition_notices/HomeNoticeServices.cs', payload,
              code / 'common-source/Common/Rank.cs', code / 'common-source/Common/SubRank.cs', code / 'common-source/Common/ItemType.cs'):
        inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
    bindings = [ROOT / name for name in (
        'unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeNoticeFactory.cs',
        'unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeNoticeFactory.cs.meta',
        'unity/Assets/Game/Runtime/Offline/HomeUI/Zjcs.Offline.HomeUI.asmdef',
        'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.cs',
        'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.Cart.cs',
        'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
        'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeCartServices.cs',
        'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeCartWindows.cs',
        'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineUiFontInstance.cs',
        'unity/Assets/Game/Runtime/Official/ProfessionUI/FontAssetFontService.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeHudAssets.cs')]
    validation = [ROOT / name for name in ('scripts/test_home_condition_notices.ps1',
        'scripts/fixtures/home_condition_notices_validation.cs', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1',
        'assets/reference/home-bed-native-source-manifest.json', 'assets/reference/home-condition-source-manifest.json',
        'assets/reference/partner-condition-source-manifest.json',
        'assets/reference/current-existing-ttf-fonts-source-manifest.json',
        'assets/reference/current-retained-font-material-source-manifest.json',
        'assets/reference/home-hud-native-source-manifest.json')]
    borrowed = [ROOT / name for name in (
        'unity/Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
        'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset',
        'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF Material_2.mat',
        'unity/Assets/Official/Partners/UI/Card/Converted/f2e1ff40e17239bc.shader',
        'unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset',
        'unity/Assets/Official/Commerce/Art/fonts/FZY4K.ttf')]
    font_proof = json.loads((ROOT / 'assets/reference/current-existing-ttf-fonts-source-manifest.json').read_bytes())
    assert font_proof['manifest'] == source.version
    assert any(row['sha256'] == sha(borrowed[-1].read_bytes()) and 'FZY4K' in row['path'] for row in font_proof['outputs'])
    atlas = 'unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset'
    revision = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD']).decode().strip()
    borrowed_hashes = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in borrowed if p.relative_to(ROOT).as_posix() != atlas}
    borrowed_hashes[atlas] = sha(subprocess.check_output(['git', '-C', str(ROOT), 'show', revision + ':' + atlas]))
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs, native_settings=native, language=language,
        runtime_bindings={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in bindings},
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validation},
        borrowed_runtime_resources=borrowed_hashes, borrowed_resource_revisions={atlas: revision},
        adaptations=['Original notice bodies keep branch, refresh, timer, sort and callback order. Explicit services replace client singletons and logging.',
            'Composite expansion and first-type deduplication use the original parser; condition types and rank/item enums reuse the shared original condition module.',
            'Current native HomeSettings sort order and selected Chinese keys remain separate from local condition/player ownership.',
            'Native notice text reuses the formal home regional font, its original material and the shared raw-font service. The existing owned-font module isolates mutable glyph/atlas state and releases it after native instances.'],
        scope='Shared original condition notices, current sort/text configuration and production furniture/cart bindings. Isolated original native notice rendering and transitions; complete building flows and Windows Player remain separate.'), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Prepared original furniture notices:', len(outputs), 'outputs')


if __name__ == '__main__':
    build()
