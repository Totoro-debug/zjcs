"""Validate the complete current window queue and operation pump with native story masks."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_story_window_wait_validation import prepare as prepare_waits


def prepare(work):
    prepare_waits(work)
    project = work / 'world-unity'
    proof = json.loads((ROOT / 'assets/reference/official-map/current-window-queue-source-manifest.json').read_bytes())
    for row in proof['outputs']:
        source = ROOT / row['path']
        if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Changed original window queue input: ' + row['path'])
        if '/WindowQueueCurrent' not in row['path']:
            continue
        destination = project / Path(row['path']).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    original = project / 'Assets/Resources/WindowQueueValidation/source-settings.json'
    original.parent.mkdir(parents=True, exist_ok=True)
    original.write_bytes(json.dumps(proof['priority_settings']['fields']).encode())
    folder = project / 'Assets/Editor/StoryWindowWaitValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/story_window_operation_pump.cs', folder / 'StoryWindowOperationPump.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/current_window_queue_checks.cs', folder / 'CurrentWindowQueueChecks.cs')
    fixture = folder / 'StoryWindowWaitValidation.cs'
    text = fixture.read_text('utf8')
    marker = 'masks.Dispose(); Destroy(canvas); Destroy(closing.gameObject); Destroy(hide);'
    if text.count(marker) != 1:
        raise ValueError('Update the canonical native mask fixture before staging the queue check')
    fixture.write_bytes(text.replace(marker, 'await CurrentWindowQueueChecks.Verify(masks, token);\n            ' + marker).encode())
    text = fixture.read_text('utf8')
    marker = '{ if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }'
    if text.count(marker) != 1:
        raise ValueError('Update the canonical error observer before staging the expected factory-error branch')
    fixture.write_bytes(text.replace(marker, '{ if (CurrentWindowQueueChecks.ConsumeExpectedDiagnostic(message)) return; '
        'if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }').encode())
    definition = folder / 'StoryWindowWaitValidation.asmdef'
    data = json.loads(definition.read_bytes())
    data['references'].extend(['Zjcs.Official.WindowOperations', 'Zjcs.Official.StoryPlayables'])
    definition.write_bytes(json.dumps(data).encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace.resolve())
