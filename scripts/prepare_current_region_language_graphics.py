"""Port native regional language sprites and language-group image sizing."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from official_source import OfficialSource, ROOT

FOLDER = 'unity/Assets/Game/Runtime/Official/LanguageGraphics'
RECEIPT = 'assets/reference/region-language-graphics-source-manifest.json'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Review changed native language graphics binding: ' + old)
    return text.replace(old, new)


def member(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def normalized(text):
    return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    names = ('LanguageRegionImage', 'LanguageRegionImageConfig', 'MultiLanguageImgControler')
    paths = [code / 'launch-source' / (name + '.cs') for name in names]
    shared = {
        'region': ('launch-source/Common/RegionCodeEnum.cs', 'SharedLaunch/RegionCodeEnum.cs'),
        'language': ('framework-firstpass-source/Framework/LanguageType.cs', 'World/NativeLabelUI/Framework/LanguageType.cs'),
        'service': ('framework-firstpass-source/Framework/ILanguageTypeService.cs', 'World/NativeLabelUI/Framework/ILanguageTypeService.cs'),
        'group': ('launch-source/LanguageGroup.cs', 'World/MainlineMiniMapHud/LanguageGroup.cs'),
        'groups': ('launch-source/LanguageGroupConfig.cs', 'World/MainlineMiniMapHud/LanguageGroupConfig.cs'),
        'dictionary': ('framework-firstpass-source/MonoDictionary.cs', 'World/NativeMap13Labels/MonoDictionary.cs'),
    }
    reused = {}
    for key, (original, migrated) in shared.items():
        original = code / original
        target = ROOT / 'unity/Assets/Game/Runtime/Official' / migrated
        paths.append(original)
        reused[key] = dict(path=target.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(target.read_bytes()).hexdigest())
        text, existing = original.read_text('utf8'), target.read_text('utf8')
        if key in ('region', 'language', 'group', 'service'):
            declaration = 'public interface ILanguageTypeService' if key == 'service' else 'public enum ' + {'region':'RegionCodeEnum','language':'LanguageType','group':'LanguageGroup'}[key]
            if normalized(member(text, declaration)) != normalized(member(existing, declaration)):
                raise ValueError('Review shared current language contract: ' + key)
        elif key == 'groups':
            for signature in ('public LanguageGroup GetLanguageGroupByType(LanguageType type)', 'private void InitLanguage2GroupDict()'):
                if normalized(member(text, signature)) != normalized(member(existing, signature)):
                    raise ValueError('Review shared current language-group lookup')
    proof = source.verify_code_files(paths)
    outputs = {}
    for name in names:
        text = (code / 'launch-source' / (name + '.cs')).read_text('utf8')
        text = re.sub(r'^using Framework(?:\.Config|\.DependencyInjection)?;\n', '', text, flags=re.M)
        if name == 'LanguageRegionImage':
            text = replace_once(text, ': MultiLanguageUI', ': WorldMultiLanguageUI')
        elif name == 'MultiLanguageImgControler':
            text = text.replace('\t[Inject]\n', '')
            text = replace_once(text, 'IScriptableObjectConfig<LanguageGroupConfig> LanguageGroupConfig', 'LanguageGroupConfig LanguageGroupConfig')
            text = replace_once(text, '((IConfig<LanguageGroupConfig>)(object)LanguageGroupConfig).Value.GetLanguageGroupByType', 'LanguageGroupConfig.GetLanguageGroupByType')
            text = replace_once(text, 'TryGetValue(languageGroupByType, ref sizeSetting2)', 'TryGetValue(languageGroupByType, out sizeSetting2)')
            boundary = '''    // Bind the existing native services before this component is enabled.
    public void Configure(ILanguageTypeService language, LanguageGroupConfig groups)
    {
        LanguageTypeService = language ?? throw new ArgumentNullException(nameof(language));
        LanguageGroupConfig = groups ? groups : throw new ArgumentNullException(nameof(groups));
    }

'''
            text = replace_once(text, '\tprivate void Awake()', boundary + '\tprivate void Awake()')
        text = ('namespace Zjcs.Official.LanguageGraphics\n{\n'
            'using Object = UnityEngine.Object;\n'
            'using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;\n'
            'using Zjcs.Official.World.NativeLabelUI.Framework;\n'
            'using Zjcs.Official.World.NativeMap13Labels;\n'
            'using Zjcs.Official.World.Map13MiniMap;\n'
            'using Zjcs.Official.WorldUI;\n' + text + '\n}\n')
        outputs[FOLDER + '/' + name + '.cs'] = text.encode('utf8')
    outputs[FOLDER + '/Zjcs.Official.LanguageGraphics.asmdef'] = (json.dumps(dict(name='Zjcs.Official.LanguageGraphics', references=[
        'Launch', 'Zjcs.Official.WorldUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Official.World.NativeMap13Labels', 'Zjcs.Official.World.MainlineMiniMapHud', 'Unity.ugui']), indent=2) + '\n').encode('utf8')
    for name in [*outputs, FOLDER]:
        folder = name == FOLDER
        importer = 'folderAsset: yes\nDefaultImporter:\n' if folder else 'AssemblyDefinitionImporter:\n' if name.endswith('.asmdef') else 'MonoImporter:\n  serializedVersion: 2\n'
        outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:region-language-graphics:' + name).hex + '\n' + importer + '  externalObjects: {}\n').encode('utf8')
    receipt = dict(manifest=source.version, original_code_inputs=proof, reused_contracts=reused,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        validation_inputs={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in (
            'scripts/test_region_language_graphics.ps1', 'scripts/fixtures/region_language_graphics_validation.cs')},
        outputs={name:hashlib.sha256(raw).hexdigest() for name,raw in outputs.items()},
        adaptations=['Namespace and explicit binding of existing language and language-group services before activation.',
            'The decompiled MonoDictionary.TryGetValue ref argument is restored to the existing typed out signature.'],
        scope='Original CN/default-region sprite selection, default-language fallback and language-group RectTransform/LayoutElement sizing; page assets and owners remain page-specific.')
    return outputs, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--verify', action='store_true')
    mode.add_argument('--stage', type=Path)
    args = parser.parse_args()
    outputs, receipt = build()
    destination = ROOT if not args.stage else args.stage.resolve()
    if args.stage:
        root = (ROOT / 'output/validation').resolve()
        if destination == root or not destination.is_relative_to(root):
            raise ValueError('Stage inside an owned validation workspace')
    if args.install:
        for name, raw in outputs.items():
            path = destination / name
            if path.exists() and path.read_bytes() != raw:
                raise ValueError('Preserve an existing regional language graphic: ' + name)
    for name, raw in outputs.items():
        path = destination / name
        if args.verify:
            if path.read_bytes() != raw: raise ValueError('Native regional language graphic differs: ' + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    path = destination / RECEIPT
    if args.verify:
        if json.loads(path.read_bytes()) != receipt: raise ValueError('Regional language graphic receipt differs')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Verified three native regional language graphics and shared contracts.')


if __name__ == '__main__':
    main()
