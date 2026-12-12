"""Install an owned, verified native Home resource stage and its runtime routes."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import shutil

from home_native_assets import install_staged_assets, verify_staged_asset_references
from home_native_prefab_routes import install_prefab_routes
from native_spine_assets import sha
from official_apk import ROOT
from official_source import OfficialSource


def install_home_stage(work, *, staged_name, destination, receipt, prefix, generator):
    work = work.absolute()
    if work.parent != (ROOT / 'output/validation').resolve() or work.is_symlink() or work.is_junction():
        raise ValueError('Use an owned validation workspace')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if marker.get('format') != 1 or Path(marker.get('repository', '')).resolve() != ROOT:
        raise ValueError('Validation workspace belongs to another repository')
    staged = json.loads((work / staged_name).read_bytes())
    source = OfficialSource()
    if staged['manifest'] != source.version or source.version != current_version() or staged['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected original Home source')
    for relative, expected in staged['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('Native Home input changed after staging: ' + relative)
    previous = {}
    if receipt.exists():
        raw = receipt.read_bytes()
        if staged['previous_receipt'] is None or sha(raw) != staged['previous_receipt']['sha256']:
            raise ValueError('Native Home receipt changed after staging')
        previous = json.loads(raw)['outputs']
        for relative, expected in {**previous, receipt.relative_to(ROOT).as_posix(): sha(raw)}.items():
            path = ROOT / relative
            if sha(path.read_bytes()) != expected:
                raise ValueError('Preserve changed native Home output: ' + relative)
            backup = work / 'previous-assets' / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            if sha(backup.read_bytes()) != expected:
                raise ValueError('Native Home rollback copy failed: ' + relative)
    elif staged['previous_receipt'] is not None:
        raise ValueError('The previous native Home receipt is missing')
    folder = ROOT / staged['staged_folder']
    references = verify_staged_asset_references(folder, staged['outputs'], staged['native_scripts'])
    outputs = install_staged_assets(work, folder, staged['outputs'], destination, prefix, previous_outputs=previous)
    parent_meta = Path(str(destination.parent) + '.meta')
    if not parent_meta.exists():
        identity = hashlib.md5((prefix + ':folder:' + destination.parent.relative_to(ROOT).as_posix()).encode()).hexdigest()
        parent_meta.write_text('fileFormatVersion: 2\nguid: ' + identity + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[parent_meta.relative_to(ROOT).as_posix()] = sha(parent_meta.read_bytes())
    routes, route_outputs = install_prefab_routes(staged['prefabs'], previous_outputs=previous)
    result = {key: value for key, value in staged.items() if key not in ('staged_folder', 'previous_receipt', 'outputs')}
    result.update(outputs={**outputs, **route_outputs}, routes=routes, reference_check=references)
    for path in (generator, Path(__file__), ROOT / 'scripts/home_native_prefab_routes.py', ROOT / 'scripts/home_native_assets.py'):
        result['inputs'][path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Installed native Home resources:', len(routes), 'routes;', len(outputs), 'asset files', flush=True)
    return result
