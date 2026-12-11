"""Reinstall only existing publisher runtime TextAssets from authenticated packages."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zipfile

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from refresh_current_dungeon_source_assemblies import managed_format


RECEIPT = 'assets/reference/official-map/current-publisher-runtime-bytes-source-manifest.json'
LICENSES = 'assets/reference/official-map/current-shared-license-texts-source-manifest.json'


def stage(work, removal_path, package_cache):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert package_cache.is_relative_to((ROOT / 'output/validation').resolve())
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    license_raw = (ROOT / LICENSES).read_bytes()
    licenses = json.loads(license_raw)
    assert licenses['manifest'] == source.version and licenses['apk_sha256'] == source.apk_sha256
    packages = {}
    for row in licenses['outputs']:
        origin = row['publisher']
        filename = Path(row['path']).name
        name = filename.split('-license', 1)[0] if '-license' in filename else 'LiteDB'
        packages[name.lower()] = origin
    inputs, staged, outputs = {LICENSES: sha(license_raw)}, {}, []
    targets = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload' and r['path'].endswith('.bytes')
        and ('/SharedRuntime/' in r['path'] or r['path'].endswith('/EntityLoading/LiteDB.bytes'))
        and Path(r['path']).stem.lower() in packages and not (ROOT / r['path']).exists()]
    for row in targets:
        path, name = row['path'], Path(row['path']).stem
        assert not (ROOT / (path + '.meta')).exists()
        old = historical(removal['head'], path)
        assert sha(old) == row['sha256']
        origin = packages[name.lower()]
        package_path = package_cache / (name.lower() + '.' + origin['package_version'] + '.nupkg')
        package_raw = package_path.read_bytes()
        assert base64.b64encode(hashlib.sha512(package_raw).digest()).decode() == origin['package_sha512']
        assert sha(package_raw) == origin['package_sha256']
        inputs[package_path.relative_to(ROOT).as_posix()] = sha(package_raw)
        archive = zipfile.ZipFile(package_path)
        # The already-installed framework build is part of the selected scope;
        # never install another framework DLL merely because its name matches.
        entry, = [entry for entry in archive.namelist() if entry.startswith('lib/') and entry.endswith('/' + name + '.dll')
            and sha(archive.read(entry)) == row['sha256']]
        payload = archive.read(entry)
        envelope = managed_format(payload)
        assert envelope == managed_format(old)
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        assert 'TextScriptImporter:' in meta.decode()
        staged[path], staged[path + '.meta'] = payload, meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), publisher=dict(
            url=origin['url'], package_version=origin['package_version'], package_sha512=origin['package_sha512'],
            package_sha256=sha(package_raw), entry=entry), managed_format=envelope,
            format='Same complete publisher managed image and existing TextAsset importer; direct replacement'))
    assert len(outputs) == 20
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Reinstall only twenty existing publisher compatibility DLL TextAssets from complete hash-authenticated publisher packages. Preserve the exact installed framework build, PE/CLI format, GUID and import mode. These portable libraries are local runtime dependencies; adapted game assemblies and loading catalogs are separate resources'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(libraries=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--package-cache', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.package_cache.resolve())
    else:
        install(args.work.resolve())
