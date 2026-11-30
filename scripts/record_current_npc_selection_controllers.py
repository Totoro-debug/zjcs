"""Record verified selector controllers without installing an unbound window."""
import argparse
import json
import os
import uuid
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from verify_current_npc_selection_controllers import verify


def record(work):
    work = work_directory(work)
    base = ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI'
    code = verify(base)
    inputs_path = work / 'current-npc-selection-rules-inputs.json'
    inputs = json.loads(inputs_path.read_bytes())
    result = work / 'current-npc-selection-rules-result.json'
    log = work / 'current-npc-selection-rules-final.log'
    if json.loads(result.read_bytes()).get('passed') is not True:
        raise ValueError('Pass the current selector rule checks')
    text = log.read_text('utf-8-sig')
    if 'CURRENT_NPC_SELECTION_RULES_PASSED' not in text or 'error CS' in text:
        raise ValueError('Require the completed isolated native serialization and rule checks')
    for row in (inputs['generator'], inputs['runner'], inputs['compiled_runner'], inputs['assembly'],
                inputs['native'], *inputs['outputs']):
        if identity(ROOT / row['path']) != row:
            raise ValueError('Changed validated selector input: ' + row['path'])
    if inputs['runner']['sha256'] != inputs['compiled_runner']['sha256']:
        raise ValueError('Compile the exact rule fixture')
    for pair in inputs['runtime']:
        if pair['source']['sha256'] != pair['compiled']['sha256']:
            raise ValueError('Compile the actual installed selector code')
        for row in pair.values():
            if identity(ROOT / row['path']) != row:
                raise ValueError('Changed validated selector runtime: ' + row['path'])
    names = ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem', 'SkillPanelMismatchRedDotItem',
             'NpcSelectionServices', 'Profession', 'EquipPos')
    outputs = [identity(base / (name + suffix)) for name in names for suffix in ('.cs', '.cs.meta')]
    proof = dict(manifest=code['manifest'], apk_sha256=code['apk_sha256'],
        generator=identity(Path(__file__).resolve()), code=code,
        source_generator=identity(ROOT / 'scripts/prepare_current_npc_selection_controllers.py'),
        native_generator=identity(ROOT / 'scripts/prepare_current_npc_selection_native.py'),
        validation_inputs=identity(inputs_path), validation_result=identity(result), runtime_log=identity(log),
        installed_outputs=outputs,
        scope='All original current selector and item methods are retained through explicit local dependency interfaces. Only the online assist-update request is replaced by a save-success callback, followed by the original confirmation callback and close. Current Profession and EquipPos enums are retained. The isolated Unity check imports both full current native prefabs, verifies the scroll-to-item reference and all eight mismatch components, and checks selection maximum/order/count, failed/successful save, cancel, skill availability, plan filtering, tracked slots, five player events, global visibility and event release. Rule services use scoped test doubles. The production NPC selection host, skill item-icon manager, data and image providers and rendered full-window flow remain to be bound and validated. No selector prefab from this check is installed into production resources.')
    target = ROOT / 'assets/reference/dungeon-ui/current-selection-controller-source-manifest.json'
    temporary = work / ('selection-controller-record-' + uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2)+'\n').encode())
    os.replace(temporary, target)
    print('Recorded current selector controller methods and isolated native serialization/rule checks.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    record(parser.parse_args().work.resolve())
