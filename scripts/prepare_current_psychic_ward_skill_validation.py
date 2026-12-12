"""Probe current ward cast and hit graphs with explicit actor and hit boundaries."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_healing_skill_graph_validation import prepare_healing, ROOT


def prepare_ward(work):
    project = prepare_healing(work)
    receipt = json.loads((ROOT / 'assets/reference/battle-animation/'
                         'sage-psychic-ward-current-skill-graphs-source-manifest.json').read_bytes())
    if receipt['manifest'] != current_version():
        raise ValueError('Ward graph must use the selected current source')
    payloads = list(receipt['outputs'])
    for row in receipt['external_assets']:
        payloads.extend((row['target'], row['target_meta']))
    for row in payloads:
        source = ROOT / row['path']
        if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Current ward dependency changed: ' + row['path'])
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    source = (ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs').read_text('utf-8-sig')
    replacements = {
        'CurrentHealingSkillGraphValidation': 'CurrentWardSkillGraphValidation',
        'CurrentHealingContainer': 'CurrentWardContainer',
        'SageSummonRestorationSkillGraphs': 'SagePsychicWardGraphs',
        '12050': '11760', '12051': '11761', '12052': '11762',
        'healing-skill-result.json': 'ward-skill-result.json',
        'current-healing-skill.png': 'current-ward-skill.png',
        'refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);':
            'refs.Clear();hit.TryGetPlayables(ref refs);\n'
            '        if(refs.Count!=1||refs.Single()!=Resources.Load<GameObject>(Prefix+"playable11761"))\n'
            '            throw new Exception("Current ward hit lost its original playable");\n'
            '        var hitPrefab=refs.Single();refs.Clear();damage.TryGetPlayables(ref refs);',
        '||!damage.ShowZeroDamage||': '||damage.ShowZeroDamage||',
        '((IECView)view).Init(bridge);((IECView)view).Load(data,false);':
            '((IECView)view).Init(bridge);((IECView)view).Load(data,false);\n'
            '            // The shared hit clock is a boundary here; use the actual\n'
            '            // deserialized hit view reference with the production manager.\n'
            '            var hitHandle=scope.Play(hitPrefab,hitObject,hitObject);',
        'if(started<4)': 'if(started<5)',
        'skill.Interrupt();for': 'skill.Interrupt();scope.Stop(hitHandle,true);for',
    }
    for old, new in replacements.items():
        if old not in source:
            raise ValueError('Review changed shared resource fixture: ' + old)
        source = source.replace(old, new)
    (project / 'Assets/Editor/CurrentWardSkillGraphValidation.cs').write_text(source, encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_ward(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
