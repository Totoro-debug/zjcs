"""Stage current fire-core and fire-life EC casts with their native dependencies."""
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_healing_skill_graph_validation import prepare_healing, ROOT
from validation_assemblies import stage_runtime_modules


def prepare_casts(work):
    project = prepare_healing(work)
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime',
                                   ('Zjcs.Official.StoryAttachment',))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    shared = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    cases = []
    for index, (name, family, entity) in enumerate((('fire-core', 'FireCoreSkillGraphs', 10540),
                                                 ('fire-life', 'FireLifeGraphs', 12040))):
        receipt = json.loads((ROOT / 'assets/reference/battle-animation' /
            (name + '-current-skill-graphs-source-manifest.json')).read_bytes())
        if receipt['manifest'] != '911_156995':
            raise ValueError('Cast must use the selected current source')
        payloads = list(receipt['outputs'])
        for external in receipt['external_assets']:
            payloads.extend((external['target'], external['target_meta']))
        for row in payloads:
            source = ROOT / row['path']
            if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError('Current cast dependency changed: ' + row['path'])
            target = project / source.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        class_name = 'CurrentFireCastCase_' + str(index)
        replacements = {
            'CurrentHealingSkillGraphValidation': class_name,
            'CurrentHealingContainer': class_name + 'Container',
            'SageSummonRestorationSkillGraphs': family,
            '12050': str(entity), '12051': str(entity + 1), '12052': str(entity + 2),
            'healing-skill-result.json': name + '-result.json',
            'current-healing-skill.png': name + '.png',
            'EditorApplication.Exit(0);': 'CurrentFireCastBatchValidation.Next();',
        }
        source = shared
        for old, new in replacements.items():
            if old not in source:
                raise ValueError('Review changed shared cast fixture: ' + old)
            source = source.replace(old, new)
        if name == 'fire-core':
            replacements = {
                ';var damageObject=Load(10542)': '',
                '        var damage=damageObject.GetComponentInChildren<ECViewDriver>(true).GetView<ECFightDamageView>();\n': '',
                'view==null||hit==null||damage==null': 'view==null||hit==null',
                'refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);':
                    'refs.Clear();hit.TryGetPlayables(ref refs);',
                'refs.Count!=0||damage.HideDamage||!damage.ShowZeroDamage||!view.ShowSkillReplay':
                    'refs.Count!=0||!view.ShowSkillReplay',
                'started<4': 'started<3',
                '''var applied=scope.PlayableSlot.GetComponentsInChildren<MyPlayableOverrideAnimator>(true).Single();
            if(!applied.OverrideClip||applied.OverrideClip.length<=0||
                ((AnimatorOverrideController)animation.RuntimeAnimatorController)["Skill"]!=applied.OverrideClip)
                throw new Exception("Current native override clip failed to bind");''':
                    '''if(scope.PlayableSlot.GetComponentsInChildren<MyPlayableOverrideAnimator>(true).Length!=0)
                throw new Exception("Original fire-core graph unexpectedly overrides actor animation");''',
                '\\"entities\\":3': '\\"entities\\":2',
            }
            for old, new in replacements.items():
                if old not in source:
                    raise ValueError('Review changed fire-core boundary: ' + old)
                source = source.replace(old, new)
        fixture = project / 'Assets/Editor' / (class_name + '.cs')
        fixture.write_text(source, encoding='utf-8')
        cases.append(dict(catalog=name + '-current-skill-graphs', class_name=class_name,
                          result=name + '-result.json', image=name + '.png',
                          fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest()))
    calls = ', '.join(row['class_name'] + '.Run' for row in cases)
    (project / 'Assets/Editor/CurrentFireCastBatchValidation.cs').write_text('''using System;
using UnityEditor;
public static class CurrentFireCastBatchValidation
{
    private const string IndexKey="CurrentFireCastBatchValidation.Index";
    private static readonly Action[] Cases=new Action[] { ''' + calls + ''' };
    public static void Run(){SessionState.SetInt(IndexKey,0);Next();}
    public static void Next()
    {
        int index=SessionState.GetInt(IndexKey,0);
        if(index==Cases.Length){EditorApplication.Exit(0);return;}
        SessionState.SetInt(IndexKey,index+1);Cases[index]();
    }
}
''', encoding='utf-8')
    (work / 'fire-cast-cases.json').write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_casts(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
