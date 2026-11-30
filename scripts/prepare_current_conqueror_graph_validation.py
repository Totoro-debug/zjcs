"""Stage the current status graph with its production managed-view dependencies."""
import json
import os
from pathlib import Path
import shutil

from validation_assemblies import stage_runtime_modules
from validation_workspace import validation_root

ROOT = Path(__file__).resolve().parents[1]


def prepare(work):
    work = work.resolve()
    if work.parent != validation_root() or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use a workspace created by New-ZjcsValidationWorkspace')
    project = work / 'unity-project'
    unity = ROOT / 'unity'

    def copy(source, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'TagManager.asset'):
        copy(unity / 'ProjectSettings' / name, project / 'ProjectSettings' / name)
    for folder in ('Packages', 'Assets/Spine/Runtime', 'Assets/Official/World/Map/13/NativePipeline'):
        shutil.copytree(unity / folder, project / folder, dirs_exist_ok=True)
    selected = stage_runtime_modules(project, unity / 'Assets/Game/Runtime', (
        'Zjcs.Official.BattleStatusPlayables', 'Zjcs.Official.BattleGridItemEntities',
        'Zjcs.Official.EntityViews', 'Zjcs.Offline.BattleNativePlayables'))
    receipt = json.loads((ROOT / 'assets/reference/battle-animation/'
                         'conqueror-current-graphs-source-manifest.json').read_bytes())
    for row in receipt['outputs']:
        path = Path(row['path'])
        if path.parts[0] != 'unity':
            raise ValueError('Unexpected graph output outside Unity: ' + row['path'])
        copy(ROOT / path, project / path.relative_to('unity'))
    editor = project / 'Assets/Editor'
    copy(ROOT / 'scripts/fixtures/current_conqueror_graph_validation.cs',
         editor / 'CurrentConquerorGraphValidation.cs')
    # The full-project menu command depends on ProjectTools; the fixture keeps
    # the actual shader filter and only disconnects that unrelated menu entry.
    source = (unity / 'Assets/Game/Editor/OfficialSparseShaderVariants.cs').read_text('utf-8-sig')
    old = 'ProjectTools.Validate();'
    if source.count(old) != 1:
        raise ValueError('Review changed full-project shader validation entry')
    source = source.replace(old, 'throw new InvalidOperationException('
                            '"Full-project validation is outside this isolated fixture");')
    (editor / 'OfficialSparseShaderVariants.cs').write_text(source, encoding='utf-8')
    references = sorted(selected) + ['Unity.RenderPipelines.Universal.Runtime',
                                      'Unity.RenderPipelines.Core.Runtime']
    (editor / 'ConquerorCheck.asmdef').write_text(json.dumps(dict(name='ConquerorCheck',
        includePlatforms=['Editor'], references=references), indent=2) + '\n', encoding='utf-8')
    (work / 'selected-modules.json').write_text(json.dumps(sorted(selected), indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare(Path(os.environ['ZJCS_VALIDATION_DIR'])))
