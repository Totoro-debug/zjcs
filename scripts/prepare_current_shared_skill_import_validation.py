"""Stage current shared skill assets and original managed fields for Unity import checks."""
from official_source import current_version
import hashlib
import json
import os
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from validation_workspace import validation_root


def prepare(work):
    work = work.resolve()
    assert work.parent == validation_root() and (work / '.zjcs-validation.json').is_file()
    project = work / 'unity-project'
    receipt = ROOT / 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json'
    proof = json.loads(receipt.read_bytes())
    assert proof['manifest'] == current_version()
    assets = ROOT / 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs'
    native = ROOT / '.tools/source-packages/current/native-conversion/native-export/ExportedProject/Assets'
    payloads = list(proof['outputs'])
    for row in proof.get('external_assets', []):
        payloads.extend([row['target'], row['target_meta']])
    for ordinal, row in enumerate(payloads):
        source = ROOT / row['path']
        assert hashlib.sha256(source.read_bytes()).hexdigest() == row['sha256'], source
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if ordinal and ordinal % 4096 == 0:
            print('Staged current shared skill payloads:', ordinal, flush=True)
    modules = {'Zjcs.Official.BattleSkillPlayables', 'Zjcs.Official.EntityViewPlayables'}
    for row in proof['application']:
        path = row.get('migrated', {}).get('path', '')
        if not path.endswith('.cs'):
            continue
        folder = (ROOT / path).parent
        while folder.is_relative_to(ROOT / 'unity/Assets/Game/Runtime'):
            definitions = list(folder.glob('*.asmdef'))
            if definitions:
                modules.add(json.loads(definitions[0].read_bytes())['name'])
                break
            folder = folder.parent
    selected = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', sorted(modules))
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | selected | {'Unity.Newtonsoft.Json'})
    definition.write_bytes((json.dumps(assembly, indent=2) + '\n').encode('utf-8'))
    bindings = {}
    for pointer in proof['current_managed_views']['pointers']:
        key = pointer['entity_id'], int(pointer['source']['path_id'])
        target = assets / (ROOT / pointer['native']['path']).relative_to(native)
        path = target.relative_to(ROOT / 'unity').as_posix()
        assert key not in bindings or bindings[key] == path, ('Ambiguous original managed pointer', key)
        bindings[key] = path
    cases = []
    for row in proof['current_managed_views']['registrations']:
        target = assets / (ROOT / row['native']['path']).relative_to(native)
        cases.append(dict(entity_id=row['entity_id'], prefab=target.relative_to(ROOT / 'unity').as_posix(),
            original=row['fields'], pointers=[dict(path_id=path_id, prefab=path)
                for (entity, path_id), path in bindings.items() if entity == row['entity_id']]))
    legacy = proof.get('restored_apk_hit_fields', {})
    for row in legacy.get('records', []):
        target = assets / (ROOT / row['native']['path']).relative_to(native)
        cases.append(dict(entity_id=row['entity_id'], prefab=target.relative_to(ROOT / 'unity').as_posix(),
            component_class='MyFightHitFixed', original={key: value for key, value in row['fields'].items() if not key.startswith('m_')},
            pointers=[dict(path_id=int(pointer['source']['path_id']), prefab=(assets /
                (ROOT / pointer['native']['path']).relative_to(native)).relative_to(ROOT / 'unity').as_posix())
                for pointer in legacy['pointers'] if pointer['entity_id'] == row['entity_id']]))
    (work / 'shared-skill-import-cases.json').write_bytes((json.dumps(cases, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    shutil.copy2(ROOT / 'scripts/fixtures/current_shared_skill_import_validation.cs',
                 project / 'Assets/Editor/CurrentSharedSkillImportValidation.cs')
    print('Staged original current skill managed fields:', len(cases), flush=True)
    return project


if __name__ == '__main__':
    print(prepare(Path(os.environ['ZJCS_VALIDATION_DIR'])))
