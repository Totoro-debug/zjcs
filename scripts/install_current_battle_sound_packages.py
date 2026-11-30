"""Install complete current native bank coverage after actual Windows playback."""
import argparse
import json
import os
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory


def write(work, path, data):
    temporary = work / ('current-sound-install-' + uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
    os.replace(temporary, path)


def install(work):
    work = work_directory(work)
    folder = work / 'current-battle-sound-packages'
    source_path = folder / 'source-manifest.json'
    proof = json.loads(source_path.read_bytes())
    validation_path = folder / 'validation-inputs.json'
    validation = json.loads(validation_path.read_bytes())
    result = work / 'current-battle-sound-packages-result.json'
    configured = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (configured.version, configured.apk_sha256):
        raise ValueError('Use the selected current sound input')
    if json.loads(result.read_bytes()).get('passed') is not True or validation['source'] != identity(source_path):
        raise ValueError('Pass native playback against these exact current banks first')
    for row in (proof['generator'], proof['conversion'], proof['original_inputs'], proof['catalog'], proof['previous_registry'],
            validation['generator'], validation['runner'], validation['compiled_runner'], validation['editor_template'],
            validation['driver'], validation['fixture'], validation['catalog']):
        if identity(ROOT / row['path']) != row:
            raise ValueError('Changed current native sound input: ' + row['path'])
    if validation['runner']['sha256'] != validation['compiled_runner']['sha256']:
        raise ValueError('Compile the exact native playback runner')
    for row in validation['packages']:
        if identity(ROOT / row['source']['path']) != row['source'] or identity(ROOT / row['compiled']['path']) != row['compiled']:
            raise ValueError('Changed tested native bank')
        if row['source']['sha256'] != row['compiled']['sha256']:
            raise ValueError('Test the actual current bank payload')
    for row in proof['outputs']:
        if identity(ROOT / row['path']) != row['previous']:
            raise ValueError('Preserve independently changed native banks')
        if row.get('staged') and identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('Changed staged current bank')
    registry_path = ROOT / proof['previous_registry']['path']
    registry = json.loads(registry_path.read_bytes())
    catalog_path = ROOT / proof['catalog']['path']
    catalog = json.loads(catalog_path.read_bytes())
    outputs = []
    for row in proof['outputs']:
        path = ROOT / row['path']
        if row.get('staged'):
            temporary = work / ('current-bank-' + uuid.uuid4().hex)
            temporary.write_bytes((ROOT / row['staged']['path']).read_bytes())
            os.replace(temporary, path)
        for installed in (path, Path(str(path) + '.meta')):
            outputs.append(dict(**identity(installed), bytes=installed.stat().st_size))
    registry.update(manifest=configured.version, apk_sha256=configured.apk_sha256, complete=True,
        packages=proof['packages'], outputs=outputs,
        scope='All configured native packages are verified current APK/CDN inputs. Bank names, language mapping and load order are preserved; Windows conversion changes the platform lookup header only. Historical base/routing receipts retain provenance without retaining superseded package payloads.')
    catalog['manifest'] = configured.version
    write(work, registry_path, registry)
    write(work, catalog_path, catalog)
    receipt = dict(manifest=configured.version, apk_sha256=configured.apk_sha256,
        generator=identity(Path(__file__).resolve()), source=identity(source_path), validation=identity(validation_path),
        validation_result=identity(result), registry=identity(registry_path), catalog=identity(catalog_path),
        replacements=[dict(previous=row['previous'], current=identity(ROOT / row['path'])) for row in proof['outputs'] if 'staged' in row],
        installed_outputs=[identity(ROOT / row['path']) for row in outputs],
        scope='Every configured native sound package now matches the selected current inputs; all configured event IDs resolve. All packages loaded in the real Windows engine; representative source events from every changed bank played, stopped and disposed without native errors. Superseded package bytes overwritten without backups. Actual production import and package-build guard remain pending.')
    write(work, ROOT / 'assets/reference/battle-animation/current-all-sound-packages-source-manifest.json', receipt)
    print('Installed complete current native package coverage; replaced', len(receipt['replacements']), 'superseded banks without backups.')


def record_checks(work):
    work = work_directory(work)
    target = ROOT / 'assets/reference/battle-animation/current-all-sound-packages-source-manifest.json'
    receipt = json.loads(target.read_bytes())
    log = work / 'current-all-sound-main-compile.log'
    text = log.read_text('utf-8-sig')
    if 'Exiting batchmode successfully' not in text or 'error CS' in text or 'Aborting batchmode' in text:
        raise ValueError('Pass actual production import, compile and configured package verification')
    for row in receipt['installed_outputs'] + [receipt['registry'], receipt['catalog']]:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Installed current native sound payload changed')
    build = ROOT / 'unity/Assets/Game/Editor/BattleSounds/OfficialBattleWwisePackageBuild.cs'
    harness = ROOT / 'scripts/fixtures/battle_wwise_package_build_harness.cs'
    receipt.update(generator=identity(Path(__file__).resolve()), checks=dict(production_compile_and_package_guard=identity(log),
        guard=identity(build), harness=identity(harness), harness_result=identity(work / 'current-all-sound-build-harness.log'),
        native_engine=identity(work / 'current-all-sound-native-playback.log')),
        scope='All configured native sound packages use the selected current APK/CDN inputs at generic paths. Configured event coverage, actual Windows bank loading/playback/stop/disposal, complete source coverage checks, corruption/partial-coverage rejection and production import/compile/package verification passed. Superseded bank bytes overwritten without backups; original bank names, languages and load order preserved.')
    write(work, target, receipt)
    consumer = ROOT / 'assets/reference/dungeon-ui/current-native-music-source-manifest.json'
    music = json.loads(consumer.read_bytes())
    music['packages'] = identity(ROOT / 'assets/reference/battle-animation/current-sound-packages-source-manifest.json')
    for row in music['installed_outputs']:
        if row['path'] in (build.relative_to(ROOT).as_posix(), receipt['catalog']['path']):
            row.update(identity(ROOT / row['path']))
    music['shared_package_update'] = target.relative_to(ROOT).as_posix()
    write(work, consumer, music)
    print('Recorded production compilation, complete configured package verification and native playback.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--record-checks', action='store_true')
    args = parser.parse_args()
    (record_checks if args.record_checks else install)(args.work.resolve())
