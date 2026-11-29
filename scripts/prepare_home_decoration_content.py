"""Port original decoration contents, collection rules and preview lifecycle."""
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha


def span(text, signature):
    start = text.index(signature)
    first = text.index('{', start)
    depth = 1
    end = first + 1
    while depth:
        if text[end] == '{': depth += 1
        elif text[end] == '}': depth -= 1
        end += 1
    return start, end


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Review original decoration statement: ' + before)
    return text.replace(before, after)


def clean(text):
    text = text.replace('\r\n', '\n')
    text = re.sub(r'^using [^\n]+;\n', '', text, flags=re.M)
    return re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    common = source.prepared_path / 'official-code/common-source/Common'
    names = ('HomeSkinContent', 'HomeSkinFurnitureContent', 'HomeSkinThemeContent', 'HomeSkinEnvironmentContent',
             'IHomeSkinContent', 'HomeSkinPreviewData', 'ScrollRectUtil')
    inputs = source.verify_code_files([code / (name + '.cs') for name in names] +
        [common / (name + '.cs') for name in ('PlayerHomeDecorationDataExt', 'FurnitureSkinInfo', 'HomeThemeSkinInfo', 'HomeEnvironmentSkinInfo')])
    template = ROOT / 'scripts/templates/home_decoration_items/IHomeDecorationContentServices.cs'
    dependencies = [Path(__file__), template, ROOT / 'scripts/prepare_home_auto_increase_runtime.py',
        ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/GameObjectPool.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/GameObjectPoolBase.cs',
        ROOT / 'unity/Packages/com.cysharp.unitask/Runtime/PlayerLoopHelper.cs']
    for path in dependencies:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    destination = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
    receipt = ROOT / 'assets/reference/home-decoration-content-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    payloads = {}
    aliases = ''.join('using ' + name + ' = Zjcs.Official.HomeDecorationUI.HomeDecorationSkinInfo<Zjcs.Official.' + type_name + '>;\n'
        for name, type_name in (('FurnitureSkinInfo', 'HomeUI.EFurniture'), ('HomeThemeSkinInfo', 'HomeEntityCreation.HomeThemeType'),
                                ('HomeEnvironmentSkinInfo', 'HomeEntityCreation.HomeEnvironmentType')))
    header = ('// Original decoration content rules; explicit player/parser services.\n'
        'using System;\nusing System.Collections.Generic;\nusing System.Linq;\nusing UnityEngine;\nusing UnityEngine.UI;\n'
        'using Cysharp.Threading.Tasks;\nusing Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.HomeUI;\n'
        'using Zjcs.Official.HomeEntityCreation;\nusing Object = UnityEngine.Object;\n'
        'using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;\n'
        'using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;\n'
        'using AwardSourceData = System.Object;\nusing ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;\n'
        + aliases + 'namespace Zjcs.Official.HomeDecorationUI\n{\n')
    for name in names:
        body = clean((code / (name + '.cs')).read_text('utf-8-sig'))
        if name == 'HomeSkinContent':
            start, end = span(body, '\t[StructLayout(LayoutKind.Auto)]')
            body = body[:start] + body[end:]
            start, end = span(body, '\t[AsyncStateMachine(')
            body = body[:start] + ('\tprivate async UniTask SafeScrollToItem(RectTransform rectTransform)\n\t{\n'
                '\t\tawait UniTask.Yield((PlayerLoopTiming)12);\n'
                '\t\tHomeDecorationScrollRectUtil.ScrollToItem(mScrollRect, rectTransform);\n\t}') + body[end:]
            body = replace_once(body, '\t[Inject]\n\tprotected IScriptableObjectConfig<HomeViewControlConfig> HomeViewControlConfig { get; set; }',
                '\tpublic HomeViewControlConfig ViewConfig { protected get; set; }')
            body = replace_once(body, '\t[Inject]\n\tprotected IPublisher<HomeSkinPreviewData> PreviewPublisher { get; set; }',
                '\tpublic IHomeDecorationContentServices Services { protected get; set; }')
            for statement in ('\tprivate DisposableBag mDisposableBag;\n', '\t\tmDisposableBag = default;\n', '\t\tmDisposableBag.Dispose();\n'):
                body = replace_once(body, statement, '')
            if 'mDisposableBag' in body:
                raise ValueError('Review newly consumed decoration content resource lifetime')
            body = body.replace('MeManager.MainPlayer', 'Services.MainPlayer')
            body = body.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItemInfo(')
            body = body.replace('itemInfo.ItemType', 'Services.GetItemType(itemInfo)')
            body = body.replace('data.Info.ItemType', 'Services.GetItemType(data.Info)')
            body = body.replace('PreviewPublisher.Publish(', 'Services.PublishPreview(')
        elif name in ('HomeSkinFurnitureContent', 'HomeSkinThemeContent', 'HomeSkinEnvironmentContent'):
            category = {'HomeSkinFurnitureContent': ('Furniture', 'FurnitureSkinInfo', 'Furniture'),
                        'HomeSkinThemeContent': ('Theme', 'HomeThemeSkinInfo', 'HomeTheme'),
                        'HomeSkinEnvironmentContent': ('Environment', 'HomeEnvironmentSkinInfo', 'Environment')}[name]
            family, parser, equip = category
            body = body.replace('HomeViewControlConfig.Value.', 'ViewConfig.')
            body = body.replace('previewItem.ItemType', 'Services.GetItemType(previewItem)')
            for comparer, order in (('EFurniture', 'Furniture'), ('HomeThemeType', 'Theme'), ('HomeEnvironmentType', 'Environment')):
                body = body.replace('new PlayerHomeDecorationDataExt.' + comparer + 'Comparer()',
                                    'new HomeDecorationData.' + comparer + 'Comparer(() => Services.' + order + 'SortOrder)')
            for method in ('GetPlayerAllFurnitureSkinInfo', 'GetPlayerAllHomeThemeSkinInfo', 'GetPlayerAllEnvironmentSkinInfo'):
                body = body.replace('MeManager.MainPlayer.' + method + '(list)', 'HomeDecorationData.' + method + '(Services, list)')
            body = body.replace('MeManager.MainPlayer.GetCur' + equip + 'SkinId(', 'Services.GetCur' + equip + 'SkinId(')
            body = body.replace('MeManager.MainPlayer.HasFurniture(', 'Services.HasFurniture(')
            body = body.replace('Parsers.Instance.' + parser + 'Parser.Get(', 'Services.' + family + 'Parser.Get(')
            body = body.replace('.FurnitureType', '.Type').replace('.ThemeType', '.Type').replace('.EnvironmentType', '.Type')
            if family == 'Furniture':
                body = replace_once(body, 'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_preview_furniture_skin_not_unlock"));',
                                    'Services.SystemMessage("ui_preview_furniture_skin_not_unlock");')
            operation = {'Furniture': 'OperPlayerChangeFurnitureSkin', 'Theme': 'OperPlayerChangeHomeTheme',
                         'Environment': 'OperPlayerChangeHomeEnvironment'}[family]
            begin = body.index('\t\tServiceProxyBase<PlayerServiceProxyImpl>.Instance.' + operation)
            end = body.index('\n\t}', begin)
            body = body[:begin] + '\t\tServices.Equip' + {'Furniture': 'FurnitureSkin', 'Theme': 'HomeTheme', 'Environment': 'HomeEnvironment'}[family] + '(itemId, onSuccess);' + body[end:]
        elif name == 'ScrollRectUtil':
            body = body.replace('class ScrollRectUtil', 'class HomeDecorationScrollRectUtil')
            body = body.replace('Vector2.op_Implicit(', '(Vector2)(')
            name = 'HomeDecorationScrollRectUtil'
        body = re.sub(r'\.Deconstruct\(ref ([^,]+), ref ([^)]+)\)', r'.Deconstruct(out \1, out \2)', body)
        payloads[destination / (name + '.cs')] = (header + body + '\n}\n').encode('utf8')
    original = clean((common / 'PlayerHomeDecorationDataExt.cs').read_text('utf-8-sig'))
    snippets = []
    start, end = span(original, '\tpublic abstract class HomeComparer<T>')
    snippets.append(original[start:end])
    for enum_type, order in (('EFurniture', 'Furniture'), ('HomeThemeType', 'Theme'), ('HomeEnvironmentType', 'Environment')):
        snippets.append('\tpublic class ' + enum_type + 'Comparer : HomeComparer<' + enum_type + '>\n\t{\n'
            '\t\tprivate readonly Func<List<' + enum_type + '>> read;\n'
            '\t\tpublic ' + enum_type + 'Comparer(Func<List<' + enum_type + '>> read) { this.read = read; }\n'
            '\t\tprotected override List<' + enum_type + '> mSortOrder => read();\n\t}')
    for method in ('GetPlayerAllHomeThemeSkinInfo', 'GetPlayerAllFurnitureSkinInfo', 'GetPlayerAllEnvironmentSkinInfo'):
        start = original.index(' ' + method + '(')
        start = original.rfind('\tpublic static ', 0, start)
        _, end = span(original, original[start:original.index('\n', start)])
        body = original[start:end].replace('this Player player', 'this IHomeDecorationContentServices player')
        for parser, family in (('FurnitureSkinInfo', 'Furniture'), ('HomeThemeSkinInfo', 'Theme'), ('HomeEnvironmentSkinInfo', 'Environment')):
            body = body.replace('Parsers.Instance.' + parser + 'Parser', 'player.' + family + 'Parser')
            body = body.replace(parser + 'Parser ', 'IHomeDecorationSkinParser<' + {'Furniture':'EFurniture', 'Theme':'HomeThemeType', 'Environment':'HomeEnvironmentType'}[family] + '> ')
        for enum_type, order in (('EFurniture', 'Furniture'), ('HomeThemeType', 'Theme'), ('HomeEnvironmentType', 'Environment')):
            body = body.replace('new ' + enum_type + 'Comparer()', 'new ' + enum_type + 'Comparer(() => player.' + order + 'SortOrder)')
        body = body.replace('.FurnitureType', '.Type').replace('.ThemeType', '.Type').replace('.EnvironmentType', '.Type')
        body = re.sub(r'\.Deconstruct\(ref ([^,]+), ref ([^)]+)\)', r'.Deconstruct(out \1, out \2)', body)
        snippets.append(body)
    payloads[destination / 'HomeDecorationData.cs'] = (header + 'public static class HomeDecorationData\n{\n' + '\n\n'.join(snippets) + '\n}\n}\n').encode('utf8')
    payloads[destination / 'IHomeDecorationContentServices.cs'] = template.read_bytes()
    for path, raw in payloads.items():
        if path.exists() and path.read_bytes() != raw and previous.get('outputs', {}).get(path.relative_to(ROOT).as_posix()) != sha(path):
            raise ValueError('Preserve changed original decoration content source: ' + str(path))
    outputs = {}
    for path, raw in payloads.items():
        path.write_bytes(raw)
        for item in (path, metadata(path)):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        adaptation='Original content selection, ownership guard, preview/reset, collection/default/sort branches retained; typed player/parser boundaries and success callbacks; generated await state rewritten using the same UniTask Yield(12); existing original pool reused; empty disposable bag removed.',
        scope='Original list/content controllers and collection rules; concrete offline services and native host/prefab integration pending.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_CONTENT_PORTED', flush=True)


if __name__ == '__main__':
    build()
