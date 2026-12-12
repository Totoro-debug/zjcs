"""Verify current task description rules and stage the island's real task guides."""
from official_source import current_version
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import Apk, ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record():
    apk = Apk.current()
    source = apk.source
    if apk.version != current_version():
        raise ValueError('Use the selected official source')
    code = source.prepared_path / 'official-code'
    previous_path = ROOT / 'assets/reference/home-task-condition-reader-source-manifest.json'
    previous = json.loads(previous_path.read_bytes())
    fragments = dict(previous['original_fragments'], **{
        'client-source/TaskConditionItem.cs': 'mText.SetKey(descComponent.Key, descComponent.TextProcessor, null, descComponent.Args);',
        'client-source/TaskConditionItemBase.cs': 'ColorUtility.ToHtmlStringRGB(GlobalColors.Value.EnoughColor)',
        'client-source/TaskListItem.cs': 'MyData.Submit(MeManager.MainPlayer, 1L);'})
    names = ('common-source/Common/ICondition.cs', 'common-source/Common/ConditionTextUtils.cs',
             'common-source/Common/ConditionTextProcessor.cs', 'common-source/Common/TextUnchangedProcessor.cs',
             'common-source/Common/LanguageUtils.cs', 'common-source/Common/MapGameTotalCountCondition.cs',
             'common-source/Common/TotalOpenChestCondition.cs', 'common-source/Common/DemonBattleLayerPassCondition.cs',
             'client-source/ClientMapLogicEntityEndByTagCondition.cs', 'client-source/ClientWorldMapProgressCondition.cs',
             'client-source/TaskConditionItem.cs', 'client-source/TaskConditionItemBase.cs', 'client-source/TaskListItem.cs')
    files = [code / name for name in names]
    verified = source.verify_code_files(files)
    for name, path in zip(names, files):
        if fragments[name] not in path.read_text(encoding='utf8'):
            raise ValueError('Current task description changed: ' + name)
    reader = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskConditionReader.cs'
    tracking = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Tracking.cs'
    hud = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.Tasks.cs'
    text = hud.read_text(encoding='utf8')
    block = text[text.index('                var description = '):text.index('                TMP_Text progress = ')]
    claim_start = '                    var result = host.progressionSave.ClaimTask(task.classId);'
    claim_end = '                TaskObject(pinnedTaskFields.mTraceBtn)'
    claim = text[text.index(claim_start):text.index(claim_end)]
    output = ROOT / 'assets/reference/official-map/current-world-task-descriptions-source-manifest.json'
    inputs = [Path(__file__), previous_path, ROOT / 'scripts/fixtures/map10_task_guides_validation.cs',
              ROOT / 'assets/reference/official-map/current-map10-native-ui-source-manifest.json']
    proof = dict(manifest=apk.version, verified_code_inputs=verified,
        inputs={path.relative_to(ROOT).as_posix(): sha(path) for path in inputs},
        outputs={path.relative_to(ROOT).as_posix(): sha(path) for path in (reader, tracking)},
        adapter=dict(path=hud.relative_to(ROOT).as_posix(), start='                var description = ',
                     end='                TMP_Text progress = ', sha256=hashlib.sha256(block.encode()).hexdigest()),
        claim_binding=dict(path=hud.relative_to(ROOT).as_posix(), start=claim_start, end=claim_end,
                           sha256=hashlib.sha256(claim.encode()).hexdigest()),
        scope='Share the existing Home condition descriptor with World rows, verifying the current description arguments, description-only count clamp and condition colors. Synchronize the shared tracker after a real claim before refreshing the next task row. Runtime guide inputs use an isolated profile and the automatic condition evaluator; declared win-count and 75-percent preconditions are not successful battle/area playthrough claims. Later automatic story triggers remain separate integration work.')
    output.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    return proof


def stage(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    for relative in ('Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskConditionReader.cs',
                     'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Tracking.cs',
                     'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.Tasks.cs'):
        shutil.copy2(ROOT / 'unity' / relative, project / relative)
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    assembly, = folder.glob('*.asmdef')
    definition = json.loads(assembly.read_bytes())
    for name in ('Zjcs.Offline.HomeTaskUI', 'Zjcs.Offline.HomeHudUI', 'Zjcs.Official.HomeTaskUI'):
        if name not in definition['references']:
            definition['references'].append(name)
    assembly.write_text(json.dumps(definition, indent=2) + '\n', encoding='utf8', newline='\n')
    for name in ('map10_task_guides_validation.cs', 'story_camera_drag_runtime_validation.cs'):
        shutil.copy2(ROOT / 'scripts/fixtures' / name, folder / name)
    source = (ROOT / 'scripts/fixtures/opening_island_entry_validation.cs').read_text(encoding='utf8')
    marker = '                    Debug.Log("FIRST_BATTLE_GRAPH_FINISH_PASSED placement=" + collectPlacement);'
    assert source.count(marker) == 1
    source = source.replace(marker, marker + '\n                    var taskGuides = Map10TaskGuidesValidation.Check(runtime);\n                    while (taskGuides.MoveNext()) yield return taskGuides.Current;')
    marker = '            reopened.Close(); yield return null; yield return null;'
    assert source.count(marker) == 1
    source = source.replace(marker, '            Map10TaskGuidesValidation.VerifyRestored(reopened);\n' + marker)
    marker = '            reopened.KeyDownProvider = _ => false;'
    assert source.count(marker) == 1
    source = source.replace(marker, '            reopened.AutoStartPaused = true;\n' + marker)
    (folder / 'OpeningIslandEntryValidation.cs').write_text(source, encoding='utf8', newline='\n')
    print('Staged current World task descriptions and the actual island task guides')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path)
    args = parser.parse_args()
    record()
    if args.workspace:
        stage(args.workspace)
