"""Install verified current native decoration prefabs and their original texts."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_home_auto_increase_runtime import metadata
from npc_travel_language import language


def checked(row):
    path = ROOT / row['path']
    if identity(path)['sha256'] != row['sha256']:
        raise ValueError('Changed verified decoration source: ' + row['path'])
    return path


def enum_names(path):
    body = path.read_text('utf-8-sig').split('{', 1)[1].split('}', 1)[0]
    result, index = {}, 0
    for declaration in body.split(','):
        match = re.fullmatch(r'\s*(\w+)\s*(?:=\s*(\d+))?\s*', declaration)
        if not match:
            raise ValueError('Review current decoration enum: ' + str(path))
        if match[2] is not None:
            index = int(match[2])
        result[index] = match[1]
        index += 1
    return result


def install(work):
    work = work_directory(work)
    folder = work / 'current-home-decoration-bound'
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed current native window stage')
    checked(proof['generator'])
    recovered_path = checked(proof['recovered_source'])
    recovered = json.loads(recovered_path.read_bytes())
    inputs = dict(proof['native_inputs'])
    for path, digest in inputs.items():
        checked(dict(path=path, sha256=digest))
    for row in proof['runtime_scripts'].values():
        checked(row)
        checked(dict(path=row['path'] + '.meta', sha256=row['meta_sha256']))
    keys = {'ui_preview_furniture_skin_not_unlock'}
    for row in recovered['prefabs']:
        path = recovered_path.parent / row['output']
        if identity(path)['sha256'] != row['output_sha256']:
            raise ValueError('Changed recovered native decoration hierarchy')
        data = json.loads(path.read_bytes())
        for component in data['scripts']:
            if component['type'] == 'MultiLanguageText':
                key = data['documents'][str(component['nativeFileID'])]['MonoBehaviour']['myKey']
                if key and '{' not in key:
                    keys.add(key)
    rules_receipt = ROOT / 'assets/reference/home-rules-current-source-manifest.json'
    current = json.loads(rules_receipt.read_bytes())
    if current['manifest'] != source.version:
        raise ValueError('Use the current decoration tables')
    tables = json.loads(checked(current['output']).read_bytes())['tables']
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs.update(source.verify_code_files([common / (name + '.cs') for name in (
        'LanguageUtils', 'EFurniture', 'HomeThemeType', 'HomeEnvironmentType')]))
    localization = source.prepared_path / 'official-code/framework-firstpass-source/Framework/LocalizationTextService.cs'
    inputs.update(source.verify_code_files([localization]))
    for table, field, enum_name, prefix in (
        ('furniture_skin', 'FurnitureType', 'EFurniture', 'Efurniture'),
        ('home_theme_skin', 'ThemeType', 'HomeThemeType', 'HomeThemeType'),
        ('home_environment_skin', 'EnvironmentType', 'HomeEnvironmentType', 'HomeEnvironmentType')):
        names = enum_names(common / (enum_name + '.cs'))
        for row in tables[table]:
            keys.add(prefix + '.' + names[row[field]])
            keys.add('item_' + str(row['SkinItemId']) + '_name')
    texts, text_sources = language(keys, source)
    missing = keys - texts.keys()
    if missing - {'ui_null'}:
        raise ValueError('Missing original decoration text: ' + repr(sorted(missing)))
    # The original LocalizationTextService returns the key for missing entries.
    # Keep ui_null absent from the text table; do not invent its translation.
    planned = []
    for row in proof['outputs']:
        relative = row['path']
        if not relative.startswith(('unity/Assets/Game/Resources/Home/Decoration/UI/', 'unity/Assets/Official/Home/DecorationNative/')):
            raise ValueError('Unexpected native decoration asset destination')
        target = ROOT / relative
        if target.resolve() != target:
            raise ValueError('Native decoration destination contains a path redirection')
        staged = checked(row['staged'])
        previous = identity(target) if target.is_file() else None
        if previous != row['previous'] and (previous is None or previous['sha256'] != row['staged']['sha256']):
            raise ValueError('Preserve changed decoration asset: ' + relative)
        planned.append((target, staged.read_bytes()))
    text_path = ROOT / 'unity/Assets/Game/Resources/Home/Decoration/texts.json'
    raw = (json.dumps(dict(texts=[dict(key=key, text=texts[key]) for key in sorted(texts)]), ensure_ascii=False, indent=2) + '\n').encode()
    if text_path.exists() and text_path.read_bytes() != raw:
        raise ValueError('Preserve changed decoration texts')
    # Mutate only after all official sources and destination ownership pass.
    for target, raw_asset in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_asset)
    text_path.write_bytes(raw)
    installed = [identity(path) for path, _ in planned] + [identity(text_path), identity(metadata(text_path))]
    folders = set()
    for path, _ in planned:
        parent = path.parent
        while parent != ROOT / 'unity/Assets':
            if (parent.is_relative_to(ROOT / 'unity/Assets/Game/Resources/Home/Decoration/UI') or
                    parent.is_relative_to(ROOT / 'unity/Assets/Official/Home/DecorationNative')):
                folders.add(parent)
            parent = parent.parent
    for parent in sorted(folders):
        installed.append(identity(metadata(parent, folder=True)))
    for path in (Path(__file__), ROOT / 'scripts/npc_travel_language.py', ROOT / 'scripts/prepare_home_auto_increase_runtime.py', rules_receipt,
                 ROOT / 'unity/Assets/Game/Runtime/Offline/HomeDecorationUI/OfflineHomeDecorationTexts.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/HomeDecorationUI/OfflineHomeDecorationTexts.cs.meta'):
        inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        generator=proof['generator'], prefabs=proof['prefabs'], runtime_scripts=proof['runtime_scripts'],
        dependencies=proof['dependencies'], native_inputs=proof['native_inputs'], text_sources=text_sources,
        text_keys=sorted(keys), missing_keys=sorted(missing), installed_outputs=installed,
        scope='Original native decoration roots/dependencies and current Chinese text; complete rendered window and production scene integration remain pending.')
    (ROOT / 'assets/reference/home-decoration-window-assets-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_HOME_DECORATION_WINDOW_ASSETS_INSTALLED', len(proof['prefabs']), 'prefabs;', len(texts), 'texts')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
