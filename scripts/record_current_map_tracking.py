"""Record the local binding of verified current tracking, hosting and navigation modules."""
from official_source import current_version
import json
import argparse
from pathlib import Path

from official_source import ROOT, OfficialSource
from native_spine_assets import sha
from record_current_map_navigation import snapshot, snapshot_hashes


def record(index=False):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Pinned current source required')
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([
        code / 'client-source' / (name + '.cs') for name in (
            'TaskListItem', 'TaskGoal', 'TaskConditionItem', 'MapEntityGuideHelper',
            'WorldCameraLookAheadController', 'CameraBaseController')
    ] + [code / 'common-source/Common' / (name + '.cs')
         for name in ('GameUtils', 'GameUtilsHandler', 'MapRegionEntityInfoManager',
                      'LoStageBehStageComponentInfo', 'StageBehStageComponent')])
    receipts = [
        'current-map-tracking-code-source-manifest.json',
        'current-map-tracking-assets-source-manifest.json',
        'current-map-tracking-data-source-manifest.json',
        'current-map-tracking-resource-points-source-manifest.json',
        'current-map-auto-code-source-manifest.json',
        'current-map-auto-rules-source-manifest.json',
        'current-map-navigation-source-manifest.json',
    ]
    for name in receipts:
        path = ROOT / 'assets/reference/official-map' / name
        proof = json.loads(snapshot(path, index))
        if proof['manifest'] != source.version:
            raise ValueError('Unexpected module source: ' + name)
        # Check every concrete output; imported Unity metadata can have its own
        # authenticated installed-output dictionary in native resource receipts.
        outputs = proof.get('installed_outputs', proof.get('outputs', {}))
        if isinstance(outputs, list):
            outputs = {row['path']: row['sha256'] for row in outputs}
        actual = snapshot_hashes([ROOT / relative for relative in outputs], index)
        for relative, expected in outputs.items():
            if isinstance(expected, dict):
                expected = expected['sha256']
            if actual[relative] != expected:
                raise ValueError('Changed current tracking module output: ' + relative)
        inputs[path.relative_to(ROOT).as_posix()] = sha(snapshot(path, index))
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    outputs = list((runtime / 'Offline/World/MapTracking').rglob('*'))
    outputs += [runtime / 'Offline/World/MapTracking.meta']
    mainline = runtime / 'Presentation/World/Mainline'
    outputs += [mainline / name for name in (
        'OfficialMainlineMapRuntime.Tracking.cs', 'OfficialMainlineMapRuntime.TrackingTargets.cs',
        'OfficialMainlineMapRuntime.TrackingAuto.cs', 'MainlineMapTrackingBlurCapture.cs',
        'OfficialMainlineMapRuntime.FastKillRadar.cs',
        'OfficialMainlineMapModuleProbe.Tracking.cs',
        'OfficialMainlineHudModule.State.cs', 'OfficialMainlineHudModule.Tasks.cs',
        'OfficialMainlineMapRuntime.cs', 'OfficialMainlineMapRuntime.Interactions.cs',
        'OfficialMainlineMapRuntime.SharedWorld.cs', 'OfficialMainlineNavigationModule.Navigation.cs',
        'OfficialMainlineMapRuntime.Puzzles.cs', 'OfficialWorldUiRenderer.cs', 'OfficialMainlineMiniMapModule.ResourcePoints.cs',
        'OfficialMainlineMiniMapModule.MiniMapMarks.cs', 'OfficialMainlineMapModuleProbe.cs')]
    outputs += [runtime / name for name in (
        'Presentation/World/Zjcs.Presentation.World.asmdef',
        'Offline/PartnersUI/OfflinePartnerUiSoundScope.cs',
        'Offline/World/NativeMap14SharedEntities/MainlineSharedEntityCreation.cs',
        'Offline/World/MainlineStoryPlayables/MainlineStoryPlayableScope.cs')]
    outputs += [Path(str(p) + '.meta') for p in outputs if p.is_file()
                and not p.name.endswith('.meta') and Path(str(p) + '.meta').is_file()]
    for name in ('record_current_map_tracking.py', 'prepare_map_tracking_validation.py',
                 'test_map_tracking.ps1', 'test_map_tracking_play.ps1', 'fixtures/map_tracking_validation.cs'):
        path = ROOT / 'scripts' / name
        inputs[path.relative_to(ROOT).as_posix()] = sha(snapshot(path, index))
    proof = dict(manifest=source.version, inputs=inputs,
        outputs=snapshot_hashes([p for p in sorted(set(outputs)) if p.is_file()], index),
        binding='Original direction providers and native HUD subtrees use the live shared world, player presentation, item and task notifications. Original hosting supporters retain shared Common reward/cost rules. Hosting routes through the common navigation and actual map interaction transactions; popup windows use the original mask, animation, count controls and sound events. Transfer candidates and path comparisons remain in the native shared rule bridge. Map exit stops hosting and runs original provider Hide cleanup. Test profiles remain isolated.')
    path = ROOT / 'assets/reference/official-map/current-map-tracking-runtime-source-manifest.json'
    path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Recorded current tracking runtime binding:', len(proof['outputs']), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', action='store_true', help='Record the staged binding snapshot.')
    record(parser.parse_args().index)
