"""Record the installed native result window after the actual saved game flow."""
import argparse
import json
import os
from pathlib import Path
import uuid
from PIL import Image
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory


def write(work, path, data):
    temporary = work / ('current-result-record-' + uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
    os.replace(temporary, path)


def record(work):
    work = work_directory(work)
    target = ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'
    receipt = json.loads(target.read_bytes())
    inputs_path = work / 'current-dungeon-result-flow-inputs.json'
    inputs = json.loads(inputs_path.read_bytes())
    result = work / 'dungeon-result-flow-result.json'
    source = OfficialSource()
    if (receipt['manifest'], receipt['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the selected current native source')
    if inputs['installed_source'] != identity(target) or json.loads(result.read_bytes()).get('passed') is not True:
        raise ValueError('Pass the actual current native full-window flow first')
    for row in (inputs['generator'], inputs['runner'], inputs['compiled_runner'], inputs['editor_template'], inputs['compiled_editor']):
        if identity(ROOT / row['path']) != row:
            raise ValueError('Changed actual result-window runner input')
    if inputs['runner']['sha256'] != inputs['compiled_runner']['sha256']:
        raise ValueError('Compile the exact result-window runner')
    log = work / 'current-result-flow-isolated-native.log'
    if 'CURRENT_DUNGEON_RESULT_FLOW_PASSED' not in log.read_text('utf-8-sig'):
        raise ValueError('Require the completed real runtime flow')
    runtime = []
    for row in inputs['runtime']:
        for key in ('source', 'compiled'):
            if identity(ROOT / row[key]['path']) != row[key]:
                raise ValueError('Changed actual compiled runtime: ' + row[key]['path'])
        if row['source']['sha256'] != row['compiled']['sha256']:
            raise ValueError('Compile the actual production result-window provider')
        runtime.append(row['source'])
    for pair in (inputs['bindings'], inputs['image_catalog']):
        for key in ('source', 'compiled'):
            if identity(ROOT / pair[key]['path']) != pair[key]:
                raise ValueError('Changed actual current result-window configuration')
        if pair['source']['sha256'] != pair['compiled']['sha256']:
            raise ValueError('Use exact production configuration bytes')
    for pair in inputs['sound_outputs']:
        for key in ('source', 'compiled'):
            if identity(ROOT / pair[key]['path']) != pair[key]:
                raise ValueError('Changed actual current sound input')
        if pair['source']['sha256'] != pair['compiled']['sha256']:
            raise ValueError('Validate the actual current native sound packages')
    for row in receipt['installed_outputs']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Installed native result-window asset changed')
    for row in receipt.get('reused', []):
        if identity(ROOT / row['canonical']['path']) != row['canonical']:
            raise ValueError('Shared native result-window dependency changed')
    if any((ROOT / row['path']).exists() for row in receipt['retired']):
        raise ValueError('Delete the replaced old result-window files')
    renders = []
    for name in ('current-dungeon-result-before-claim.png', 'current-dungeon-result-after-claim.png'):
        path = work / name
        with Image.open(path) as image:
            if image.size != (675, 1463):
                raise ValueError('Use the existing guarded portrait Game View')
        renders.append(identity(path))
    static_log = work / 'current-result-flow-final-static.log'
    if not static_log.read_text('utf-8-sig').startswith('Unity static metadata check passed ('):
        raise ValueError('Pass final production metadata validation')
    paths = {row['path']: row for row in receipt['installed_outputs'] + runtime}
    for path in (ROOT / inputs['bindings']['source']['path'],
            ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.DungeonClaimWindows.cs.meta'):
        paths[path.relative_to(ROOT).as_posix()] = identity(path)
    receipt.update(recording_generator=identity(Path(__file__).resolve()), installed_outputs=list(paths.values()),
        validation=identity(inputs_path), validation_result=identity(result), runtime_log=identity(log), rendered=renders,
        binding_source=identity(work / 'current-dungeon-result-window/bindings-source-manifest.json'),
        static_check=identity(static_log),
        scope='Complete current native result-window graph installed at a generic path. Exact serialized layout, animation, native shared dependencies and instance sound bindings retained. Actual HomeFeatureRuntime opened and reopened the durable pending result, bound the player/chest, confirmed and committed the real inventory/count transaction, guarded duplicate claims, revealed chest rewards, closed and reopened persisted state. Player progression used isolated character saves and actual game configuration/resources. Superseded prefab/metadata and identical duplicate dependencies removed without backups. Existing local reward presentation remains an explicit adapter.')
    write(work, target, receipt)
    changed = {row['path']: row for row in receipt['installed_outputs']}
    refreshed = []
    for path in sorted(target.parent.glob('current-*-source-manifest.json')):
        if path == target:
            continue
        document = json.loads(path.read_bytes())
        updated = False
        for key in ('installed_outputs', 'outputs'):
            for row in document.get(key, []):
                current = changed.get(row.get('path'))
                if current is not None and row.get('sha256') != current['sha256']:
                    row.update(current)
                    document.setdefault('shared_runtime_consumers', {})[row['path']] = target.relative_to(ROOT).as_posix()
                    updated = True
        if updated:
            if path.name == 'current-result-window-controller-source-manifest.json':
                document['native_window'] = identity(target)
                document['scope'] = 'Complete current AwardContent source and native main-window serialized-field provider. Original award-container lifecycle checks remain recorded; the installed native window uses explicit local claim, player, reward-presentation and audio adapters. Native payload installation and actual full-window flow are recorded by native_window.'
            write(work, path, document)
            refreshed.append(path.relative_to(ROOT).as_posix())
    (work / 'current-result-refreshed-consumers.json').write_bytes((json.dumps(refreshed, indent=2) + '\n').encode())
    print('Recorded the actual current native result-window flow and refreshed', len(refreshed), 'shared consumers.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    record(parser.parse_args().work.resolve())
