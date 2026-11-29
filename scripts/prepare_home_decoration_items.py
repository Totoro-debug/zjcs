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
    names = ('HomeSkinItem', 'HomeSkinItemInfo', 'HomeSkinSubTabItem', 'IItemNewMark', 'IItemNewMarkManager', 'HomeSkinUtils')
    paths = [code / (name + '.cs') for name in names]
    inputs = source.verify_code_files(paths)
    template = ROOT / 'scripts/templates/home_decoration_items/IHomeDecorationItemServices.cs'
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_auto_increase_runtime.py'):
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
    for name in ('HomeSkinItem', 'HomeSkinItemInfo', 'HomeSkinSubTabItem'):
        body = (code / (name + '.cs')).read_text('utf-8-sig').replace('\r\n', '\n')
        body = re.sub(r'^using [^\n]+;\n', '', body, flags=re.M)
        if name in ('HomeSkinItem', 'HomeSkinSubTabItem'):
            body = body.replace('IItemNewMark', 'IHomeDecorationItemNewMark')
            body, count = re.subn(r'\t\[Inject\]\n\tprivate IHomeDecorationItemNewMarkManager ItemNewMarkManager \{ get; set; \}',
                '\tpublic IHomeDecorationItemServices Services { private get; set; }', body)
            if count != 1:
                raise ValueError('Review original decoration mark manager injection')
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
        payloads[destination / (name + '.cs')] = (file_header + body + '\n}\n').encode('utf8')
    payloads[destination / 'IHomeDecorationItemServices.cs'] = template.read_bytes()
    payloads[destination / 'Zjcs.Official.HomeDecorationUI.asmdef'] = (json.dumps(dict(
        name='Zjcs.Official.HomeDecorationUI', references=['Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'UnityEngine.UI']), indent=2) + '\n').encode()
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
        adaptation='Original card methods, item identity and generic subtab toggle/mark lifecycle retained; player/new-mark services explicit; unused card resource injection and empty disposable bag removed.',
        scope='Card selection, icon state, generic subtab and new-item mark callbacks only; concrete categories, host integration and original rendered panel pending.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('HOME_DECORATION_CARDS_PORTED: original selection and mark lifecycle retained', flush=True)


if __name__ == '__main__':
    build()
