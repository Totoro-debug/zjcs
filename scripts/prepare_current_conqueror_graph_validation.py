"""Stage the current status graph with its production managed-view dependencies."""
import json
import hashlib
import os
from pathlib import Path
import shutil

from validation_assemblies import stage_runtime_modules
from validation_workspace import validation_root

ROOT = Path(__file__).resolve().parents[1]


def prepare(work, catalog_name='conqueror-current-graphs', expect_visuals=True, graph_id=None):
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
    receipt = json.loads((ROOT / 'assets/reference/battle-animation' /
                         (catalog_name + '-source-manifest.json')).read_bytes())
    payloads = list(receipt['outputs'])
    for external in receipt.get('external_assets', []):
        payloads.extend((external['target'], external['target_meta']))
    for row in payloads:
        path = Path(row['path'])
        if path.parts[0] != 'unity':
            raise ValueError('Unexpected graph output outside Unity: ' + row['path'])
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Current graph dependency changed: ' + row['path'])
        copy(ROOT / path, project / path.relative_to('unity'))
    editor = project / 'Assets/Editor'
    editor.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((unity / 'Assets/Game/Resources/Combat' / (catalog_name + '.json')).read_bytes())
    graphs = [row for row in catalog['graphs'] if graph_id is None or row['id'] == graph_id]
    if len(graphs) != 1:
        raise ValueError('Select exactly one original status graph')
    graph = graphs[0]
    fixture = (ROOT / 'scripts/fixtures/current_conqueror_graph_validation.cs').read_text('utf-8-sig')
    resource = 'Combat/ConquerorGraphs/Prefabs/EcEntity/Fight/FightSkill/24235/24235'
    if fixture.count(resource) != 1 or fixture.count('ClassId => 24235;') != 1:
        raise ValueError('Review changed status fixture parameters')
    fixture = fixture.replace(resource, graph['resource']).replace('ClassId => 24235;',
        'ClassId => ' + str(int(graph['id'])) + ';')
    if not expect_visuals:
        expected = 'private const bool ExpectVisuals=true;'
        if fixture.count(expected) != 1 or any(row['entity_id'] == graph['id']
                for row in receipt['current_managed_views']['pointers']):
            raise ValueError('Nonvisual fixture requires original registry without playable PPtrs')
        fixture = fixture.replace(expected, 'private const bool ExpectVisuals=false;')
    (editor / 'CurrentConquerorGraphValidation.cs').write_text(fixture, encoding='utf-8')
    # The full-project menu command depends on ProjectTools; the fixture keeps
    # the actual shader filter and only disconnects that unrelated menu entry.
    source = (unity / 'Assets/Game/Editor/OfficialSparseShaderVariants.cs').read_text('utf-8-sig')
    old = 'ProjectTools.Validate();'
    if source.count(old) != 1:
        raise ValueError('Review changed full-project shader validation entry')
    source = source.replace(old, 'throw new InvalidOperationException('
                            '"Full-project validation is outside this isolated fixture");')
    (editor / 'OfficialSparseShaderVariants.cs').write_text(source, encoding='utf-8')
    shader_paths = [row['path'] for row in receipt['outputs'] if row['path'].endswith('.shader')]
    if len(shader_paths) != len(receipt['shaders']) or len(shader_paths) > 1:
        raise ValueError('Review shader mapping for this status fixture')
    entries, stages = [], 0
    for path, shader in zip(shader_paths, receipt['shaders']):
        conversion = json.loads((ROOT / shader['conversion']['path']).read_bytes())
        passes = {}
        for program in conversion['programs']:
            passes.setdefault(program['pass_index'], set()).add(tuple(sorted(program['keywords'])))
        domains = list(passes.values())
        if not domains or any(domain != domains[0] for domain in domains):
            raise ValueError('Review status shader programs with different pass domains')
        entries.append('[' + json.dumps(Path(path).relative_to('unity').as_posix()) + '] = '
                       + str(len(domains[0])))
        stages += len(domains) * len(domains[0]) * 2
    (editor / 'CurrentStatusGraphValidation.cs').write_text('''using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;
public static class CurrentStatusGraphValidation
{
    public static void Run()
    {
        try
        {
            var programs = new Dictionary<string, int> { ''' + ', '.join(entries) + ''' };
            typeof(Zjcs.Editor.OfficialSparseShaderVariants).GetMethod("ValidatePrograms",
                BindingFlags.Static | BindingFlags.NonPublic).Invoke(null,
                new object[] { programs, ''' + str(stages) + ''', false });
            CurrentConquerorGraphValidation.Run();
        }
        catch(Exception exception) { Debug.LogException(exception); EditorApplication.Exit(1); }
    }
}
''', encoding='utf-8')
    references = sorted(selected) + ['Unity.RenderPipelines.Universal.Runtime',
                                      'Unity.RenderPipelines.Core.Runtime']
    (editor / 'ConquerorCheck.asmdef').write_text(json.dumps(dict(name='ConquerorCheck',
        includePlatforms=['Editor'], references=references), indent=2) + '\n', encoding='utf-8')
    (work / 'selected-modules.json').write_text(json.dumps(sorted(selected), indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', default='conqueror-current-graphs')
    parser.add_argument('--no-visuals', action='store_true')
    parser.add_argument('--graph-id', type=int)
    args = parser.parse_args()
    print(prepare(Path(os.environ['ZJCS_VALIDATION_DIR']), args.catalog, not args.no_visuals, args.graph_id))
