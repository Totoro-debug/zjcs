"""Stage current replacements for selected installed standalone status effect graphs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from battle_native_script_bindings import shared_bindings
from official_source import ROOT, OfficialSource
from prepare_battle_status_orbit_assets import build
from finalize_current_grid_entity_assets import finalize
from current_native_apk import CurrentNativeApk


PROFILES = {'status-orbits': ('status-orbit', 'StatusOrbits', 'StatusOrbit_'), 'status-frozen': ('status-frozen', 'StatusFrozen', 'StatusFrozen_'), 'status-materials': ('status-material', 'StatusMaterials', 'StatusMaterial_'), 'status-spine-followers': ('spine-follower', 'StatusSpineFollowers', 'StatusSpineFollower_'), 'status-animations': ('status-pause', 'StatusAnimations', 'StatusAnimation_')}
PROFILES.update({'pet-transfer-graphs': ('pet-transfers', 'PetTransfers', 'PetTransfer_'),
    'pet-follower-graphs': ('pet-followers', 'PetFollowers', 'PetFollower_')})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work, key):
    history_name, family, shader_prefix = PROFILES[key]
    history_suffix = '-source-manifest.json' if key.startswith('pet-') else '-assets-source-manifest.json'
    HISTORY = 'assets/reference/battle-animation/' + history_name + history_suffix
    DESTINATION = 'unity/Assets/Official/Combat/' + family + '/Resources/Combat/' + family
    CATALOG = 'unity/Assets/Game/Resources/Combat/' + key + '.json'
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    stage = work / 'staged'
    source = OfficialSource()
    history = json.loads((ROOT / HISTORY).read_bytes())
    catalog = json.loads((ROOT / CATALOG).read_bytes())
    inputs = {HISTORY: sha(ROOT / HISTORY), CATALOG: sha(ROOT / CATALOG)}
    for path in (ROOT / DESTINATION).rglob('*'):
        if path.is_file():
            inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    shutil.copytree(ROOT / DESTINATION, stage / DESTINATION, dirs_exist_ok=True)
    (stage / CATALOG).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CATALOG, stage / CATALOG)

    def metadata(path, folder=False):
        logical = ROOT / path.relative_to(stage)
        previous = Path(str(logical) + '.meta')
        target = Path(str(path) + '.meta')
        target.parent.mkdir(parents=True, exist_ok=True)
        if previous.exists():
            inputs[previous.relative_to(ROOT).as_posix()] = sha(previous)
            shutil.copy2(previous, target)
        else:
            identity = uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            if folder:
                importer = 'folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
            elif path.suffix in ('.asset', '.mat'):
                root = re.search(rb'(?m)^--- !u!\d+ &(-?\d+)\r?$', path.read_bytes())
                assert root is not None, 'Native asset metadata requires an actual serialized root'
                importer = ('NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '
                    + root[1].decode() + '\n')
            else:
                raise ValueError('New graph dependency needs an explicit importer: ' + str(logical))
            target.write_text('fileFormatVersion: 2\nguid: ' + identity + '\n' + importer
                + '  userData:\n  assetBundleName:\n  assetBundleVariant:\n', encoding='utf-8')

    bindings = shared_bindings()
    scripts = {key: dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for key, (folder, name) in bindings['MAPPED'].items()}
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({key: dict(runtime=row['runtime']) for key, row in bindings[category].items()})
    scripts.update({row['file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    roots = {row['id']: row['resource'].removeprefix('Combat/' + family + '/') + '.prefab' for row in catalog['graphs']}
    export = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets'
    for name in roots.values():
        assert (ROOT / DESTINATION / name).is_file()
        assert 'm_Script: {fileID: 401787210,' not in (export / name).read_text(encoding='utf-8-sig'), 'Managed views need their reviewed schema adapter'
    original_bindings = {}
    unlabelled = [key for key, name in roots.items() if not re.search(r'(?m)^  assetBundleName: [^\s\r\n]+',
        Path(str(export / name) + '.meta').read_text(encoding='utf-8-sig'))]
    if unlabelled:
        previous_roots = {row['id']: row for row in history['originals']}
        with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
            for root_key in unlabelled:
                # The historical bundle is only a locator. Authenticate the real
                # current object and its bytes; never reuse a historical hash.
                bundle = previous_roots[root_key]['source']['bundle']
                obj, = [obj for obj in apk.objects(bundle) if obj.type.name == 'GameObject'
                    and obj.read().m_Name == Path(roots[root_key]).stem]
                original_bindings[root_key] = dict(source=apk.provenance(obj),
                    object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG,
        RECEIPT=work / 'current-native-conversion.json', ROOTS={}, graph_roots=roots,
        graph_originals=original_bindings,
        MAPPED={}, native_script_bindings=scripts, family=family, shader_prefix=shader_prefix,
        generator=Path(__file__), native_manifest=source.version,
        native_cache=source.prepared_path / 'native-conversion', native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Replace only the selected already installed standalone status effect graphs and their actual dependencies. Preserve their complete native objects, references and runtime script bindings; keep runtime source migration separate.')
    raw = (ROOT / CATALOG).read_bytes()
    assert raw.count(catalog['manifest'].encode()) == 1
    (stage / CATALOG).write_bytes(raw.replace(catalog['manifest'].encode(), source.version.encode()))
    converted = json.loads((work / 'current-native-conversion.json').read_bytes())
    for row in converted['outputs']:
        if row['path'] == (stage / CATALOG).relative_to(ROOT).as_posix():
            row['sha256'] = sha(stage / CATALOG)
    (work / 'current-native-conversion.json').write_text(json.dumps(converted, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    finalize(work, destination=DESTINATION, catalog=CATALOG, family=key)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--family', choices=PROFILES, required=True)
    args = parser.parse_args()
    prepare(args.work, args.family)
