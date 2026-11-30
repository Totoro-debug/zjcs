"""Record the actual native skill-grid controller lifecycle without installing the validation-only template."""
import argparse
import json
import os
from pathlib import Path
import uuid
from PIL import Image
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from verify_current_npc_skill_grid import verify


def record(work):
    work = work_directory(work)
    folder = work / 'current-npc-skill-grid'
    validation_path = folder / 'validation-inputs.json'
    validation = json.loads(validation_path.read_bytes())
    source_path = folder / 'source-manifest.json'
    result = work / 'dungeon-npc-skill-grid-flow-result.json'
    log = work / 'current-npc-skill-grid-flow.log'
    code = verify()
    if validation['source'] != identity(source_path) or json.loads(result.read_bytes()).get('passed') is not True:
        raise ValueError('Pass the exact current native grid lifecycle first')
    if 'CURRENT_NPC_SKILL_GRID_FLOW_PASSED' not in log.read_text('utf-8-sig'):
        raise ValueError('Require the actual completed current native grid run')
    for row in (validation['generator'], validation['runner'], validation['compiled_runner'], validation['editor'], validation['editor_template'], *validation['outputs']):
        if identity(ROOT / row['path']) != row: raise ValueError('Changed validated grid input: '+row['path'])
    if validation['runner']['sha256'] != validation['compiled_runner']['sha256']:
        raise ValueError('Compile the exact native grid runner')
    for pair in validation['runtime']:
        if pair['source']['sha256'] != pair['compiled']['sha256']: raise ValueError('Compile actual current native controller bytes')
        for row in pair.values():
            if identity(ROOT / row['path']) != row: raise ValueError('Changed actual compiled grid provider')
    native = json.loads(source_path.read_bytes())
    if any((ROOT / row['path']).exists() for row in native['outputs']):
        raise ValueError('Keep this isolated component template out of production resources')
    image_path = work / 'current-npc-skill-grid.png'
    with Image.open(image_path) as rendered:
        if rendered.size != (675,1463): raise ValueError('Use the guarded original portrait Game View')
    base = ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI'
    paths = [Path(str(base)+'.meta'), *sorted(path for path in base.rglob('*') if path.is_file())]
    proof = dict(manifest=code['manifest'], apk_sha256=code['apk_sha256'], generator=identity(Path(__file__).resolve()),
        code=code, native_context=identity(work / 'current-npc-skill-grid-native/source-manifest.json'),
        staged_source=identity(source_path), validation=identity(validation_path), validation_result=identity(result),
        runtime_log=identity(log), rendered=identity(image_path), installed_outputs=[identity(path)for path in paths],
        scope='Complete current SkillGridBase, SkillGrid, StoryTarget and item-type declarations retained. Only namespace/type aliases and the injected icon-manager boundary changed. Actual current native four active/four passive slot arrays, explicit icon-manager contract with scoped test doubles, replacement/exchange, invalid indices, empty click, count scale, disable/re-enable and destruction validated in an isolated Unity scene. The test uses the original native item hierarchy with unrelated sibling controllers explicitly omitted for component isolation. The test doubles do not validate the production icon manager or NPC skill-data provider. No validation-only prefab is installed in production. The NPC selection window and item still require their own binding and validation.')
    target = ROOT / 'assets/reference/dungeon-ui/current-skill-grid-controller-source-manifest.json'
    temporary = work / ('skill-grid-record-'+uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    os.replace(temporary,target)
    print('Recorded current native skill-grid controller and actual eight-slot lifecycle; validation-only prefab remains isolated.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    record(parser.parse_args().work.resolve())
