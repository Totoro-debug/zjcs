"""Stage every installed native sound package from the selected official input."""
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from official_wwise_reader import inspect
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    folder = work / 'current-battle-sound-packages'
    folder.mkdir(exist_ok=True)
    source = OfficialSource()
    conversion = source.prepared_path / 'native-conversion'
    receipt_path = conversion / 'windows-wwise/source-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    if not receipt.get('completed') or receipt['manifest'] != source.version or receipt['apk_sha256'] != source.apk_sha256:
        raise ValueError('Complete the selected Windows Wwise conversion first')
    rows = {row['path']: row for row in receipt['packages']}
    inputs_path = conversion / 'source-manifest.json'
    inputs = {row['name']: row for row in json.loads(inputs_path.read_bytes())['inputs'] if 'name' in row}
    directory = ROOT / 'unity/Assets/Official/Combat/NativeSound/Packages'
    catalog_path = directory.parent / 'Resources/Combat/Wwise/catalog.json'
    catalog = json.loads(catalog_path.read_bytes())
    packages, outputs, events = [], [], {}
    registry_path = ROOT / 'assets/reference/battle-animation/current-sound-packages-source-manifest.json'
    registry = json.loads(registry_path.read_bytes())
    prior = {row['name']: row for row in registry['packages']}
    names = set()
    for entry in catalog['packages']:
        if entry['file'] != entry['bank'] + '.pck' or Path(entry['file']).name != entry['file']:
            raise ValueError('Preserve bound native bank names')
        key = ((entry.get('language') or '').lower() + '_' if entry.get('language') else '') + entry['file'].lower()
        if key in names:
            raise ValueError('Duplicate selected sound package')
        names.add(key)
        row = rows[key]
        raw = (conversion / 'windows-wwise' / key).read_bytes()
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Changed current converted sound package: ' + key)
        original = inputs[row['name']]
        original_raw = (conversion / original['output']).read_bytes()
        if hashlib.sha256(original_raw).hexdigest() != row['original_sha256']:
            raise ValueError('Changed selected original sound input: ' + key)
        native = inspect(raw)
        for token, obj in native['objects'].items():
            if obj['type'] == 4:
                events.setdefault(token, []).append(dict(package=entry['bank'], **obj))
        target = directory / entry['file']
        current = identity(target)
        output = dict(path=current['path'], previous=current, sha256=row['sha256'], bytes=len(raw))
        if current['sha256'] != row['sha256']:
            staged = folder / 'staged' / entry['file']
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(raw)
            output['staged'] = identity(staged)
        outputs.append(output)
        package = dict(name=entry['bank'], source=row)
        if entry['bank'] in prior and 'events' in prior[entry['bank']]:
            package['events'] = prior[entry['bank']]['events']
        packages.append(package)
    missing = [row for row in catalog['events'] if str(row['id']) not in events]
    if missing:
        raise ValueError('Resolve moved current events before replacing banks: ' + str(missing[:10]))
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, generator=identity(Path(__file__).resolve()),
        conversion=identity(receipt_path), original_inputs=identity(inputs_path), catalog=identity(catalog_path),
        previous_registry=identity(registry_path), packages=packages, outputs=outputs,
        configured_events=catalog['events'], current_events=events,
        scope='Every configured native sound package resolved against selected APK/CDN inputs; exact existing bank names, language routing and load order preserved. Current HIRC events cover every configured event. Changed package bytes staged only; native engine playback and installation remain pending.')
    (folder / 'source-manifest.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Staged', sum('staged' in row for row in outputs), 'changed banks;', len(packages),
        'current source packages cover all', len(catalog['events']), 'configured events.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
