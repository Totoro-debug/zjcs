"""Stage selected current skill families and verify their restored EC views and casts."""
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


def prepare_skills(work, catalogs=None, skill_entities=None, casts_only=False, override_stacks=None):
    prior_definition = work / 'unity-project/Assets/Editor/ConquerorCheck.asmdef'
    prior_references = set(json.loads(prior_definition.read_bytes())['references']) if prior_definition.exists() else set()
    project = prepare_healing(work)
    shared = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    catalogs = catalogs or ['sage-rock-summon-current-skill-graphs',
                            'flowing-fire-skill-skin-current-skill-graphs']
    cases, modules = [], {'Zjcs.Official.BattleSkillPlayables', 'Zjcs.Official.EntityViewPlayables',
                         'Zjcs.Offline.ProfessionUI'}
    for name in catalogs:
        proof_name = 'skill-native-graph-assets' if name == 'skill-native-graphs' else name
        proof = json.loads((ROOT / 'assets/reference/battle-animation' / (proof_name + '-source-manifest.json')).read_bytes())
        if proof['manifest'] != current_version():
            raise ValueError('Select the fixed current source')
        payloads = list(proof['outputs'])
        for external in proof['external_assets']:
            payloads.extend((external['target'], external['target_meta']))
        for row in payloads:
            source = ROOT / row['path']
            raw = source.read_bytes()
            if hashlib.sha256(raw).hexdigest() != row['sha256']:
                raise ValueError('Current entity payload changed: ' + row['path'])
            target = project / source.relative_to(ROOT / 'unity')
            if target.is_file() and target.stat().st_size == len(raw) and target.read_bytes() == raw:
                continue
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
        managed_ids = {row['entity_id'] for row in proof['current_managed_views']['registrations']}
        rows = {key: row for key, row in rows.items() if key in managed_ids}
        fields = {r['skillEntityId']: r for r in proof.get('verified_reused_view_fields', []) if 'skillEntityId' in r}
        skills = [r['skill_entity_id'] for r in catalog['skills']
                  if skill_entities is None or r['skill_entity_id'] in skill_entities]
        if skill_entities is not None and set(skills) != set(skill_entities):
            raise ValueError('Select current managed skill entities from this catalog')
        combinations = [(skill, stack) for skill in skills for stack in (override_stacks or [None])]
        for skill_index, (skill_id, status_stack) in enumerate(combinations):
            row = rows[skill_id]
            class_name = 'CurrentSkillGraphCase_' + str(len(cases))
            selected = rows if skill_index == 0 and not casts_only else {skill_id: row}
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
            case_id = str(skill_id) + ('' if status_stack is None else '-stack' + str(status_stack))
            for old, new in [('CurrentHealingSkillGraphValidation', class_name),
                             ('CurrentHealingContainer', class_name + 'Container'),
                             ('ClassId=>12050;', 'ClassId=>' + str(skill_id) + ';'),
                             ('healing-skill-result.json', 'skill-graph-' + case_id + '-result.json'),
                             ('current-healing-skill.png', 'skill-graph-' + case_id + '.png'),
                             ('EditorApplication.Exit(0);', 'CurrentSkillGraphBatchValidation.Next();'),
                             ('\\"entities\\":3', '\\"entities\\":' + str(len(selected)))]:
                if old not in source:
                    raise ValueError('Review changed shared cast fixture: ' + old)
                source = source.replace(old, new)
            if status_stack is not None:
                source = configure_override_case(source, proof, skill_id, status_stack)
            visual = bool(row['playables'])
            start = source.index('            if(started<4)')
            stop = source.index('            skill.Interrupt();', start)
            render = source[start:stop]
            render = render.replace('if(started<4)', 'if(started<1)')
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
                ('if(i>=10&&started>=1&&scope.PlayableSlot.GetComponentsInChildren<ParticleSystem>().Length>0)break;' if visual else '') + '}')
            fixture = project / 'Assets/Editor' / (class_name + '.cs')
            fixture.write_text(source, encoding='utf-8')
            cases.append(dict(catalog=name, skill_entity=skill_id, imported_entities=sorted(selected),
                class_name=class_name, expect_visuals=visual, fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                status_stack=status_stack, result='skill-graph-' + case_id + '-result.json', image='skill-graph-' + case_id + '.png'))
    selected_modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', sorted(modules))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | selected_modules | prior_references | {'Unity.Newtonsoft.Json'})
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    calls = ','.join(row['class_name'] + '.Run' for row in cases)
    (project / 'Assets/Editor/CurrentSkillGraphBatchValidation.cs').write_text('''using System;
using UnityEditor;
public static class CurrentSkillGraphBatchValidation
{
    const string Key="CurrentSkillGraphBatchValidation.Index";
    static readonly Action[] Cases=new Action[]{''' + calls + '''};
    public static void Run(){SessionState.SetInt(Key,0);Next();}
    public static void Next(){int i=SessionState.GetInt(Key,0);if(i==Cases.Length){EditorApplication.Exit(0);return;}
        SessionState.SetInt(Key,i+1);Cases[i]();}
}
''', encoding='utf-8')
    (work / 'skill-graph-cases.json').write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


def configure_override_case(source, proof, skill_id, stack):
    registration, = (row for row in proof['current_managed_views']['registrations'] if row['entity_id'] == skill_id)
    override, = (row['data'] for row in registration['fields']['references']['RefIds']
                  if row['type']['class'] == 'ECPlayableOverrideView')
    info, = (row for row in override['mOverrideInfos'] if row['Tag'] == 'myPlayablePrefab')
    pointer = info['Playables'][min(stack, len(info['Playables']) - 1)]
    targets = {row['native']['path'] for row in proof['current_managed_views']['pointers']
               if row['entity_id'] == skill_id and int(row['source']['path_id']) == pointer['m_PathID']}
    target, = targets
    relative = target.split('/native-export/ExportedProject/Assets/', 1)[1]
    resource = 'Combat/SkillGraphs/' + Path(relative).with_suffix('').as_posix()
    if stack < 0 or override['mStatusId'] <= 0:
        raise ValueError('Select an actual native stack variant')
    source = source.replace('private sealed class Services : IFightSkillViewServices',
                            'private sealed class Services : IFightSkillViewServices, IFightPlayableOverrideStatusServices')
    source = source.replace('public MyEntity Actor;',
        'public MyEntity Actor; public FightHitSourceStatusAgent GetSourceStatusAgent(MyEntity source)=>new OverrideAgent();')
    definitions = '''    private sealed class OverrideData : ECViewEntityData
    {
        public override int ClassId=>''' + str(override['mStatusId']) + ''';
        public override EcEntityIdentifier Id=>new EcEntityIdentifier(9,1);
        public override T GetComponent<T>()=>default;
    }
    private sealed class OverrideStatus : FightHitSourceStatus
    {
        public override ECViewEntityData Entity {get;}=new OverrideData();
        public override int StackedCount=>''' + str(stack) + ''';
    }
    private sealed class OverrideAgent : FightHitSourceStatusAgent
    {
        public override IDictionary<int,int> StatusToShareStack {get;}=new Dictionary<int,int>();
        public override IDictionary<EcEntityIdentifier,FightHitSourceStatus> ApplyStatusDict {get;}=
            new Dictionary<EcEntityIdentifier,FightHitSourceStatus>{{new EcEntityIdentifier(9,1),new OverrideStatus()}};
    }
'''
    source = source.replace('    private static IEnumerator Steps()', definitions + '    private static IEnumerator Steps()')
    source = source.replace('int started=0;scope.NativePlayableStarted+=(prefab,playable)=>started++;',
        'int started=0;bool variantStarted=false;var expectedVariant=Resources.Load<GameObject>(' + json.dumps(resource) + ');'
        'if(!expectedVariant)throw new Exception("Native stack variant is missing");'
        'scope.NativePlayableStarted+=(prefab,playable)=>{started++;if(prefab==expectedVariant)variantStarted=true;};')
    needle = 'view.MyPlayableManager=scope;view.ViewServices=new Services { Actor=owner };'
    assert source.count(needle) == 1
    source = source.replace(needle, needle + '''
            var overrides=driver.GetView<ECPlayableOverrideView>();
            if(overrides==null)throw new Exception("Current override view did not deserialize");
            overrides.ViewServices=view.ViewServices;overrides.StatusServices=(Services)view.ViewServices;
            ((IECView)overrides).Init(bridge);((IECView)overrides).Load(data,false);''')
    source = source.replace('            if(started<4)',
        '            if(!variantStarted)throw new Exception("The original stack-selected variant did not start");\n            if(started<4)')
    source = source.replace('((IECView)view).Unload();', '((IECView)view).Unload();((IECView)overrides).Unload();')
    return source


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', action='append')
    parser.add_argument('--skill-entity', action='append', type=int)
    parser.add_argument('--casts-only', action='store_true')
    parser.add_argument('--override-stack', action='append', type=int)
    args = parser.parse_args()
    print(prepare_skills(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve(), args.catalog,
                        args.skill_entity, args.casts_only, args.override_stack))
