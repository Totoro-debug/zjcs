"""Stage selected current Sage casts using the production EC view and native leaves."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_healing_skill_graph_validation import prepare_healing, ROOT
from validation_assemblies import stage_runtime_modules


def prepare_cast(work, name):
    project = prepare_healing(work)
    family, entity = {'heavenly-rain': ('HeavenlyRainGraphs', 12020),
                      'sage-dark-blast': ('SageDarkBlastGraphs', 12120)}[name]
    receipt = json.loads((ROOT / 'assets/reference/battle-animation' /
        (name + '-current-skill-graphs-source-manifest.json')).read_bytes())
    if receipt['manifest'] != current_version():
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
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ('Zjcs.Official.StoryAttachment',))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    source = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    replacements = {
        'CurrentHealingSkillGraphValidation': 'CurrentSageCastValidation',
        'CurrentHealingContainer': 'CurrentSageCastContainer',
        'SageSummonRestorationSkillGraphs': family,
        '12050': str(entity), '12051': str(entity + 1), '12052': str(entity + 2),
        'healing-skill-result.json': name + '-result.json',
        'current-healing-skill.png': name + '.png',
    }
    if name == 'heavenly-rain':
        replacements.update({
            'refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);':
                'refs.Clear();hit.TryGetPlayables(ref refs);\n'
                '        if(refs.Count!=0)throw new Exception("Original rain hit should have no playable");\n'
                '        damage.TryGetPlayables(ref refs);\n'
                '        if(refs.Count!=1||refs.Single()!=Resources.Load<GameObject>(Prefix+"playable12021"))\n'
                '            throw new Exception("Current rain damage lost its original impact");\n'
                '        var impactPrefab=refs.Single();refs.Clear();',
            '||!damage.ShowZeroDamage||': '||damage.ShowZeroDamage||',
            '((IECView)view).Init(bridge);((IECView)view).Load(data,false);':
                '((IECView)view).Init(bridge);((IECView)view).Load(data,false);\n'
                '            // Damage settlement is supplied by the fixture boundary.\n'
                '            var impactHandle=scope.Play(impactPrefab,actor,actor);',
            'skill.Interrupt();for': 'skill.Interrupt();scope.Stop(impactHandle,true);for',
        })
    else:
        replacements.update({
            ';var damageObject=Load(12122)': '',
            '        var damage=damageObject.GetComponentInChildren<ECViewDriver>(true).GetView<ECFightDamageView>();\n': '',
            'view==null||hit==null||damage==null': 'view==null||hit==null',
            'refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);':
                'refs.Clear();hit.TryGetPlayables(ref refs);',
            'refs.Count!=0||damage.HideDamage||!damage.ShowZeroDamage||!view.ShowSkillReplay':
                'refs.Count!=0||!view.ShowSkillReplay',
            'i<20': 'i<45',
            '\\"entities\\":3': '\\"entities\\":2',
        })
    for old, new in replacements.items():
        if old not in source:
            raise ValueError('Review changed shared cast fixture: ' + old)
        source = source.replace(old, new)
    (project / 'Assets/Editor/CurrentSageCastValidation.cs').write_text(source, encoding='utf-8')
    return project


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', choices=('heavenly-rain', 'sage-dark-blast'))
    args = parser.parse_args()
    print(prepare_cast(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve(), args.name))
