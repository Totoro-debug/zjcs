"""Stage the original cooking detail window into an owned validation project."""
from official_source import current_version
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


def prepare(project, output, asset_head='HEAD', formula=False):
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
    if formula:
        roots.update('unity/Assets/Game/Resources/' + p for p in (
            'Treasure/NativeDetail/OfflineTreasureDetailAssets.asset', 'Treasure/treasure-rules.json',
            'Home/IncomeItemDetailImages.asset', 'ItemMerge/item-merge-rules.json',
            'Home/OfficialCurrentHomeRuleAssetCatalog.asset', 'Partners/OfficialPartnerAssetCatalog.asset'))
        roots.add('unity/Assets/Official/Shared/SystemMessages/Resources/UI/SystemMessages/SystemMsgPanel.prefab')
        award = json.loads((ROOT / 'assets/reference/home-award-panel-current-source-manifest.json').read_bytes())
        roots.update(p for p in award['installed_outputs'] if not p.endswith('.meta'))
        roots.add('unity/Assets/Game/Resources/Home/OfficialHomeAwardQueueAssetCatalog.asset')
        roots.add('unity/Assets/Official/Home/UI/FastHangUp/home-fast-hangup-rules.json')
    outputs = stage(work, asset_head, roots)
    stage_fixture(ROOT / 'assets/reference', project)
    folder = project / 'Assets/HomeCurrencyWindowsNativeValidation'
    fixture = ROOT / 'scripts/fixtures/cooking_detail_native_validation.cs'
    shutil.copy2(fixture, folder / 'CookingDetailNativeValidation.cs')
    formula_fixture = ROOT / 'scripts/fixtures/cooking_formula_native_validation.cs'
    shutil.copy2(formula_fixture, folder / 'CookingFormulaNativeValidation.cs')
    award_fixture = ROOT / 'scripts/fixtures/cooking_award_native_services.cs'
    shutil.copy2(award_fixture, folder / 'CookingAwardNativeServices.cs')
    shared_award_sources = []
    for name in ('OfflineHomeAwardPanel', 'OfflineHomeAwardPanelServices', 'OfflineHomeNativeLanguage', 'OfflineCookingAwardPresenter'):
        source = ROOT / ('unity/Assets/Game/Runtime/Presentation/Home/' + name + '.cs')
        shared_award_sources.append(source)
        shutil.copy2(source, folder / source.name)
    audio = {}
    for name in ('cooking-native-assets', 'cooking-detail-native'):
        native = json.loads((ROOT / ('assets/reference/' + name + '-source-manifest.json')).read_bytes())
        for row in native['audio'].values():
            row = dict(row, pointer=dict(row['pointer']))
            row['pointer']['guid'] = native.get('asset_guid_redirects', {}).get(row['pointer']['guid'], row['pointer']['guid'])
            audio[str(row['event']['id'])] = row
    (folder / 'cooking-audio.json').write_text(json.dumps(audio, ensure_ascii=False, indent=2) + '\n', 'utf8')
    palette_path = ROOT / 'assets/reference/pet-item-detail-native-source-manifest.json'
    palette = json.loads(palette_path.read_bytes())
    if palette['manifest'] != current_version():
        raise ValueError('Reuse the current original common detail palette')
    (folder / 'cooking-palette.json').write_text(json.dumps(dict(
        Red=palette['dynamic_sources']['GlobalColors']['fields']['Red'])) + '\n', 'utf8')
    data_path = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-formula-sources-current.json'
    for suffix in ('', '.meta'):
        source = Path(str(data_path) + suffix)
        shutil.copy2(source, project / source.relative_to(ROOT / 'unity'))
    property_data = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-property-ui-current.json'
    for data in (property_data, property_data.with_name('cooking-detail-current.json')):
        for suffix in ('', '.meta'):
            source = Path(str(data) + suffix)
            shutil.copy2(source, project / source.relative_to(ROOT / 'unity'))
    asm = folder / 'HomeCurrencyWindowsNativeValidation.asmdef'
    definition = json.loads(asm.read_bytes())
    definition['references'] += ['Zjcs.Offline.CookingUI', 'Zjcs.Offline.Cooking', 'Zjcs.Official.Cooking',
        'Zjcs.Official.CookingDetailUI', 'Zjcs.Official.ItemDetailUI', 'Zjcs.Official.CookingUI',
        'Zjcs.Offline.ItemMergeUI', 'Zjcs.Offline.TreasureUI', 'Zjcs.Official.TreasureCultivation', 'Zjcs.Official.SystemMessages',
        'Zjcs.Official.HomeAwardUI', 'Zjcs.Official.HomeCartWindowsUI', 'Zjcs.Official.World.Map13MiniMap',
        'Zjcs.Official.World.NativeMap13Labels', 'Zjcs.Official.World.MainlineMiniMapHud', 'Zjcs.Official.HomeFurniture']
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
        for path in (*shared_award_sources, award_fixture, fixture, formula_fixture, Path(__file__), ROOT / 'scripts/fixtures/home_currency_windows_native_validation.cs', data_path, Path(str(data_path) + '.meta'), palette_path,
            property_data, Path(str(property_data) + '.meta'), property_data.with_name('cooking-detail-current.json'))}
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
    parser.add_argument('--formula', action='store_true')
    args = parser.parse_args()
    prepare(args.project, args.output, args.asset_head, args.formula)
