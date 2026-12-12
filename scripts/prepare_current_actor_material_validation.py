"""Stage native actor material binding checks in an owned Unity fixture project."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare_materials(work):
    project = work / 'unity-project'
    if not (work / '.zjcs-validation.json').is_file() or not (project / 'Assets/Editor/ConquerorCheck.asmdef').is_file():
        raise ValueError('Prepare an owned current graph validation project first')
    inputs = []

    def copy(source, relative=None, expected=None):
        raw = source.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError('Verified actor material input differs: ' + str(source))
        target = project / (relative or source.relative_to(ROOT / 'unity'))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        inputs.append(dict(path=source.relative_to(ROOT).as_posix(), sha256=digest))

    for name in ('sage-rock-summon', 'sage-voodoo-doll'):
        proof = json.loads((ROOT / 'assets/reference/battle-animation' /
                            (name + '-current-role-views-source-manifest.json')).read_bytes())
        if proof['manifest'] != current_version():
            raise ValueError('Use current actor payloads')
        payloads = list(proof['outputs'])
        for row in proof['external_assets']:
            payloads.extend((row['target'], row['target_meta']))
        for row in payloads:
            copy(ROOT / row['path'], expected=row['sha256'])
    for relative in (
        'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceConfig.asset',
        'Assets/Official/ProfessionUI/WeaponTextureLoader/appearance-asset-manager-config.asset',
        'Assets/Game/Resources/Combat/actor-material-bindings.json',
    ):
        for suffix in ('', '.meta'):
            copy(ROOT / 'unity' / (relative + suffix))
    # These are the production bridge sources, compiled intact in the Editor
    # fixture assembly so their internal material lifecycle can be exercised.
    for name in ('OfficialBattleMonsterAppearance.cs', 'OfficialBattleActorMaterialBinding.cs'):
        copy(ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat' / name,
             Path('Assets/Editor') / name)
    copy(ROOT / 'scripts/fixtures/current_actor_material_validation.cs',
         Path('Assets/Editor/current_actor_material_validation.cs'))
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Offline.ProfessionUI'])
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules)
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    (work / 'actor-material-inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_materials(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
