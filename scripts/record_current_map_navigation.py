"""Verify current original navigation code and record the shared local binding."""
from official_source import current_version
import json
import argparse
import subprocess
import hashlib
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta


def snapshot(path, index=False):
    # A shared checkout may contain another chat's unstaged binding changes.
    if index:
        return subprocess.check_output(['git', 'show', ':' + path.relative_to(ROOT).as_posix()], cwd=ROOT)
    return path.read_bytes()


def snapshot_hashes(paths, index=False):
    if not index:
        return {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in paths}
    # Stream index blobs through one Git process; native texture closures can be large.
    result = {}
    with subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for path in paths:
            name = path.relative_to(ROOT).as_posix()
            process.stdin.write((':' + name + '\n').encode('utf8'))
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3 or header[1] != b'blob':
                raise ValueError('Missing staged source: ' + name)
            remaining = int(header[2])
            digest = hashlib.sha256()
            while remaining:
                block = process.stdout.read(min(remaining, 1024 * 1024))
                if not block: raise EOFError(name)
                digest.update(block); remaining -= len(block)
            if process.stdout.read(1) != b'\n': raise ValueError('Invalid Git blob framing')
            result[name] = digest.hexdigest()
        process.stdin.close()
        if process.wait() != 0: raise RuntimeError('Staged source reader failed')
    return result


def record(index=False):
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    code = source.prepared_path / 'official-code'
    names = ('AStarUtils', 'FindPathArgContext', 'IAStarMovableHandler', 'IAStarMoveCustomContext', 'DefaultAStarMoveCustomContext')
    originals = [code / 'common-source/AStar' / (name + '.cs') for name in names]
    originals += [code / 'common-source/Common' / (name + '.cs') for name in (
        'GridMoverComponent', 'GridGroundComponent', 'WorldStageComponent', 'MapLoEntityIdManager', 'Pos2d')]
    originals += [code / 'client-source' / (name + '.cs') for name in ('MapInputSupportHandlerBase',)]
    inputs = source.verify_code_files(originals)
    for name in names:
        raw = (code / 'common-source/AStar' / (name + '.cs')).read_text('utf-8-sig')
        converted = raw.replace('using Common;', 'using Zjcs.Official.World.NativeTerrain.Common;')
        converted = converted.replace('namespace AStar;', 'namespace Zjcs.Official.World.Map13Navigation\n{') + '\n}\n'
        installed = ROOT / 'unity/Assets/Game/Runtime/Official/World/Map13Navigation' / (name + '.cs')
        if converted.split() != installed.read_text('utf8').split():
            raise ValueError('Original current AStar implementation differs: ' + name)
        inputs[installed.relative_to(ROOT).as_posix()] = sha(installed.read_bytes())
    native = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/MainlineSharedWorld.Navigation.cs'
    meta(native)
    outputs = [native, ROOT / (native.relative_to(ROOT).as_posix() + '.meta')]
    outputs += [ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline' / name for name in (
        'OfficialMainlineNavigationModule.Navigation.cs', 'OfficialMainlineNavigationModule.State.cs',
        'OfficialMainlineMapRuntime.cs', 'OfficialMainlineMapRuntime.Puzzles.cs')]
    outputs += [ROOT / 'unity/Assets/Game/Runtime/Offline/World/Map13Navigation/OfflineMap13NavigationSession.cs']
    outputs += [ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.SharedWorld.cs',
        ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Zjcs.Presentation.World.asmdef']
    for name in ('scripts/record_current_map_navigation.py', 'scripts/prepare_map_navigation_validation.py',
        'scripts/fixtures/map_navigation_validation.cs', 'scripts/test_map_navigation.ps1',
        'unity/Assets/Game/Runtime/Offline/World/NativeMapRootPresentation/NativeMapRootVisibilitySnapshot.cs'):
        inputs[name] = sha(snapshot(ROOT / name, index))
    receipt = dict(manifest=source.version, inputs=inputs,
        outputs=snapshot_hashes(outputs, index),
        scope='Shared click-to-move and pending-entity tracking. Current ordinary maps borrow the live original character GridMover builder, ground and stage interaction-range predicate. Mountain and water adapters retain their owned occupancy and share the verified AStar projection. Manual route replacement begins at the in-flight segment destination; committed cells and transfer landings alone are persisted, with save-failure rollback. Direction UI, hosting and native transfer candidate/route selection have separate current-map-tracking and current-map-auto source receipts.')
    (ROOT / 'assets/reference/official-map/current-map-navigation-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', action='store_true', help='Record the staged binding snapshot.')
    record(parser.parse_args().index)
