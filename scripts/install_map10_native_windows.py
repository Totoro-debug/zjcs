"""Install source window bindings only after their actual native Unity exercise."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def install(work, log):
    if work.resolve().parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file() or log.parent != work:
        raise ValueError('Use the completed owned native island window exercise')
    text = log.read_text('utf-8-sig')
    if any(word in text for word in ('Exception:', 'error CS', 'Shader error')) or not all(word in text for word in (
        'MAP10_NATIVE_WINDOW_ALL_PREFABS_PASSED', 'MAP10_NATIVE_WINDOW_BINDINGS_PASSED',
        'MAP10_NATIVE_SCENE_WINDOW_ENTRY_PASSED', 'MAP10_NATIVE_SCENE_WINDOW_WAIT_AND_CAMERA_PASSED',
        'MAP10_NATIVE_FUNCTION_MENU_PASSED', 'MAP10_NATIVE_FULL_MINIMAP_PASSED', 'MAP10_NATIVE_SCENE_UI_ENVIRONMENT_PASSED',
        'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')):
        raise ValueError('Pass the actual native container, popup factory, masks and island regression flow')
    staged = work / 'map10-native-windows'
    proof = json.loads((staged / 'source-manifest.json').read_bytes())
    validation = json.loads((staged / 'validation-inputs.json').read_bytes())
    for row in [proof['uiSource'], proof['generator'], *validation['inputs']]:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Native window source changed after validation: ' + row['path'])
    payload = (staged / 'bindings.json').read_bytes()
    if hashlib.sha256(payload).hexdigest() != validation['payload_sha256']:
        raise ValueError('Native window field payload changed after validation')
    target = ROOT / 'unity/Assets/Game/Resources/Map10/Windows/window-bindings.json'
    receipt = ROOT / 'assets/reference/official-map/map10-native-window-bindings-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    known = {row['path']: row['sha256'] for row in previous.get('outputs', [])}
    writes = {target: payload}
    for path in (target, target.parent):
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            writes[meta] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs:map10-native-windows:' + path.relative_to(ROOT).as_posix()).hex + '\n'
                + ('folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n' if path == target.parent else '')).encode()
    for path, raw in writes.items():
        if path.exists() and path.read_bytes() != raw and known.get(path.relative_to(ROOT).as_posix()) != identity(path)['sha256']:
            raise ValueError('Preserve a changed native window output: ' + str(path))
    for path, raw in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    proof['inputs'] = validation['inputs']
    proof['outputs'] = [identity(path) for path in (target, Path(str(target) + '.meta'), Path(str(target.parent) + '.meta'))]
    proof['installer'] = identity(Path(__file__).resolve())
    proof['scope'] = ('Current native popup/container, WorldUIRoot and WorldPanel serialized bindings and original ordinary-mask implementation. '
        'Actual original factory/container show, mask, close and story-wait behavior with source prefabs was verified. '
        'Production island dialogue and story window entry points use the application manager, original scene container '
        'and factory; existing typed views delegate to that original owner. Native wait/cancellation, close callbacks '
        'and actual fullscreen camera behavior are exercised. Function menu and full minimap use the original factory. '
        'Original main-UI node references, force lock, other-UI references and the authored scene CanvasGroup keep popup containers alive '
        'while hiding HUD. Other feature-window routing and complete story flows remain separate required integration.')
    receipt.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed source-verified native island window and scene UI bindings.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--log', type=Path, required=True)
    args = parser.parse_args()
    install(args.workspace.resolve(), args.log.resolve())
