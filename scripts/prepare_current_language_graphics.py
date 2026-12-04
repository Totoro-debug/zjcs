"""Reproduce current language Image/UIMesh ports and preserve shared runtime contracts."""
from pathlib import Path
import sys, re, uuid, json, hashlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from official_source import OfficialSource

import argparse
from prepare_current_battle_hud import work_directory
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--work', type=Path, required=True)
parser.add_argument('--install', action='store_true')
parser.add_argument('--verify', action='store_true')
args = parser.parse_args()
if args.install and args.verify:
    parser.error('Choose installation or verification')
work = work_directory(args.work)
out = work / 'ports'
out.mkdir(exist_ok=True)
source = OfficialSource()
folder = source.prepared_path / 'official-code/framework-firstpass-source'
names = {'MultiLanguageUI': 'WorldMultiLanguageUI', 'MultiLanguageImage': 'WorldMultiLanguageImage',
         'MultiLanguageUIMesh': 'WorldMultiLanguageUIMesh', 'LanguageImagePathUtils': 'WorldLanguageImagePathUtils'}
paths = [folder / (name + '.cs') for name in names]
enum_source = folder / 'Framework/LanguageType.cs'
shared_enum = ROOT / 'unity/Assets/Game/Runtime/Official/World/NativeLabelUI/Framework/LanguageType.cs'
enum_body = lambda raw: re.sub(r'\s+', '', re.search(r'public enum LanguageType\s*\{[^}]*\}', raw)[0])
assert enum_body(enum_source.read_text('utf8')) == enum_body(shared_enum.read_text('utf8'))
proof = source.verify_code_files(paths + [enum_source])
for name, path in zip(names, paths):
    text = path.read_text(encoding='utf8').replace('\r\n', '\n')
    text = re.sub(r'^using (?:Framework(?:\.DependencyInjection|\.Logging(?:\.InterpolatedStringHandler)?)?|Microsoft\.Extensions\.Logging);\n', '', text, flags=re.M)
    text = text.replace('\t[Inject]\n', '')
    if name == 'MultiLanguageUI':
        text = re.sub(r'\n\tprotected ILogger<MultiLanguageUI> Logger \{ get; set; \}\n', '\n', text)
        text = text.replace('IMultiLanguageUIService', 'IWorldLanguageUIRegistry').replace('ILanguageTypeService', 'IWorldLanguageTypeService')
        at = text.index('\tprotected virtual void Awake()')
        text = text[:at] + '''        protected IWorldLanguageGraphicResources ResourceLoader { get; private set; }
        public void Configure(IWorldLanguageUIRegistry registry, IWorldLanguageTypeService language,
            IWorldLanguageGraphicResources resources)
        {
            mMultiLanguageUIService = registry ?? throw new System.ArgumentNullException(nameof(registry));
            mLanguageTypeService = language ?? throw new System.ArgumentNullException(nameof(language));
            ResourceLoader = resources ?? throw new System.ArgumentNullException(nameof(resources));
        }

''' + text[at:]
    elif name == 'MultiLanguageImage':
        a = text.index('\t\tGLoggerErrorInterpolatedStringHandler message;')
        b = text.index('\t\t\tmAssetHandle?.Release', a)
        text = text[:a] + '''        if (!ContainsPngExtension(mKey)) Debug.LogError("MultiLanguageImage 多语言图片路径必须包含 .png 扩展名。gameObject:" + name + ", key:" + mKey);
        if (mResourceLoader == null || mLanguageTypeService == null)
            Debug.LogError("MultiLanguageImage 依赖注入未就绪，无法加载图片。path:" + gameObject + ", key:" + mKey);
        else
        {
''' + text[b:]
    if name in ('MultiLanguageImage', 'MultiLanguageUIMesh'):
        text = text.replace('private IResourceLoader mResourceLoader { get; set; }', 'private IWorldLanguageGraphicResources mResourceLoader => ResourceLoader;')
    if name == 'LanguageImagePathUtils':
        text = text.replace('IResourceLoader resourceLoader', 'IWorldLanguageGraphicResources resourceLoader')
    text = text.replace('AssetOperationHandle<Sprite>', 'IWorldLanguageSpriteHandle').replace('.LoadAsset<Sprite>(', '.LoadSprite(')
    text = text.replace('mAssetHandle.Release();', 'mAssetHandle.Release(false);')
    for old, new in names.items():
        text = re.sub(r'\b' + old + r'\b', new, text)
    text = 'namespace Zjcs.Official.WorldUI\n{\nusing Object = UnityEngine.Object;\nusing LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;\n' + text + '\n}\n'
    (out / (names[name] + '.cs')).write_bytes(text.encode('utf8'))

text = '''using System;
using UnityEngine;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
namespace Zjcs.Official.WorldUI
{
    public interface IWorldLanguageUIRegistry
    {
        void RegisterMultiLanguageUI(WorldMultiLanguageUI component);
        void UnregisterMultiLanguageUI(WorldMultiLanguageUI component);
    }
    public interface IWorldLanguageTypeService { LanguageType CurrentLanguage { get; } }
    public interface IWorldLanguageGraphicResources { IWorldLanguageSpriteHandle LoadSprite(string path); }
}
'''
(out / 'WorldLanguageGraphicBindings.cs').write_bytes(text.encode('utf8'))
generated = [out / (name + '.cs') for name in names.values()] + [out / 'WorldLanguageGraphicBindings.cs']
for path in generated:
    Path(str(path) + '.meta').write_bytes(('fileFormatVersion: 2\nguid: '
        + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:world-language-graphics:' + path.stem).hex
        + '\nMonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode())
(out / 'source-manifest.json').write_bytes((json.dumps(dict(manifest=source.version, original_code=proof,
    shared_enum=dict(path=shared_enum.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(shared_enum.read_bytes()).hexdigest()),
    outputs=[dict(path=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in generated]), indent=2) + '\n').encode())
print('Prepared five original language graphics ports with the existing shared language enum.')

receipt_path = ROOT / 'assets/reference/world-language-graphics-source-manifest.json'
previous = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else {}
known = {row['path']: row['sha256'] for row in previous.get('outputs', [])}
plans = []
for path in generated:
    for staged in (path, Path(str(path) + '.meta')):
        relative = 'unity/Assets/Game/Runtime/Official/WorldUI/' + staged.name
        plans.append((staged, ROOT / relative))
if args.install:
    for staged, target in plans:
        if target.exists() and target.read_bytes() != staged.read_bytes():
            if hashlib.sha256(target.read_bytes()).hexdigest() != known.get(target.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve modified language UI port: ' + str(target))
    for staged, target in plans:
        target.write_bytes(staged.read_bytes())
outputs = []
for staged, target in plans:
    if args.install or args.verify:
        if not target.is_file() or target.read_bytes() != staged.read_bytes():
            raise ValueError('Installed language graphic differs from the verified original port: ' + str(target))
    outputs.append(dict(path=target.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(staged.read_bytes()).hexdigest()))
adapter = ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineUiGraphicAdapter.cs'
local_adapters = [dict(path=p.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                  for p in (adapter, Path(str(adapter) + '.meta'))]
result = dict(format=1, manifest=source.version, original_code_inputs=proof,
    shared_language_type=dict(path=shared_enum.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(shared_enum.read_bytes()).hexdigest()),
    shared_sprite_handle=dict(path='unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageSpriteRenderer.cs',
        sha256=hashlib.sha256((ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageSpriteRenderer.cs').read_bytes()).hexdigest()),
    generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
    outputs=outputs, local_adapters=local_adapters,
    scope='Original language Image/UIMesh behavior and shared language/handle contracts; native page binding and rendering remain page-owned.')
if args.install:
    receipt_path.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
elif args.verify and result != previous:
    raise ValueError('Language graphic source receipt differs')
print('CURRENT_LANGUAGE_GRAPHICS_' + ('VERIFIED' if args.verify else 'INSTALLED' if args.install else 'STAGED'))
