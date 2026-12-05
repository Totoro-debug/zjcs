"""Verify current original navigation code and record the shared local binding."""
import json
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta


def record():
    source = OfficialSource()
    if source.version != '911_156995': raise ValueError('Pinned current source required')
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
        inputs[name] = sha((ROOT / name).read_bytes())
    receipt = dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in outputs},
        scope='Shared click-to-move and pending-entity tracking. Current ordinary maps borrow the live original character GridMover builder, ground and stage interaction-range predicate. Mountain and water adapters retain their owned occupancy and share the verified AStar projection. Manual route replacement begins at the in-flight segment destination; committed cells alone are persisted, with save-failure rollback. No direction-guider UI, automatic resource gathering, cross-map task selection or transport shortcut implementation is certified by this receipt.')
    (ROOT / 'assets/reference/official-map/current-map-navigation-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': record()
