"""Reinstall only previously shipped publisher notices from authenticated packages."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource


RECEIPT = 'assets/reference/official-map/current-shared-license-texts-source-manifest.json'


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    selected = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload' and r['path'].lower().endswith('.txt')
        and 'license' in Path(r['path']).name.lower() and not (ROOT / r['path']).exists()]
    packages = {}
    for name in ('map14-shared-ec-runtime', 'mainline-shared-logging', 'mainline-shared-client-dependencies'):
        doc = json.loads(historical(removal['head'], 'assets/reference/official-map/' + name + '-source-manifest.json'))
        for row in doc.get('packages', []):
            packages[row['name'].lower()] = row
    package_rows = {name: row for name, row in packages.items() if any(
        Path(r['path']).name.lower().startswith(name + '-license') for r in selected)}

    def download(item):
        name, row = item
        cached = work / 'publisher-packages' / (name + '.' + row['version'] + '.nupkg')
        cached.parent.mkdir(exist_ok=True)
        if not cached.exists():
            with urllib.request.urlopen(row['url'], timeout=45) as response:
                raw = response.read()
            cached.write_bytes(raw)
        raw = cached.read_bytes()
        assert base64.b64encode(hashlib.sha512(raw).digest()).decode() == row['package_sha512'], name
        archive = zipfile.ZipFile(io.BytesIO(raw))
        licenses = row.get('license_entries')
        if licenses is None:
            licenses = [row['license_entry']] if row.get('license_entry') else [p for p in archive.namelist() if 'license' in p.lower() and not p.endswith('/')]
        result = []
        for index, entry in enumerate(licenses):
            text = archive.read(entry)
            if row.get('license_sha256'):
                assert sha(text) == row['license_sha256']
            result.append(dict(index=index, raw=text, entry=entry))
        if not result:
            license_source = row['license_source']
            cached_license = work / 'publisher-packages' / (name + '-LICENSE.txt')
            if not cached_license.exists():
                with urllib.request.urlopen(license_source['url'], timeout=45) as response:
                    cached_license.write_bytes(response.read())
            text = cached_license.read_bytes()
            assert sha(text) == license_source['sha256']
            result.append(dict(index=None, raw=text, url=license_source['url']))
        print('Authenticated publisher notice:', row['name'], flush=True)
        return name, row, sha(raw), result

    with ThreadPoolExecutor(max_workers=4) as executor:
        downloaded = list(executor.map(download, package_rows.items()))
    staged, outputs = {}, []
    for old_row in selected:
        path = old_row['path']
        filename = Path(path).name.lower()
        candidates = []
        for name, package, package_sha, notices in downloaded:
            if not filename.startswith(name + '-license'):
                continue
            for notice in notices:
                suffix = filename.removeprefix(name + '-license').removesuffix('.txt')
                if suffix and suffix != '-' + str(notice['index']):
                    continue
                candidates.append((package, package_sha, notice))
        if not candidates:
            continue
        package, package_sha, notice = candidates[0]
        assert len(candidates) == 1, path
        payload = notice['raw']
        old = historical(removal['head'], path)
        assert sha(old) == old_row['sha256'] or sha(old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')) == old_row['sha256']
        assert old.decode('utf-8-sig').splitlines() == payload.decode('utf-8-sig').splitlines(), path
        assert not (ROOT / (path + '.meta')).exists()
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        staged[path], staged[path + '.meta'] = payload, meta
        origin = dict(url=package['url'], package_sha512=package['package_sha512'], package_sha256=package_sha,
            package_name=package.get('package', package['name']), package_version=package['version'])
        origin.update({k: v for k, v in notice.items() if k != 'raw'})
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), publisher=origin,
            format='Same publisher notice text, UTF-8 format and existing GUID; direct replacement'))
    assert outputs
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, outputs=outputs,
        operation='Reinstall only existing portable dependency publisher notices from complete hash-authenticated publisher packages and exact publisher source URLs. Notices belong to local compatibility libraries, not game asset version selectors. Preserve publisher wording and local resource identity; no DLL or unused notice is added'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs={}, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(notices=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
