"""Stage current Conqueror casts and verify the actual restored entity view bindings."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from prepare_current_healing_skill_graph_validation import prepare_healing, ROOT
from validation_assemblies import stage_runtime_modules


def expected_set(resources):
    return 'new GameObject[]{' + ','.join('Resources.Load<GameObject>(' + json.dumps(r) + ')'
                                         for r in resources) + '}'


def prepare_skills(work):
    project = prepare_healing(work)
    shared = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    catalogs = [('conqueror-current-skill-graphs', [12090, 12093, 12094, 12100]),
                ('conqueror-passive-current-skill-graphs', [11150, 12030, 13170]),
                ('profession-current-graphs', [11570])]
    cases, modules = [], set()
    for name, skills in catalogs:
        proof = json.loads((ROOT / 'assets/reference/battle-animation' / (name + '-source-manifest.json')).read_bytes())
        if proof['manifest'] != current_version():
            raise ValueError('Select the fixed current source')
        payloads = list(proof['outputs'])
        for external in proof['external_assets']:
            payloads.extend((external['target'], external['target_meta']))
        for row in payloads:
            source = ROOT / row['path']
            if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError('Current entity payload changed: ' + row['path'])
            target = project / source.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        for row in proof['application']:
            if not row.get('migrated', {}).get('path', '').endswith('.cs'):
                continue
            folder = (ROOT / row['migrated']['path']).parent
            while folder.is_relative_to(ROOT / 'unity/Assets/Game/Runtime'):
                definitions = list(folder.glob('*.asmdef'))
                if definitions:
                    modules.add(json.loads(definitions[0].read_bytes())['name'])
                    break
                folder = folder.parent
        catalog = json.loads((ROOT / 'unity/Assets/Game/Resources/Combat' / (name + '.json')).read_bytes())
        rows = {}
        for group, key, view_type in [('skills', 'skill_entity_id', 'ECFightSkillView'),
                                     ('hits', 'hit_entity_id', 'ECFightHitView'),
                                     ('damages', 'damage_entity_id', 'ECFightDamageView'),
                                     ('moves', 'action_entity_id', 'ECFightActionSkillMoveView')]:
            for row in catalog.get(group, []):
                rows[row[key]] = dict(row, view_type=view_type)
        if name == 'profession-current-graphs':
            for row, view_type in zip(sorted(proof['auxiliary_entities'], key=lambda r: r['id']),
                                      ['ECFightSkillView', 'ECFightHitView', 'ECFightDamageView']):
                rows[row['id']] = dict(entity_resource=row['resource'], view_type=view_type, playables=[], flags={})
            rows[11570]['playables'] = [dict(resource='Combat/ProfessionGraphs/Prefabs/EcEntity/Fight/FightSkill/11570/playable11570')]
            rows[11572]['flags'] = dict(myHideDamage=False, myShowZeroDamage=False)
        fields = {r['skillEntityId']: r for r in proof.get('verified_reused_view_fields', []) if 'skillEntityId' in r}
        for skill_index, skill_id in enumerate(skills):
            row = rows[skill_id]
            class_name = 'CurrentConquerorCastCase_' + str(len(cases))
            selected = rows if skill_index == 0 else {skill_id: row}
            resources = {key: value['entity_resource'] for key, value in selected.items()}
            resource_map = 'new Dictionary<int,string>{' + ','.join('{' + str(k) + ',' + json.dumps(v) + '}' for k, v in resources.items()) + '}'
            checks = ['var skillObject=Load(' + str(skill_id) + ');',
                      'var driver=skillObject.GetComponentInChildren<ECViewDriver>(true);',
                      'var view=driver.GetView<ECFightSkillView>();']
            for entity, value in selected.items():
                var = 'view' if entity == skill_id else 'view_' + str(entity)
                if entity != skill_id:
                    checks.append('var ' + var + '=Load(' + str(entity) + ').GetComponentInChildren<ECViewDriver>(true).GetView<' + value['view_type'] + '>();')
                refs = 'refs_' + str(entity)
                expected = expected_set([r['resource'] for r in value['playables']])
                checks.extend(['if(' + var + '==null)throw new Exception("Current entity view missing: ' + str(entity) + '");',
                               'var ' + refs + '=new HashSet<GameObject>();' + var + '.TryGetPlayables(ref ' + refs + ');',
                               'var expected_' + str(entity) + '=' + expected + ';',
                               'if(expected_' + str(entity) + '.Any(p=>!p)||!' + refs + '.SetEquals(expected_' + str(entity) + '))throw new Exception("Current view references differ: ' + str(entity) + '");'])
                if value['view_type'] == 'ECFightDamageView':
                    flags = value['flags']
                    checks.append('if(' + var + '.HideDamage!=' + str(flags['myHideDamage']).lower() + '||' + var + '.ShowZeroDamage!=' + str(flags['myShowZeroDamage']).lower() + ')throw new Exception("Current damage display flags differ: ' + str(entity) + '");')
                if value['view_type'] == 'ECFightSkillView':
                    flags = fields.get(entity, dict(showSkillReplay=True))
                    checks.append('if(' + var + '.ShowSkillReplay!=' + str(flags['showSkillReplay']).lower() + ')throw new Exception("Current replay flag differs: ' + str(entity) + '");')
            begin = shared.index('        var skillObject=Load(12050);')
            end = shared.index('        var data=new Data();', begin)
            source = shared[:begin] + '        ' + '\n        '.join(checks) + '\n' + shared[end:]
            source = source.replace('var prefab=Resources.Load<GameObject>(Prefix+id);',
                                    'var entityResources=' + resource_map + ';var prefab=Resources.Load<GameObject>(entityResources[id]);')
            for old, new in [('CurrentHealingSkillGraphValidation', class_name),
                             ('CurrentHealingContainer', class_name + 'Container'),
                             ('ClassId=>12050;', 'ClassId=>' + str(skill_id) + ';'),
                             ('healing-skill-result.json', 'conqueror-cast-' + str(skill_id) + '-result.json'),
                             ('current-healing-skill.png', 'conqueror-cast-' + str(skill_id) + '.png'),
                             ('EditorApplication.Exit(0);', 'CurrentConquerorCastBatchValidation.Next();'),
                             ('\\"entities\\":3', '\\"entities\\":' + str(len(selected)))]:
                if old not in source:
                    raise ValueError('Review changed shared cast fixture: ' + old)
                source = source.replace(old, new)
            visual = bool(row['playables'])
            start = source.index('            if(started<4)')
            stop = source.index('            skill.Interrupt();', start)
            render = source[start:stop]
            render = render.replace('if(started<4)', 'if(started<3)')
            render = render.replace('int visible=image.GetPixels32()', 'visible=image.GetPixels32()')
            clip_start = render.index('            var applied=')
            clip_end = render.index('            var particles=', clip_start)
            render = render[:clip_start] + '''            var clips=scope.PlayableSlot.GetComponentsInChildren<MyPlayableOverrideAnimator>(true);
            if(clips.Any(p=>!p.OverrideClip||p.OverrideClip.length<=0))
                throw new Exception("Current cast has an invalid native animation clip");
            if(clips.Length>0&&!clips.Any(p=>p.OverrideClip==
                ((AnimatorOverrideController)animation.RuntimeAnimatorController)["Skill"]))
                throw new Exception("Current native override clip did not bind to its actor");
''' + render[clip_end:]
            source = source[:start] + '            int visible=0;\n' + (render if visual else
                '            if(started!=0)throw new Exception("Original nonvisual cast gained a playable");\n') + source[stop:]
            source = source.replace('for(int i=0;i<20;i++){scope.Tick(.02f);scope.LateTick();animator.Update(.02f);yield return null;}',
                'for(int i=0;i<' + ('80' if visual else '20') + ';i++){scope.Tick(.02f);scope.LateTick();animator.Update(.02f);yield return null;' +
                ('if(i>=10&&started>=3&&scope.PlayableSlot.GetComponentsInChildren<ParticleSystem>().Length>0)break;' if visual else '') + '}')
            fixture = project / 'Assets/Editor' / (class_name + '.cs')
            fixture.write_text(source, encoding='utf-8')
            cases.append(dict(catalog=name, skill_entity=skill_id, imported_entities=sorted(selected),
                class_name=class_name, expect_visuals=visual, fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                result='conqueror-cast-' + str(skill_id) + '-result.json', image='conqueror-cast-' + str(skill_id) + '.png'))
    selected_modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', sorted(modules))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | selected_modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    movement = ROOT / 'scripts/fixtures/current_conqueror_move_graph_validation.cs'
    shutil.copy2(movement, project / 'Assets/Editor' / movement.name)
    cases.append(dict(catalog='conqueror-current-skill-graphs', action_entity=12103,
        imported_entities=[12103], class_name='CurrentConquerorMoveGraphValidation', expect_visuals=False,
        fixture_sha256=hashlib.sha256(movement.read_bytes()).hexdigest(),
        result='conqueror-move-12103-result.json'))
    calls = ','.join(row['class_name'] + '.Run' for row in cases)
    (project / 'Assets/Editor/CurrentConquerorCastBatchValidation.cs').write_text('''using System;
using UnityEditor;
public static class CurrentConquerorCastBatchValidation
{
    const string Key="CurrentConquerorCastBatchValidation.Index";
    static readonly Action[] Cases=new Action[]{''' + calls + '''};
    public static void Run(){SessionState.SetInt(Key,0);Next();}
    public static void Next(){int i=SessionState.GetInt(Key,0);if(i==Cases.Length){EditorApplication.Exit(0);return;}
        SessionState.SetInt(Key,i+1);Cases[i]();}
}
''', encoding='utf-8')
    (work / 'conqueror-cast-cases.json').write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_skills(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
