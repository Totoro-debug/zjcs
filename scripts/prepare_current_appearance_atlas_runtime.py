"""Migrate the current official atlas proxy using the shared framework proxy."""
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_partner_card_native import script_id


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def metadata(path, folder=False):
    sidecar = Path(str(path) + '.meta')
    if sidecar.exists():
        raw = sidecar.read_bytes()
        if b'\r\n' in raw:
            sidecar.write_bytes(raw.replace(b'\r\n', b'\n'))
        return sidecar
    token = hashlib.md5(('zjcs:appearance-atlas:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
    importer = 'DefaultImporter' if folder else 'MonoImporter' if path.suffix == '.cs' else 'AssemblyDefinitionImporter'
    text = 'fileFormatVersion: 2\nguid: ' + token + '\n'
    if folder:
        text += 'folderAsset: yes\n'
    sidecar.write_bytes((text + importer + ':\n  externalObjects: {}\n').encode())
    return sidecar


def member(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    value = re.sub(r'//[^\n]*', '', text[start:end])
    value = value.replace('AssetOperationHandle<T>', 'IHomeHudAssetHandle<T>').replace('EOperationStatus', 'int')
    return re.sub(r'\s+', '', value)


def build(validation=None):
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/AppearanceSystem.Runtime/AppearanceAtlasAsset.cs'
    framework = source.prepared_path / 'official-code/framework-source/ResourceAssetProxy.cs'
    verified = source.verify_code_files([original, framework])
    assert script_id('AppearanceSystem.Runtime', 'AppearanceAtlasAsset') == -640159251
    folder = ROOT / 'unity/Assets/Game/Runtime/Official/AppearanceAtlasAssets'
    folder.mkdir(exist_ok=True)
    text = original.read_text('utf-8-sig')
    assert text.count('namespace AppearanceSystem.Runtime;') == 1
    text = text.replace('namespace AppearanceSystem.Runtime;', 'namespace Zjcs.Official.AppearanceAtlasAssets\n{')
    text = text.replace('ResourceAssetProxy<SpineAtlasAsset>', 'BoundResourceAssetProxy<SpineAtlasAsset>')
    boundary = '''
    // The local resource host supplies the original proxy's scene service.
    public string SourceGuid => mSourceAtlasAsset.Guid;
    public void BindResourceLoader(Zjcs.Official.HomeHudUI.IHomeHudResourceLoader loader)
        => mSourceAtlasAsset.Loader = loader;
'''
    end = text.rfind('}')
    text = text[:end] + boundary + text[end:] + '\n}\n'
    target = folder / 'AppearanceAtlasAsset.cs'
    target.write_bytes(text.encode())
    files = [target, folder / 'BoundResourceAssetProxy.cs', folder / 'Zjcs.Official.AppearanceAtlasAssets.asmdef',
        ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeAppearanceAtlasAsset.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/Zjcs.Offline.NativeSpine.asmdef',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeHudUI/ResourceAssetProxy.cs']
    outputs = [identity(metadata(folder, folder=True))]
    for path in files:
        outputs.extend([identity(path), identity(metadata(path))])
    shared_proxy = ROOT / 'unity/Assets/Game/Runtime/Official/HomeHudUI/ResourceAssetProxy.cs'
    methods = ['public override T Load()', 'public override void LoadAsync(', 'public override void Unload()',
               'private void HandleCompleted(']
    for signature in methods:
        assert member(framework.read_text('utf-8-sig'), signature) == member(shared_proxy.read_text('utf-8-sig'), signature), signature
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, official_sources=verified,
        originals=[identity(original), identity(framework)], generator=identity(Path(__file__)), outputs=outputs,
        shared_proxy_verified_methods=methods,
        operation='Keep the official lazy atlas source, property delegation and Clear bodies. Reuse the migrated '
                  'framework ResourceAssetProxy for requests/cache/completion. The local subclass binds its exact '
                  'source atlas; an explicitly assigned scene container keeps its original lookup priority.')
    if validation is not None:
        result = json.loads((validation / 'appearance-atlas-runtime-result.json').read_bytes())
        assert result == dict(passed=True, checks=19)
        proof['runtime_validation'] = dict(**result,
            fixture=identity(ROOT / 'scripts/fixtures/current_appearance_atlas_validation.cs'),
            staging=identity(ROOT / 'scripts/prepare_current_appearance_atlas_validation.py'),
            scope='Unity import/compilation and original lazy loading, property delegation, Clear, destroyed-source '
                  'reload, scene-container priority and local-binding serialization. Production weapon rendering '
                  'is validated by the owning resource replacement.')
    receipt = ROOT / 'assets/reference/current-appearance-atlas-runtime-source-manifest.json'
    receipt.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Prepared current original appearance atlas runtime', flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validation', type=Path)
    build(parser.parse_args().validation)
