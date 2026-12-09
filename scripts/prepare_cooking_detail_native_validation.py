"""Stage the original cooking detail window into an owned validation project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from prepare_home_currency_windows_validation import stage_fixture
from stage_committed_asset_closure import stage
from validation_assemblies import stage_runtime_modules


def prepare(project, output, asset_head='HEAD'):
    project, output = Path(project).resolve(), Path(output).resolve()
    work = project.parent
    if project.name != 'world-unity' or work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned world-unity validation project')
    if output.parent != ROOT / 'output/validation' or not (output / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned cooking detail result directory')
    proof = json.loads((ROOT / 'assets/reference/home-currency-windows-native-source-manifest.json').read_bytes())
    roots = {p for p in proof['installed_output_sha256'] if not p.endswith('.meta')}
    roots.update(p for p in proof['catalog_outputs'] if not p.endswith('.meta'))
    roots.update('unity/Assets/Game/Resources/' + p for p in (
        'Home/OfflineHomeHudAssets.asset', 'Home/OfficialHomeTopBarAssetCatalog.asset',
        'Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
        'Partners/OfficialPartnerConfirmAssetCatalog.asset', 'Cooking/Native/OfflineCookingAssets.asset',
        'Cooking/NativeDetail/OfflineCookingDetailAssets.asset'))
    outputs = stage(work, asset_head, roots)
    stage_fixture(ROOT / 'assets/reference', project)
    folder = project / 'Assets/HomeCurrencyWindowsNativeValidation'
    fixture = ROOT / 'scripts/fixtures/cooking_detail_native_validation.cs'
    shutil.copy2(fixture, folder / 'CookingDetailNativeValidation.cs')
    asm = folder / 'HomeCurrencyWindowsNativeValidation.asmdef'
    definition = json.loads(asm.read_bytes())
    definition['references'] += ['Zjcs.Offline.CookingUI', 'Zjcs.Offline.Cooking', 'Zjcs.Official.Cooking',
        'Zjcs.Official.CookingDetailUI', 'Zjcs.Official.ItemDetailUI', 'Zjcs.Official.CookingUI',
        'Zjcs.Offline.ItemMergeUI']
    asm.write_text(json.dumps(definition, indent=2) + '\n', 'utf8')
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    required = set(definition['references'])
    # Serialized components need their containing assembly as well as its deps.
    for path in project.glob('Assets/Game/Runtime/**/*.cs'):
        source = runtime / path.relative_to(project / 'Assets/Game/Runtime')
        parent = source.parent
        while parent.is_relative_to(runtime):
            definitions = list(parent.glob('*.asmdef'))
            if definitions:
                required.add(json.loads(definitions[0].read_bytes())['name'])
                break
            parent = parent.parent
    selected = stage_runtime_modules(project, runtime, required)
    tracked = {str(path.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (fixture, Path(__file__), ROOT / 'scripts/fixtures/home_currency_windows_native_validation.cs')}
    for path in project.glob('Assets/Game/Runtime/**/*.cs'):
        source = runtime / path.relative_to(project / 'Assets/Game/Runtime')
        if source.is_file():
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError('Runtime staging differs: ' + str(path))
            tracked[source.relative_to(ROOT).as_posix()] = digest
    (output / 'staged-source.json').write_text(json.dumps(dict(
        head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
        asset_head=subprocess.check_output(['git', 'rev-parse', asset_head], cwd=ROOT).decode().strip(),
        assets=outputs, runtime=tracked, assemblies=sorted(selected)), indent=2) + '\n', 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--asset-head', default='HEAD')
    args = parser.parse_args()
    prepare(args.project, args.output, args.asset_head)
