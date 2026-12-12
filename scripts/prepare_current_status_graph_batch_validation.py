"""Run each actual current status graph through the shared PlayMode fixture."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_conqueror_graph_validation import prepare, ROOT
from validation_assemblies import stage_runtime_modules


def prepare_batch(work, catalogs):
    source = (ROOT / 'scripts/fixtures/current_conqueror_graph_validation.cs').read_text('utf-8-sig')
    anchor = 'var unit=new GameObject("Status owner");'
    if source.count(anchor) != 1:
        raise ValueError('Review changed shared status dependency check')
    source = source.replace(anchor, '''foreach(var playablePrefab in declared)
                foreach(var node in playablePrefab.GetComponentsInChildren<Transform>(true))
                    if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)
                        throw new Exception("Current native status playable has a missing component");
            ''' + anchor)
    anchor = 'var context=new Context { State=data.State,Owner=unit,Agent=agent,CurrentPlayableView=view };'
    if source.count(anchor) != 1:
        raise ValueError('Review changed native fade binding boundary')
    source = source.replace(anchor, '''scope.NativePlayableStarted+=(sourcePrefab,playable)=>{
                    if(playable.GetComponent<Zjcs.Official.StoryFollowBone.ApplyOnStopFadeOut>()&&playable.myApplyComponent)
                    {
                        var target=playable.myApplyComponent.gameObject;
                        Debug.Log("[Current status fade binding] "+data.ClassId+" target="+target.name+
                            " native="+target.transform.IsChildOf(scope.PlayableSlot)+
                            " fader="+(target.GetComponent<Zjcs.Official.StoryFollowBone.MyEffectFadeOut>()!=null));
                    }
                };
                ''' + anchor)
    cases = []
    project = None
    for name in catalogs:
        receipt = json.loads((ROOT / 'assets/reference/battle-animation' / (name + '-source-manifest.json')).read_bytes())
        catalog = json.loads((ROOT / 'unity/Assets/Game/Resources/Combat' / (name + '.json')).read_bytes())
        if receipt['manifest'] != current_version() or catalog['manifest'] != receipt['manifest']:
            raise ValueError('Batch validation requires the selected current source')
        visual_ids = {row['entity_id'] for row in receipt['current_managed_views']['pointers']}
        first = catalog['graphs'][0]
        if project is None:
            project = prepare(work, name, first['id'] in visual_ids, first['id'])
        else:
            # Packages and the shared runtime closure are identical for every
            # case; only each catalog's verified native payload is additional.
            payloads = list(receipt['outputs'])
            for external in receipt.get('external_assets', []):
                payloads.extend((external['target'], external['target_meta']))
            for row in payloads:
                native_path = ROOT / row['path']
                if Path(row['path']).parts[0] != 'unity':
                    raise ValueError('Unexpected graph output outside Unity: ' + row['path'])
                if hashlib.sha256(native_path.read_bytes()).hexdigest() != row['sha256']:
                    raise ValueError('Current graph dependency changed: ' + row['path'])
                target = project / native_path.relative_to(ROOT / 'unity')
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(native_path, target)
        for graph in catalog['graphs']:
            entity = int(graph['id'])
            label = name + '-' + str(entity)
            class_name = 'CurrentStatusCase_' + str(len(cases))
            fixture = source.replace('CurrentConquerorGraphValidation', class_name)
            fixture = fixture.replace('Combat/ConquerorGraphs/Prefabs/EcEntity/Fight/FightSkill/24235/24235', graph['resource'])
            fixture = fixture.replace('ClassId => 24235;', 'ClassId => ' + str(entity) + ';')
            if entity not in visual_ids:
                fixture = fixture.replace('private const bool ExpectVisuals=true;', 'private const bool ExpectVisuals=false;')
            fixture = fixture.replace('conqueror-result.json', label + '-result.json')
            fixture = fixture.replace('current-conqueror.png', label + '.png')
            fixture = fixture.replace('EditorApplication.Exit(0);', 'CurrentStatusBatchValidation.Next();')
            target = project / 'Assets/Editor' / (class_name + '.cs')
            target.write_text(fixture, encoding='utf-8')
            cases.append(dict(catalog=name, graph=graph, expect_visuals=entity in visual_ids,
                              class_name=class_name, result=label + '-result.json',
                              image=label + '.png', fixture_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    if project is None:
        raise ValueError('At least one current catalog is required')
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime',
                                   ('Zjcs.Official.StorySounds', 'Zjcs.Official.StoryAttachment'))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    calls = ', '.join(row['class_name'] + '.Run' for row in cases)
    (project / 'Assets/Editor/CurrentStatusBatchValidation.cs').write_text('''using System;
using UnityEditor;
public static class CurrentStatusBatchValidation
{
    private const string IndexKey="CurrentStatusBatchValidation.Index";
    private static readonly Action[] Cases = new Action[] { ''' + calls + ''' };
    public static void Run() { SessionState.SetInt(IndexKey,0); Next(); }
    public static void Next()
    {
        int index=SessionState.GetInt(IndexKey,0);
        if(index==Cases.Length) { EditorApplication.Exit(0); return; }
        SessionState.SetInt(IndexKey,index+1);
        Cases[index]();
    }
}
''', encoding='utf-8')
    (work / 'status-batch-cases.json').write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', action='append', required=True)
    args = parser.parse_args()
    print(prepare_batch(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve(), args.catalog))
