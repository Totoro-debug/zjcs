"""Validate current Rock Emperor status followers against its actual native actor."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_status_graph_batch_validation import prepare_batch, ROOT
from validation_assemblies import stage_runtime_modules


def bind_rock_cast(work, project):
    cases_path = work / 'skill-graph-cases.json'
    cases = json.loads(cases_path.read_bytes())
    case, = [row for row in cases if row['skill_entity'] == 56800]
    fixture = project / 'Assets/Editor' / (case['class_name'] + '.cs')
    source = fixture.read_text('utf-8')
    start = source.index('        var actor=new GameObject("Actor boundary");')
    end = source.index('        var inactive=', start)
    source = source[:start] + '''        var actorAssets=Resources.Load<Zjcs.Offline.ProfessionUI.BattleNativeMonsterAssets>(
            "Combat/NativeMonsters/SkillActors/RockEmperor/catalog");
        var model=Zjcs.Offline.ProfessionUI.BattleNativeMonsterRenderer.Create(actorAssets,3196,host.transform,"3196");
        model.BindOriginalAnimator(actorAssets,3196);model.BindOriginalAttachments(actorAssets,3196);
        var actor=model.EntityRoot.gameObject;var owner=actor.AddComponent<MyEntity>();
        var animator=model.Animator;var animation=actor.AddComponent<AnimationController>();
        animation.myAnimator=animator;animation.CreateOverrideController=true;animation.Init();
''' + source[end:]
    source = source.replace('animator.Update(.02f);', 'model.Advance(.02f);')
    anchor = '            int visible=0;'
    assert source.count(anchor) == 1
    source = source.replace(anchor, '''            var followers=scope.PlayableSlot.GetComponentsInChildren<Zjcs.Official.ProfessionUI.SkeletonRendererFollower>(true);
            if(followers.Length!=6||followers.Any(f=>!ReferenceEquals(f.SkeletonRenderer,model)))
                throw new Exception("Original opening attack followers did not bind to the current actor");
''' + anchor)
    source = source.replace('var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>().Where(r=>r.enabled).ToArray();',
        'var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>().Concat(actor.GetComponentsInChildren<Renderer>()).Where(r=>r.enabled).ToArray();')
    fixture.write_text(source, encoding='utf-8')
    case['fixture_sha256'] = hashlib.sha256(fixture.read_bytes()).hexdigest()
    case['native_actor'] = 3196
    cases_path.write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')


def prepare_rock(work, bind_casts=False):
    project = prepare_batch(work, ['sage-rock-summon-current-status-graphs'])
    proof = json.loads((ROOT / 'assets/reference/battle-animation/'
                       'sage-rock-summon-current-role-views-source-manifest.json').read_bytes())
    if proof['manifest'] != current_version():
        raise ValueError('Use the selected current actor')
    payloads = list(proof['outputs'])
    for row in proof['external_assets']:
        payloads.extend((row['target'], row['target_meta']))
    for row in payloads:
        source = ROOT / row['path']
        if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Current actor payload differs: ' + row['path'])
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime',
                                    ['Zjcs.Offline.ProfessionUI'])
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    fixture = project / 'Assets/Editor/CurrentStatusCase_0.cs'
    source = fixture.read_text('utf-8')
    anchor = 'var unit=new GameObject("Status owner");unit.transform.SetParent(host.transform);'
    assert source.count(anchor) == 1
    source = source.replace(anchor, '''var actorAssets=Resources.Load<Zjcs.Offline.ProfessionUI.BattleNativeMonsterAssets>(
                "Combat/NativeMonsters/SkillActors/RockEmperor/catalog");
            if(!actorAssets||string.IsNullOrEmpty(actorAssets.SourceManifest))throw new Exception("Current actor source differs");
            var model=Zjcs.Offline.ProfessionUI.BattleNativeMonsterRenderer.Create(actorAssets,3196,null,"3196");
            model.BindOriginalAnimator(actorAssets,3196);
            model.BindOriginalAttachments(actorAssets,3196);
            var unit=model.EntityRoot.gameObject;
            var attach=unit.GetComponent<Zjcs.Official.StoryAttachment.AttachAgent>();
            if(!attach||attach.GetBone("MonsterModel_3196")!=model.transform)
                throw new Exception("Original actor model bone is unbound");''')
    anchor = 'for(int i=0;i<30;i++){scope.Tick(0.02f);scope.LateTick();yield return null;}'
    assert source.count(anchor) == 1
    source = source.replace(anchor,
        'for(int i=0;i<30;i++){model.Advance(.02f);scope.Tick(.02f);scope.LateTick();yield return null;}')
    anchor = 'int visible=0;'
    assert source.count(anchor) == 1
    source = source.replace(anchor, '''var followers=scope.PlayableSlot.GetComponentsInChildren<Zjcs.Official.ProfessionUI.SkeletonRendererFollower>(true);
                if(followers.Length!=6||followers.Any(f=>!ReferenceEquals(f.SkeletonRenderer,model)))
                    throw new Exception("Original summon followers did not bind to the current actor");
                int visible=0;''')
    anchor = 'var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>().Where(r=>r.enabled).ToArray();'
    assert source.count(anchor) == 1
    source = source.replace(anchor, '''var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>()
                    .Concat(unit.GetComponentsInChildren<Renderer>()).Where(r=>r.enabled).ToArray();''')
    fixture.write_text(source, encoding='utf-8')
    cases_path = work / 'status-batch-cases.json'
    cases = json.loads(cases_path.read_bytes())
    cases[0]['fixture_sha256'] = hashlib.sha256(fixture.read_bytes()).hexdigest()
    cases_path.write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    (project / 'Assets/Editor/CurrentRockSummonValidation.cs').write_text('''using UnityEditor;
public static class CurrentRockSummonValidation
{
    public static void Run()
    {
        Zjcs.Editor.OfficialSparseShaderVariants.ValidateRockSummonAssets();
        CurrentStatusBatchValidation.Run();
    }
}
''', encoding='utf-8')
    if bind_casts:
        bind_rock_cast(work, project)
    return project


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--casts', action='store_true', help='Also bind the previously staged opening attack fixture')
    args = parser.parse_args()
    print(prepare_rock(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve(), args.casts))
