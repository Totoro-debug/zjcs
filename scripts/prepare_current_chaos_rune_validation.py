"""Exercise current Chaos Rune cast and all serialized damage-effect bindings."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_healing_skill_graph_validation import prepare_healing, ROOT
from validation_assemblies import stage_runtime_modules


def prepare_chaos(work):
    project = prepare_healing(work)
    name = 'chaos-rune-current-skill-graphs'
    proof = json.loads((ROOT / 'assets/reference/battle-animation' / (name + '-source-manifest.json')).read_bytes())
    catalog = json.loads((ROOT / 'unity/Assets/Game/Resources/Combat' / (name + '.json')).read_bytes())
    if proof['manifest'] != current_version() or catalog['manifest'] != proof['manifest']:
        raise ValueError('Chaos Rune must use the selected current source')
    payloads = list(proof['outputs'])
    for row in proof['external_assets']:
        payloads.extend((row['target'], row['target_meta']))
    for row in payloads:
        path = ROOT / row['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Current Chaos Rune dependency changed: ' + row['path'])
        target = project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ('Zjcs.Official.StoryAttachment',))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    resources = [row['resource'] for row in catalog['damages'][0]['playables']]
    expected = ','.join('Resources.Load<GameObject>(' + json.dumps(r) + ')' for r in resources)
    source = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    replacements = {
        'CurrentHealingSkillGraphValidation': 'CurrentChaosRuneValidation',
        'CurrentHealingContainer': 'CurrentChaosRuneContainer',
        'SageSummonRestorationSkillGraphs': 'ChaosRuneSkillGraphs',
        '12050': '11380', '12051': '11381', '12052': '11382',
        'healing-skill-result.json': 'chaos-rune-result.json',
        'current-healing-skill.png': 'chaos-rune.png',
        'refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);':
            'refs.Clear();hit.TryGetPlayables(ref refs);\n'
            '        if(refs.Count!=0)throw new Exception("Original Chaos Rune hit should have no playable");\n'
            '        damage.TryGetPlayables(ref refs);\n'
            '        var expectedDamage=new HashSet<GameObject> { ' + expected + ' };\n'
            '        if(expectedDamage.Contains(null)||!refs.SetEquals(expectedDamage))\n'
            '            throw new Exception("Current Chaos Rune damage-effect references differ");refs.Clear();',
        'i<20': 'i<35',
    }
    for old, new in replacements.items():
        if old not in source:
            raise ValueError('Review changed shared cast fixture: ' + old)
        source = source.replace(old, new)
    (project / 'Assets/Editor/CurrentChaosRuneValidation.cs').write_text(source, encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_chaos(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
