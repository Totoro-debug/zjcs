"""Install the verified original task window and its dynamic resource addresses."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from official_source import OfficialSource, ROOT
from prepare_partner_card_native import guid, sha
from prepare_partner_input_dialog import metadata
from prepare_current_partner_native import documents

DEST = ROOT / 'unity/Assets/Official/Home/UI/TaskWindow'
RECEIPT = ROOT / 'assets/reference/home-task-window-native-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskWindowAssets.cs'
IMAGES = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
SCOPE = 'zjcs:home-task-window'


def asset_header(script, name):
    return dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name=name, m_EditorClassIdentifier='')


def recover_owned_partial_references(work, record, folder, outputs):
    """Permit only proven GUID rewrites in this attempt's untracked controller copies."""
    redirects = {}
    for original, row in record['objects'].items():
        if row.get('type') != 'AnimationClip' or not row.get('native_path'):
            continue
        source_guid = guid(Path(str(ROOT / row['native_path']) + '.meta'))
        candidates = [hashlib.md5(('zjcs:partner-current:' + source_guid).encode()).hexdigest(),
            hashlib.md5(('zjcs:partner-input-root-animation:' + original).encode()).hexdigest()]
        for old in candidates:
            if hashlib.md5((SCOPE + ':animation:' + old).encode()).hexdigest() == row['guid']:
                redirects[old] = row['guid']

    def rewrite(value):
        if isinstance(value, dict):
            if value.get('fileID') and value.get('guid') in redirects:
                return dict(value, guid=redirects[value['guid']])
            return {key: rewrite(child) for key, child in value.items()}
        if isinstance(value, list):
            return [rewrite(child) for child in value]
        return value

    previous = {}
    for relative in outputs:
        if not relative.endswith('.controller'):
            continue
        target = DEST / relative
        if not target.is_file() or target.read_bytes() == (folder / relative).read_bytes():
            continue
        if not target.resolve().is_relative_to(DEST.resolve()):
            raise ValueError('Partial controller escapes this module')
        if subprocess.check_output(['git', 'ls-files', '--', target.relative_to(ROOT).as_posix()], cwd=ROOT):
            continue  # Existing committed modules use their exact prior receipt.
        if rewrite(documents(target.read_text('utf8'))) != documents((folder / relative).read_text('utf8')):
            raise ValueError('Preserve partial task controller with changes beyond verified animation GUIDs: ' + relative)
        for path in (target, Path(str(target) + '.meta')):
            raw = path.read_bytes()
            snapshot = work / 'partial-install-snapshot' / path.relative_to(DEST)
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            snapshot.write_bytes(raw)
            if snapshot.read_bytes() != raw or path.read_bytes() != raw:
                raise ValueError('Partial task controller snapshot changed')
            previous[path.relative_to(ROOT).as_posix()] = sha(raw)
    return previous


def install(work):
    source = OfficialSource()
    record = json.loads((work / 'home-task-window-native-source-manifest.json').read_text('utf8'))
    if record['manifest'] != source.version:
        raise ValueError('Task window selected source changed')
    for name, expected in record['inputs'].items():
        if isinstance(expected, str) and sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Task window binding input changed before install: ' + name)
    if sha((ROOT / 'scripts/prepare_home_task_window_native.py').read_bytes()) != record['inputs']['scripts/prepare_home_task_window_native.py']:
        raise ValueError('Task native generator changed after binding')
    folder = work / 'assets'
    resources = record['runtime_resources']
    entries = []
    for asset_guid, row in resources['sprites'].items():
        asset = row['manifest_asset']
        entries.append(dict(Path=asset['address'] or asset['path'], AssetGuid=asset_guid, Asset=row['pointer']))
    for row in list(resources['prefabs'].values()) + resources['materials']:
        asset = row['asset']
        entries.append(dict(Path=asset['address'] or asset['path'], AssetGuid=asset['guid'], Asset=row['pointer']))
    if len({row['Path'] for row in entries}) != len(entries) or len({row['AssetGuid'] for row in entries}) != len(entries):
        raise ValueError('Task dynamic resource addresses collide')
    metadata(CATALOG)
    resource_guid = hashlib.md5((SCOPE + ':resource-catalog').encode()).hexdigest()
    fields = asset_header(IMAGES, 'OfflineHomeTaskWindowResources')
    fields['Entries'] = entries
    root_fields = asset_header(CATALOG, 'OfflineHomeTaskWindowAssets')
    root_fields.update(Prefab=record['root'], Texts=dict(fileID=4900000,
        guid=hashlib.md5((SCOPE + ':texts').encode()).hexdigest(), type=3),
        Resources=dict(fileID=11400000, guid=resource_guid, type=2),
        DelegateCostItemId=resources['delegate_currency']['item']['ClassId'],
        DelegateCostIcon=resources['delegate_currency']['pointer'])
    catalog_folder = work / 'catalogs'
    catalogs = write_staged_assets([
        (Path('OfflineHomeTaskWindowResources.asset'), resource_guid, {11400000: dict(MonoBehaviour=fields)}),
        (Path('OfflineHomeTaskWindowAssets.asset'), hashlib.md5((SCOPE + ':catalog').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=root_fields)})], catalog_folder)
    # Verify the complete combined graph before mutating any repository asset.
    combined = dict(record['outputs'])
    for name in catalogs:
        relative = 'Resources/Home/' + name
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((catalog_folder / name).read_bytes())
        combined[relative] = catalogs[name]
    scripts = dict(record['script_bindings'])
    for name, script in (('OfflineHomeTaskWindowAssets', CATALOG), ('OfflineProfessionImageCatalog', IMAGES)):
        scripts[name] = dict(path=script.relative_to(ROOT).as_posix(),
            pointer=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
            sha256=sha(script.read_bytes()), meta_sha256=sha(Path(str(script) + '.meta').read_bytes()))
    closure = verify_staged_asset_references(folder, combined, scripts)
    prior = json.loads(RECEIPT.read_text('utf8')) if RECEIPT.exists() else {}
    previous = dict(prior.get('outputs', {}))
    previous.update(recover_owned_partial_references(work, record, folder, combined))
    installed = install_staged_assets(work, folder, combined, DEST, 'home-task-window-native',
        previous_outputs=previous)
    record.update(outputs=installed, staged_outputs=record['outputs'], script_bindings=scripts,
        reference_closure=closure, runtime_host_bound=False)
    for path in (Path(__file__), CATALOG, Path(str(CATALOG) + '.meta'), IMAGES, Path(str(IMAGES) + '.meta')):
        record['inputs'][path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_TASK_WINDOW_NATIVE_INSTALLED', closure, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    install(args.work.resolve())
