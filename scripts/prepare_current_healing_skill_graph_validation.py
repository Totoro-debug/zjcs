"""Stage the current healing entity chain and its actual native dependencies."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from prepare_current_conqueror_graph_validation import prepare, ROOT
from validation_assemblies import stage_runtime_modules


def prepare_healing(work):
    project = prepare(work, 'sage-summon-restoration-current-status-graphs', False)
    receipt = json.loads((ROOT / 'assets/reference/battle-animation/'
                         'sage-summon-restoration-current-skill-graphs-source-manifest.json').read_bytes())
    if receipt['manifest'] != current_version():
        raise ValueError('Healing graph must use the selected current source')
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', (
        'Zjcs.Official.StorySounds', 'Zjcs.Official.StoryAnimation'))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    payloads = list(receipt['outputs'])
    for row in receipt['external_assets']:
        payloads.extend((row['target'], row['target_meta']))
    for row in payloads:
        path = ROOT / row['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Current healing dependency changed: ' + row['path'])
        target = project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    shutil.copy2(ROOT / 'scripts/fixtures/current_healing_skill_graph_validation.cs',
                 project / 'Assets/Editor/CurrentHealingSkillGraphValidation.cs')
    return project


if __name__ == '__main__':
    print(prepare_healing(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
