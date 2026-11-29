"""Migrate original decoration cards and shared subtab player-mark boundaries."""
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    categories = ('HomeSkinFurnitureSubTabItem', 'HomeSkinThemeSubTabItem', 'HomeSkinEnvironmentSubTabItem')
    names = ('HomeSkinItem', 'HomeSkinItemInfo', 'HomeSkinSubTabItem', 'HomeSkinMainTabItem', *categories,
             'IItemNewMark', 'IItemNewMarkManager', 'HomeSkinUtils')
    paths = [code / (name + '.cs') for name in names]
    common = source.prepared_path / 'official-code/common-source/Common'
    paths += [common / (name + '.cs') for name in
              ('LanguageUtils', 'ItemType', 'EFurniture', 'HomeThemeType', 'HomeEnvironmentType', 'FunctionType', 'HomeSkinType')]
    inputs = source.verify_code_files(paths)
    # Reuse the existing shared enums only while every original member matches.
    for name, folder in (('EFurniture', 'HomeUI'), ('HomeThemeType', 'HomeEntityCreation'),
                         ('HomeEnvironmentType', 'HomeEntityCreation')):
        shared = ROOT / 'unity/Assets/Game/Runtime/Official' / folder / (name + '.cs')
        declarations = []
        for path in (common / (name + '.cs'), shared):
            matches = re.findall(r'public enum ' + name + r'\s*\{([^}]+)\}', path.read_text('utf-8-sig'), re.S)
            if len(matches) != 1:
                raise ValueError('Review shared decoration enum: ' + str(path))
            declarations.append(re.sub(r'\s+', '', matches[0]).rstrip(','))
        if declarations[0] != declarations[1]:
            raise ValueError('Shared decoration enum differs from current official source: ' + name)
        inputs[shared.relative_to(ROOT).as_posix()] = sha(shared)
    function_type = ROOT / 'unity/Assets/Game/Runtime/Official/HomeHudUI/FunctionType.cs'
    for name in ('HomeFurnitureSkin', 'HomeThemeSkin', 'HomeEnvironmentSkin'):
        members = [re.findall(r'\b' + name + r'\s*=\s*(\d+)', path.read_text('utf-8-sig'))
                   for path in (common / 'FunctionType.cs', function_type)]
        if len(members[0]) != 1 or members[0] != members[1]:
            raise ValueError('Shared decoration function type differs from current official source: ' + name)
    inputs[function_type.relative_to(ROOT).as_posix()] = sha(function_type)
    template = ROOT / 'scripts/templates/home_decoration_items/IHomeDecorationItemServices.cs'
    subtab_template = template.with_name('IHomeDecorationSubTabServices.cs')
    for path in (Path(__file__), template, subtab_template, ROOT / 'scripts/prepare_home_auto_increase_runtime.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    destination = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
    receipt = ROOT / 'assets/reference/home-decoration-items-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    payloads = {}
    header = ('// Selected original decoration card; typed player services only.\n'
              'using System;\nusing System.Linq;\nusing UnityEngine;\n'
              'using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\n'
              'using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;\n'
              'using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;\n'
              'namespace Zjcs.Official.HomeDecorationUI\n{\n')
    for name in ('HomeSkinItem', 'HomeSkinItemInfo', 'HomeSkinSubTabItem', 'HomeSkinMainTabItem', *categories):
        body = (code / (name + '.cs')).read_text('utf-8-sig').replace('\r\n', '\n')
        body = re.sub(r'^using [^\n]+;\n', '', body, flags=re.M)
        if name in ('HomeSkinItem', 'HomeSkinSubTabItem', 'HomeSkinMainTabItem'):
            body = body.replace('IItemNewMark', 'IHomeDecorationItemNewMark')
            body, count = re.subn(r'\t\[Inject\]\n\tprivate IHomeDecorationItemNewMarkManager ItemNewMarkManager \{ get; set; \}',
                '\tpublic IHomeDecorationItemServices Services { private get; set; }', body)
            if count != 1:
                raise ValueError('Review original decoration mark manager injection')
            if name == 'HomeSkinSubTabItem':
                body = body.replace('IHomeDecorationItemServices Services { private get;',
                                    'IHomeDecorationSubTabServices Services { protected get;')
            elif name == 'HomeSkinMainTabItem':
                body = body.replace('IHomeDecorationItemServices Services {', 'IHomeDecorationSubTabServices Services {')
            body = body.replace('StateSwitcher<bool>', 'WorldStateSwitcher<bool>')
            body = body.replace('ItemNewMarkManager.', 'Services.')
        if name == 'HomeSkinItem':
            body, count = re.subn(r'\t\[Inject\]\n\tprivate IResourceLoader ResourceLoader \{ get; set; \}\n', '', body)
            if count != 1:
                raise ValueError('Review original decoration resource injection')
            # This card never adds a handle to its original bag. Remove its
            # declaration, default assignment and empty Dispose together.
            for statement in ('\tprivate DisposableBag mDisposableBag;\n', '\t\tmDisposableBag = default;\n',
                              '\t\tmDisposableBag.Dispose();\n'):
                if body.count(statement) != 1:
                    raise ValueError('Review original decoration empty disposable bag')
                body = body.replace(statement, '')
            if 'mDisposableBag' in body or 'ResourceLoader' in body:
                raise ValueError('Review newly consumed decoration resource lifetime')
            body = body.replace('HomeSkinUtils.CanShowNewMark(', 'Services.CanShowNewMark(')
            body = body.replace('MeManager.MainPlayer.FindItemsById(', 'Services.FindItemsById(')
            body = body.replace('RemoveNewItem(playerItemDataWrap.ItemIndex)', 'RemoveNewItem(playerItemDataWrap)')
        file_header = header
        if name == 'HomeSkinSubTabItem':
            file_header = header.replace('namespace Zjcs.',
                'using UnityEngine.Events;\nusing UnityEngine.UI;\n'
                'using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;\nnamespace Zjcs.', 1)
        if name in categories:
            file_header = header.replace('namespace Zjcs.',
                'using Zjcs.Official.HomeUI;\nusing Zjcs.Official.HomeEntityCreation;\n'
                'using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;\nnamespace Zjcs.', 1)
            body = body.replace('LanguageUtils.', 'HomeDecorationLanguage.')
            body = body.replace('itemInfo.ItemType', 'Services.GetItemType(itemInfo)')
            body = body.replace('HomeSkinUtils.', 'Services.')
            body = body.replace('Parsers.Instance.HomeThemeSkinInfoParser.Get(itemInfo.ClassId).ThemeType',
                                'Services.GetThemeType(itemInfo.ClassId)')
            body = body.replace('Parsers.Instance.HomeEnvironmentSkinInfoParser.Get(itemInfo.ClassId).EnvironmentType',
                                'Services.GetEnvironmentType(itemInfo.ClassId)')
        elif name == 'HomeSkinMainTabItem':
            file_header = header.replace('namespace Zjcs.',
                'using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;\n'
                'using FunctionType = Zjcs.Official.HomeHudUI.FunctionType;\nnamespace Zjcs.', 1)
            body = body.replace('itemData.Info.ItemType', 'Services.GetItemType(itemData.Info)')
            body = body.replace('HomeSkinUtils.', 'Services.')
        payloads[destination / (name + '.cs')] = (file_header + body + '\n}\n').encode('utf8')
    home_skin_type = (common / 'HomeSkinType.cs').read_text('utf-8-sig').replace('\r\n', '\n')
    if not home_skin_type.startswith('namespace Common;\n'):
        raise ValueError('Review original decoration main category declaration')
    payloads[destination / 'HomeSkinType.cs'] = ('namespace Zjcs.Official.HomeDecorationUI\n{\n'
        + home_skin_type.removeprefix('namespace Common;\n') + '\n}\n').encode('utf8')
    language = (common / 'LanguageUtils.cs').read_text('utf-8-sig').replace('\r\n', '\n')
    methods = []
    for name in ('GetFurnitureNameKey', 'GetHomeThemeNameKey', 'GetHomeEnvironmentNameKey'):
        matches = re.findall(r'\tpublic static string ' + name + r'\([^\n]+\)\n\t\{\n.*?\n\t\}', language, re.S)
        if len(matches) != 1:
            raise ValueError('Review original decoration language method: ' + name)
        methods.append(matches[0])
    payloads[destination / 'HomeDecorationLanguage.cs'] = (
        'using Zjcs.Official.HomeUI;\nusing Zjcs.Official.HomeEntityCreation;\n'
        'namespace Zjcs.Official.HomeDecorationUI\n{\npublic static class HomeDecorationLanguage\n{\n'
        + '\n\n'.join(methods) + '\n}\n}\n').encode('utf8')
    item_types = (common / 'ItemType.cs').read_text('utf-8-sig')
    entries = []
    for name in ('None', 'FurnitureSkin', 'HomeThemeSkin', 'HomeEnvironmentSkin'):
        matches = re.findall(r'^\s*' + name + r' = \d+,?$', item_types, re.M)
        if len(matches) != 1:
            raise ValueError('Review original decoration item type: ' + name)
        entries.append(matches[0].strip().rstrip(',') + ',')
    payloads[destination / 'HomeDecorationItemType.cs'] = (
        '// Selected original Common.ItemType members.\nnamespace Zjcs.Official.HomeDecorationUI\n{\n'
        'public enum HomeDecorationItemType\n{\n\t' + '\n\t'.join(entries) + '\n}\n}\n').encode('utf8')
    payloads[destination / 'IHomeDecorationItemServices.cs'] = template.read_bytes()
    payloads[destination / 'IHomeDecorationSubTabServices.cs'] = subtab_template.read_bytes()
    payloads[destination / 'Zjcs.Official.HomeDecorationUI.asmdef'] = (json.dumps(dict(
        name='Zjcs.Official.HomeDecorationUI', references=['Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI',
            'UnityEngine.UI', 'Zjcs.Official.HomeUI', 'Zjcs.Official.HomeEntityCreation', 'Zjcs.Official.HomeCamera',
            'Zjcs.Official.HomeHudUI', 'UniTask', 'Zjcs.Official.HomeEntityBindings']), indent=2) + '\n').encode()
    # Check all replacements before writing any runtime source.
    for path, raw in payloads.items():
        if path.exists() and path.read_bytes() != raw and previous.get('outputs', {}).get(path.relative_to(ROOT).as_posix()) != sha(path):
            raise ValueError('Preserve changed decoration runtime source: ' + str(path))
    destination.mkdir(exist_ok=True)
    outputs = {}
    folder_meta = metadata(destination, folder=True)
    outputs[folder_meta.relative_to(ROOT).as_posix()] = sha(folder_meta)
    for path, raw in payloads.items():
        path.write_bytes(raw)
        for item in (path, metadata(path)):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        adaptation='Original card methods, item identity, category filters, language keys, main-tab function parsing and tab mark lifecycle retained; player/parser/new-mark services explicit; unused card resource injection and empty disposable bag removed.',
        scope='Cards and main/furniture/theme/environment tabs only; host integration and original rendered panel pending.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('HOME_DECORATION_CARDS_PORTED: original selection and mark lifecycle retained', flush=True)


if __name__ == '__main__':
    build()
