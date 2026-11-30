"""Validate all current configured banks with the existing isolated native engine."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from official_source import OfficialSource
from official_wwise_reader import inspect
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    project = work / 'movement-effects-unity'
    folder = work / 'current-battle-sound-packages'
    proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    source = OfficialSource()
    converted = source.prepared_path / 'native-conversion/windows-wwise'
    catalog_path = ROOT / proof['catalog']['path']
    if identity(catalog_path) != proof['catalog']:
        raise ValueError('Configured native package set changed')
    catalog = json.loads(catalog_path.read_bytes())
    changed = {Path(row['path']).stem for row in proof['outputs'] if 'staged' in row}
    samples, packages = [], []
    configured = {str(row['id']): row for row in catalog['events']}
    for entry, row in zip(catalog['packages'], proof['packages']):
        if entry['bank'] != row['name']:
            raise ValueError('Preserve original native package load order')
        path = converted / row['source']['path']
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['source']['sha256']:
            raise ValueError('Current converted native package changed')
        target = project / 'Assets/Official/Combat/NativeSound/Packages' / entry['file']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        packages.append(dict(source=identity(path), compiled=identity(target)))
        if row['name'] in changed:
            objects = inspect(raw)['objects']
            old = inspect((ROOT / next(value['path'] for value in proof['outputs']
                if Path(value['path']).name == entry['file'])).read_bytes())['objects']
            candidates = [token for token in objects if objects[token]['type'] == 4 and token in configured]
            candidates.sort(key=lambda token: (old.get(token, {}).get('sha256') == objects[token]['sha256'], int(token)))
            if not candidates:
                raise ValueError('Bind a configured current event for ' + row['name'])
            token = candidates[0]
            samples.append(dict(id=int(token), name=configured[token]['name'], package=row['name'], source=objects[token]))
    catalog['manifest'] = source.version
    compiled_catalog = project / catalog_path.relative_to(ROOT / 'unity')
    compiled_catalog.write_bytes((json.dumps(catalog, indent=2) + '\n').encode())
    fixture = work / 'current-battle-sound-events.json'
    fixture.write_bytes((json.dumps(dict(events=samples), indent=2) + '\n').encode())
    runner = ROOT / 'scripts/fixtures/current_battle_sound_packages_validation.cs'
    compiled_runner = project / 'Assets/CurrentDungeonImageConsumers/CurrentBattleSoundPackagesRunner.cs'
    shutil.copyfile(runner, compiled_runner)
    template = ROOT / 'scripts/fixtures/current_dungeon_shared_confirm_editor.cs'
    text = template.read_text('utf-8-sig').replace('CurrentDungeonSharedConfirm', 'CurrentBattleSoundPackages')
    text = text.replace('dungeon-shared-confirm', 'current-battle-sound-packages')
    text = text.replace('        CurrentBattleSoundPackagesAssetsValidation.Check();', '')
    driver = project / 'Assets/Editor/CurrentBattleSoundPackagesValidation.cs'
    driver.write_bytes(text.encode())
    result = work / 'current-battle-sound-packages-result.json'
    result.write_bytes(b'{"passed":false,"pending":true}\n')
    validation = dict(generator=identity(Path(__file__).resolve()), source=identity(proof_path),
        runner=identity(runner), compiled_runner=identity(compiled_runner), editor_template=identity(template),
        driver=identity(driver), fixture=identity(fixture), catalog=identity(compiled_catalog), packages=packages)
    (folder / 'validation-inputs.json').write_bytes((json.dumps(validation, indent=2) + '\n').encode())
    print('Prepared native playback through', len(packages), 'current packages:', [(row['package'], row['name']) for row in samples])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
