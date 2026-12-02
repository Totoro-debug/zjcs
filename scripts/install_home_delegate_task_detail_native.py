"""Install the original delegate-detail closure using the shared task-window catalog."""
import argparse
import hashlib
import json
from pathlib import Path

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from install_home_task_window_native import asset_header
from official_source import OfficialSource, ROOT
from prepare_partner_card_native import guid, sha

SCOPE = 'zjcs:home-delegate-task-detail'
DEST = ROOT / 'unity/Assets/Official/Home/UI/DelegateTaskDetail'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-detail-native-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskWindowAssets.cs'
IMAGES = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'


def install(work, recheck_installed=False):
    record = json.loads((work / RECEIPT.name).read_text('utf8'))
    if record['manifest'] != OfficialSource().version:
        raise ValueError('Delegate detail original source changed')
    for name, expected in record['inputs'].items():
        if isinstance(expected, str) and sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Delegate detail input changed: ' + name)
    resources, entries = record['runtime_resources'], []
    for asset_guid, row in resources['sprites'].items():
        asset = row['manifest_asset']
        entries.append(dict(Path=asset['address'] or asset['path'], AssetGuid=asset_guid, Asset=row['pointer']))
    for row in list(resources['prefabs'].values()) + resources['materials']:
        asset = row['asset']
        entries.append(dict(Path=asset['address'] or asset['path'], AssetGuid=asset['guid'], Asset=row['pointer']))
    if len({row['Path'] for row in entries}) != len(entries) or len({row['AssetGuid'] for row in entries}) != len(entries):
        raise ValueError('Original delegate-detail resource addresses collide')
    resource_guid = hashlib.md5((SCOPE + ':resource-catalog').encode()).hexdigest()
    fields = asset_header(IMAGES, 'OfflineHomeDelegateTaskDetailResources')
    fields['Entries'] = entries
    root_fields = asset_header(CATALOG, 'OfflineHomeDelegateTaskDetailAssets')
    root_fields.update(Prefab=record['root'], Texts=dict(fileID=4900000,
        guid=hashlib.md5((SCOPE + ':texts').encode()).hexdigest(), type=3),
        Resources=dict(fileID=11400000, guid=resource_guid, type=2),
        DelegateCostItemId=resources['delegate_currency']['item']['ClassId'],
        DelegateCostIcon=resources['delegate_currency']['pointer'])
    folder = work / 'assets'
    catalogs = write_staged_assets([
        (Path('OfflineHomeDelegateTaskDetailResources.asset'), resource_guid, {11400000: dict(MonoBehaviour=fields)}),
        (Path('OfflineHomeDelegateTaskDetailAssets.asset'), hashlib.md5((SCOPE + ':catalog').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=root_fields)})], work / 'catalogs')
    combined = dict(record['outputs'])
    for name, digest in catalogs.items():
        relative = 'Resources/Home/' + name
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((work / 'catalogs' / name).read_bytes())
        combined[relative] = digest
    scripts = record['script_bindings']
    for name, path in (('OfflineHomeTaskWindowAssets', CATALOG), ('OfflineProfessionImageCatalog', IMAGES)):
        scripts[name] = dict(path=path.relative_to(ROOT).as_posix(),
            pointer=dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3),
            sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))
    closure = verify_staged_asset_references(folder, combined, scripts)
    prior = json.loads(RECEIPT.read_text('utf8')) if RECEIPT.exists() else {}
    previous = prior.get('outputs', {})
    if recheck_installed:
        if not previous or prior['staged_outputs'] != record['outputs'] or prior['root'] != record['root']:
            raise ValueError('Native payload changed; run the complete installation')
        for name, expected in previous.items():
            if sha((ROOT / name).read_bytes()) != expected:
                raise ValueError('Preserve the changed installed native payload: ' + name)
        for name, expected in catalogs.items():
            target = DEST / 'Resources/Home' / name
            if previous.get(target.relative_to(ROOT).as_posix()) != expected:
                raise ValueError('Native catalog changed; run the complete installation: ' + name)
        installed = previous
    else:
        installed = install_staged_assets(work, folder, combined, DEST, 'home-delegate-task-detail-native', previous_outputs=previous)
    record.update(outputs=installed, staged_outputs=record['outputs'], script_bindings=scripts,
        reference_closure=closure, runtime_host_bound=False,
        resource_key='Home/OfflineHomeDelegateTaskDetailAssets')
    for path in (Path(__file__), ROOT / 'scripts/install_home_task_window_native.py',
                 CATALOG, Path(str(CATALOG) + '.meta'), IMAGES, Path(str(IMAGES) + '.meta')):
        record['inputs'][path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DELEGATE_TASK_DETAIL_NATIVE_INSTALLED', closure, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--recheck-installed', action='store_true',
        help='Refresh controller provenance only after proving every staged and installed native payload unchanged')
    args = parser.parse_args()
    install(args.work.resolve(), args.recheck_installed)
