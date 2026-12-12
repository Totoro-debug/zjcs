"""Install the selected UI import from a completed owned Unity validation process."""
from official_source import current_version
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work, status):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    if status.resolve().parent != work:
        raise ValueError('Use the completed import status in this workspace')
    state = json.loads(status.read_text(encoding='utf-8-sig'))
    if state.get('Phase') != 'completed' or state.get('ExitCode') != 0:
        raise ValueError('The native import process did not complete successfully')
    project = work / 'world-unity'
    source = ROOT / 'unity/Assets/Official/World/Map/10/UI/map10-native-ui.json'
    data = json.loads(source.read_bytes())
    staged = project / 'Assets/Game/Resources/Map10/UI'
    if data['manifest'] != current_version() or data['mapClassId'] != 10 or (staged / 'catalog.json').read_bytes() != source.read_bytes():
        raise ValueError('The imported catalog differs from the current island source')
    if any(not (staged / (panel['key'] + '.prefab')).is_file() for panel in data['panels']):
        raise ValueError('The native importer did not restore every panel')
    writes = {}
    for path in staged.rglob('*'):
        if path.is_file():
            writes[ROOT / 'unity' / path.relative_to(project)] = path
    for relative in ('Assets/Game/Resources/Map10.meta', 'Assets/Game/Resources/Map10/UI.meta'):
        writes[ROOT / 'unity' / relative] = project / relative
    for sprite in data['sprites']:
        relative = sprite['unityAssetPath']
        if sha(project / relative) != sprite['sha256'] or sha(ROOT / 'unity' / relative) != sprite['sha256']:
            raise ValueError('Imported sprite pixels differ from the original conversion: ' + relative)
        writes[ROOT / 'unity' / (relative + '.meta')] = project / (relative + '.meta')
    common = data['commonSpriteAsset']
    relative = common['texturePath']
    if sha(project / relative) != common['textureSha256'] or sha(ROOT / 'unity' / relative) != common['textureSha256']:
        raise ValueError('Imported TMP sprite atlas differs from its original conversion')
    writes[ROOT / 'unity' / (relative + '.meta')] = project / (relative + '.meta')
    editor = ROOT / 'unity/Assets/Game/Editor'
    for path in editor.glob('OfficialMap11UiTools*.cs'):
        if sha(path) != sha(project / 'Assets/Editor/Map10NativeUiImport' / path.name):
            raise ValueError('Native importer code changed after the verified run: ' + path.name)
    receipt = ROOT / 'assets/reference/official-map/current-map10-native-ui-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    known = {row['path']: row['sha256'] for row in previous.get('outputs', [])}
    for target, original in writes.items():
        if target.exists() and target.read_bytes() != original.read_bytes():
            if known.get(target.relative_to(ROOT).as_posix()) != sha(target):
                raise ValueError('Review an existing native UI output before replacement: ' + str(target))
    for target, original in writes.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != original.read_bytes():
            shutil.copy2(original, target)
    inputs = [source, source.with_name('native-source-manifest.json'),
              ROOT / 'unity/Assets/Official/World/Map/10/Source/ui-prefabs.json',
              ROOT / 'unity/Assets/Official/World/Map/10/Source/ui-prefabs-source-manifest.json',
              ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json',
              Path(__file__).resolve(), ROOT / 'scripts/prepare_current_map10_ui.py',
              ROOT / 'scripts/prepare_unity_map11_ui.py', ROOT / 'scripts/map11_support_ui.py',
              ROOT / 'scripts/map11_minimap_ui.py', ROOT / 'scripts/map11_tmp_sprites.py',
              *editor.glob('OfficialMap11UiTools*.cs')]
    outputs = set(writes)
    outputs.update(ROOT / 'unity' / sprite['unityAssetPath'] for sprite in data['sprites'])
    outputs.add(ROOT / 'unity' / common['texturePath'])
    proof = dict(manifest=data['manifest'], mapClassId=10,
        inputs={path.relative_to(ROOT).as_posix(): sha(path) for path in inputs},
        outputs=[dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path)) for path in sorted(outputs)],
        scope='Current original hierarchy, graphics, component bindings and native Windows prefab import. Complete live HUD services, story windows and full island gameplay require runtime verification.')
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed current island native UI:', len(data['panels']), 'panels;', len(outputs), 'output files')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--status', type=Path, required=True)
    args = parser.parse_args()
    install(args.workspace, args.status)
