"""Verify current camera subjects against the retained shared runtime methods."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from validation_workspace import validation_directory


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(install=False):
    work = validation_directory()
    if work == ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    names = ('Player', 'PlayerDataWrap', 'WorldCameraMode', 'ActionAgentComponent',
             'ActionAgentComponentImplement', 'EcEntityIdentifier')
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / 'common-source/Common' / (name + '.cs') for name in names])
    retained = ROOT / 'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    receipt_path = ROOT / 'assets/reference/official-map/map14-shared-ec-runtime-source-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    original, = [row for row in receipt['assemblies'] if row['path'].endswith('/Console.dll')]
    current_receipt = ROOT / 'assets/reference/official-map/current-shared-map-resources-source-manifest.json'
    if current_receipt.exists():
        current = json.loads(current_receipt.read_bytes())
        entry, = [row for row in current['outputs'] if row['path'] == retained.relative_to(ROOT).as_posix()]
        if current['manifest'] == source.version and sha(retained) == entry['sha256']:
            receipt_path, original = current_receipt, entry
    if sha(retained) != original['sha256']:
        raise ValueError('Retained shared runtime differs from its original receipt')
    probe = ROOT / 'scripts/inspect_world_camera_subject_methods.ps1'
    comparisons = []
    for label, assembly in (('retained', retained), ('current', code / 'managed/decoded/Console.dll')):
        target = work / ('world-camera-subject-methods-' + label + '.json')
        subprocess.run(['pwsh', '-NoProfile', '-File', str(probe), '-AssemblyPath', str(assembly),
                        '-OutputPath', str(target)], check=True, cwd=ROOT)
        comparisons.append(json.loads(target.read_bytes()))
    if comparisons[0] != comparisons[1]:
        previous = {row['Signature']: row for row in comparisons[0]['Methods']}
        changed = [row['Signature'] for row in comparisons[1]['Methods'] if previous.get(row['Signature']) != row]
        raise ValueError('Migrate changed original camera subject methods before reuse: ' + ', '.join(changed))
    local = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeCamera'
    for path in (retained, receipt_path, Path(__file__), probe, ROOT / 'scripts/official_source.py',
                 ROOT / 'official-source.json', local / 'SharedWorldCameraSubjects.cs',
                 local / 'SharedWorldCameraSubjects.cs.meta', local / 'Zjcs.Offline.World.NativeCamera.asmdef'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    proof = dict(manifest=source.version, inputs=inputs,
                 methods=[dict(signature=row['Signature'], sha256=hashlib.sha256(
                     json.dumps(row, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
                          for row in comparisons[1]['Methods']],
                 scope='Borrow only the verified original player camera-mode getter/event and character '
                       'team-member query. Installed methods have identical resolved IL instructions, '
                       'locals, exception regions and initialization flags to the fixed current assembly. Shared '
                       'runtime and configuration migration retain their separate source receipts.')
    output = work / 'shared-world-camera-subjects-source-manifest.json'
    output.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    if install:
        target = ROOT / 'assets/reference/official-map/shared-world-camera-subjects-source-manifest.json'
        target.write_bytes(output.read_bytes())
    print('Verified current camera subject methods:', len(proof['methods']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    prepare(parser.parse_args().install)
