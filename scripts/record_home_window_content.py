"""Record current loop-list contracts and the local popup content-injection boundary."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

RECEIPT = ROOT / 'assets/reference/home-window-content-source-manifest.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    originals = [code / relative for relative in (
        'loop-scrollrect-source/UnityEngine.UI/LoopScrollMultiPrefabSource.cs',
        'loop-scrollrect-source/UnityEngine.UI/LoopScrollRectMulti.cs',
        'framework-firstpass-source/Framework.UI/WindowContainer.cs')]
    inputs = source.verify_code_files(originals)
    if 'ServiceProviderExtensions.Instantiate(mServiceProvider, Prefabs[prefabIdxByItemIdx], mPoolRoot, false)' not in originals[0].read_text('utf-8-sig'):
        raise ValueError('Review the selected native loop-list instantiation contract')
    for path in (Path(__file__), ROOT / 'scripts/official_source.py', ROOT / 'official-source.json'):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path)
    runtime = [ROOT / relative for relative in (
        'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
        'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionGameObjectPoolBridge.cs',
        'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll/LoopScrollRectMulti.cs',
        'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll/LoopScrollMultiPrefabSource.cs',
        'unity/Assets/Game/Runtime/Offline/PartnersUI/OfflineUiBindingModule.cs',
        'scripts/fixtures/home_currency_windows_native_validation.cs')]
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, runtime_bindings={path.relative_to(ROOT).as_posix(): digest(path) for path in runtime},
        retained_native_resources='assets/reference/home-currency-windows-native-source-manifest.json',
        scope='Current original loop-list prefab indexing, inactive pool and provider-instantiation contract. '
              'The local window-content boundary supplies common controls and the owning popup font service, '
              'then profile injection, before returning an inactive child. Ownership validation, failed-injection '
              'cleanup and normal closing lifetime are local host responsibilities. Existing currency resource '
              'payloads retain their historical source; task ownership and Windows Player acceptance are separate.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = build()
    if args.check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Popup content source bindings differ')
    else:
        RECEIPT.write_bytes(raw)
    print('HOME_WINDOW_CONTENT_SOURCE_VERIFIED')
