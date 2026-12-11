"""Restore the already-used serialization notice from its publisher package."""
import argparse
import json
from pathlib import Path
import urllib.request
import zipfile

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource


RECEIPT = 'assets/reference/official-map/current-serialization-license-source-manifest.json'
TARGET = ('unity/Assets/Official/World/Map/14/SharedSerialization/Resources/'
          'Map14/SharedSerialization/MessagePack-LICENSE.txt')


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == TARGET and r['kind'] == 'obsolete_payload']
    assert not (ROOT / TARGET).exists() and not (ROOT / (TARGET + '.meta')).exists()
    scope = json.loads(historical(removal['head'],
        'assets/reference/official-map/map14-shared-serialization-source-manifest.json'))
    package = scope['package']
    cached = work / 'messagepack.nupkg'
    if not cached.exists():
        with urllib.request.urlopen(package['url'], timeout=45) as response:
            cached.write_bytes(response.read())
    assert sha(cached.read_bytes()) == package['sha256']
    with zipfile.ZipFile(cached) as archive:
        payload = archive.read('LICENSE')
    previous = historical(removal['head'], TARGET)
    if sha(previous) != row['sha256']:
        previous = previous.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(previous) == row['sha256']
    assert payload.replace(b'\r\n', b'\n') == previous.replace(b'\r\n', b'\n')
    meta = clean_yaml(historical(removal['head'], TARGET + '.meta'))
    output = dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta),
        publisher=dict(url=package['url'], package_sha256=package['sha256'], entry='LICENSE'),
        format='Same complete copyright text and TextAsset importer; preserve publisher line endings')
    staged = {TARGET: payload, TARGET + '.meta': meta, RECEIPT: encode(dict(
        manifest=source.version, apk_sha256=source.apk_sha256, outputs=[output],
        operation='Restore only the existing serialization dependency notice from its authenticated publisher package; retain its existing resource identity and GUID'))}
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(
        inputs={cached.relative_to(ROOT).as_posix(): sha(cached.read_bytes())},
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged existing serialization notice from publisher package')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
