"""Stage the delegate-detail runtime probe in an owned currency-window project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource
from npc_travel_language import language
from prepare_home_currency_windows_validation import stage_fixture


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(work, project):
    work, project = work.resolve(), project.resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or not project.is_relative_to(work):
        raise ValueError('Use an owned isolated validation project')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if Path(marker['repository']).resolve() != ROOT or marker['format'] != 1:
        raise ValueError('Unexpected validation workspace owner')
    for name in ('home-delegate-task-detail-runtime', 'home-delegate-task-detail-native', 'home-delegate-task-row-assets', 'home-delegate-task-item-assets', 'home-task-item-runtime'):
        receipt = json.loads((ROOT / f'assets/reference/{name}-source-manifest.json').read_text('utf8'))
        for relative, expected in {**receipt['outputs'], **receipt.get('runtime_outputs', {})}.items():
            target = project / Path(relative).relative_to('unity')
            if sha(target) != expected:
                raise ValueError('Copy verified native detail inputs before staging: ' + relative)
    # Reuse the shared popup fixture in a separate namespace/assembly. Other
    # task-row/rule probes can remain staged and keep their independent hooks.
    staging = work / 'delegate-detail-fixture-source'
    (staging / 'Assets').mkdir(parents=True, exist_ok=True)
    stage_fixture(work, staging)
    shared = staging / 'Assets/HomeCurrencyWindowsNativeValidation'
    folder = project / 'Assets/HomeDelegateTaskDetailRuntimeValidation'
    folder.mkdir(parents=True, exist_ok=True)
    namespace = 'namespace Zjcs.Validation.HomeDelegateTaskDetail\n{\n'
    common = (shared / 'HomeCurrencyWindowsNativeValidation.cs').read_text('utf8')
    common = common.replace('"Zjcs.HomeCurrencyWindowsNativeValidation"', '"Zjcs.HomeDelegateTaskDetail.SharedFixture"')
    common = common.replace('Assets/HomeCurrencyWindowsNativeValidation/', 'Assets/HomeDelegateTaskDetailRuntimeValidation/')
    # This fixture borrows a currency registered by the task window. Match the
    # production OfflineHomeCurrencyTopBarHost's owning catalog, rather than the
    # base currency probe's default resource catalog.
    icon_lookup = 'Zjcs.Official.HomeHudUI.OfficialHomeTopBarAssetCatalog.LoadDefault().Icon(id)'
    if common.count(icon_lookup) != 1:
        raise ValueError('The shared native currency fixture icon boundary changed')
    common = common.replace(icon_lookup, 'topBarAssets.Icon(id)')
    for before, after in (
        ('Config=>assets.iconConfig;', 'Config=>delegateItemAssets?delegateItemAssets.IconConfig:assets.iconConfig;'),
        ('new IconInfo(assets.ItemRow(id));public object Compact', '(delegateItemAssets?delegateItemAssets.Item(id):legacyTaskItemData!=null?new IconInfo(legacyTaskItemData.CopyItemRow(id)):new IconInfo(assets.ItemRow(id)));public object Compact'),
        ('throw new InvalidOperationException("Unexpected frame sound branch");', 'CheckEmptyPieceSoundSwitch(value,emitter);'),
        ('Require(count==0,"original details initial count");', 'Require(count==(delegateItemAssets?delegateExpectedRequiredCount:0),"original details initial count");')):
        if common.count(before) != 1: raise ValueError('Shared native item context changed: ' + before)
        common = common.replace(before, after)
    start = common.index('[InitializeOnLoad]')
    (folder / 'HomeCurrencyWindowsNativeValidation.cs').write_text(common[:start] + namespace + common[start:] + '\n}\n', 'utf8', newline='\n')
    shutil.copyfile(shared / 'fixture.json', folder / 'fixture.json')
    task_receipt = json.loads((ROOT / 'assets/reference/home-task-window-native-source-manifest.json').read_text('utf8'))
    (folder / 'task-window-fixture.json').write_text(json.dumps(dict(audio=task_receipt['audio']), ensure_ascii=False, indent=2) + '\n', 'utf8')
    source = ROOT / 'scripts/fixtures/home_delegate_task_detail_runtime_validation.cs'
    detail = source.read_text('utf8')
    start = detail.index('// These controlled')
    (folder / 'HomeDelegateTaskDetailRuntimeValidation.cs').write_text(detail[:start] + namespace + detail[start:] + '\n}\n', 'utf8', newline='\n')
    profile = (ROOT / 'scripts/fixtures/home_delegate_task_detail_profile_validation.cs').read_text('utf8')
    start = profile.index('// Actual persisted')
    (folder / 'HomeDelegateTaskDetailProfileValidation.cs').write_text(profile[:start] + namespace + profile[start:] + '\n}\n', 'utf8', newline='\n')
    panel = (ROOT / 'scripts/fixtures/home_task_window_runtime_validation.cs').read_text('utf8')
    start = panel.index('// Controlled empty records')
    (folder / 'HomeTaskWindowRuntimeValidation.cs').write_text(panel[:start] + namespace + panel[start:] + '\n}\n', 'utf8', newline='\n')
    rows = (ROOT / 'scripts/fixtures/home_delegate_task_rows_profile_validation.cs').read_text('utf8')
    start = rows.index('// Saved monster instances')
    (folder / 'HomeDelegateTaskRowsProfileValidation.cs').write_text(rows[:start] + namespace + rows[start:] + '\n}\n', 'utf8', newline='\n')
    items = (ROOT / 'scripts/fixtures/home_delegate_task_items_validation.cs').read_text('utf8')
    start = items.index('// Native item resources')
    (folder / 'HomeDelegateTaskItemsValidation.cs').write_text(items[:start] + namespace + items[start:] + '\n}\n', 'utf8', newline='\n')
    path = folder / 'HomeCurrencyWindowsNativeValidation.asmdef'
    assembly = json.loads((shared / path.name).read_text('utf8'))
    assembly['name'] = 'Zjcs.Validation.HomeDelegateTaskDetailRuntime'
    assembly['references'] += ['Zjcs.Official.HomeTaskUI', 'Zjcs.Official.HomeDelegateTaskDetailUI',
        'Zjcs.Offline.HomeTaskWindowUI', 'Zjcs.Offline.HomeTaskUI', 'Zjcs.Official.PartnersUI',
        'Zjcs.Official.PartnerGiftControllerUI', 'Zjcs.Official.PartnerGiftUI', 'Zjcs.Official.PartnerRosterUI',
        'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.HomeTaskCostUI',
        'Zjcs.Official.HomeTaskActivityUI', 'Zjcs.Official.HomeTaskHonorUI',
        'Zjcs.Official.Partners',
        'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    assembly['references'] = list(dict.fromkeys(assembly['references']))
    path.write_text(json.dumps(assembly, indent=2) + '\n', 'utf8', newline='\n')
    data_path = ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-data.json'
    data = json.loads(data_path.read_text('utf8'))
    task = next(row for row in data['tasks'] if row['ClassId'] == 24397)
    keys = {'task_24397_desc', 'task_24397_progress', 'item_43072_name'}
    texts, provenance = language(keys, OfficialSource())
    if keys - texts.keys():
        raise ValueError('Original task description/progress/item language is absent')
    fixture = dict(manifest=data['manifest'], task=task, texts=texts, language=provenance,
        inputs={source.relative_to(ROOT).as_posix(): sha(source), data_path.relative_to(ROOT).as_posix(): sha(data_path)},
        scope='Controlled native UI states and callbacks only; no task/reward/profile transactions.')
    (work / 'delegate-detail-fixture.json').write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('HOME_DELEGATE_TASK_DETAIL_RUNTIME_FIXTURE_STAGED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    stage(args.source_work, args.project)
