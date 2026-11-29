"""Install the validated current native grade and refresh source consumers."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory

RECEIPT = ROOT / 'assets/reference/dungeon-ui/current-grade-source-manifest.json'


def install(work, finalize=False, refresh_validation=False):
    work = work_directory(work); folder = work / 'current-dungeon-route'
    proof_path = folder / 'grade-source-manifest.json'; proof = json.loads(proof_path.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current native grade source differs')
    verify_recorded_source(proof['generator'])
    validation = folder / 'grade-validation-inputs.json'
    inputs = json.loads(validation.read_bytes())
    if inputs['source'] != identity(proof_path):
        raise ValueError('Validate this exact current grade package first')
    for key in ('generator', 'runner', 'preview'):
        verify_recorded_source(inputs[key])
    result_path = work / 'dungeon-grade-flow-result.json'
    if json.loads(result_path.read_bytes()).get('passed') is not True:
        raise ValueError('The actual grade route flow has not passed')
    for row in proof['outputs']:
        if identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('Validated grade bytes changed')
    for row in inputs.get('compiled_runtime', []):
        if row['source']['sha256'] != row['compiled']['sha256'] or identity(ROOT / row['compiled']['path']) != row['compiled']:
            raise ValueError('The actual isolated consumer does not match the production grade binder')
    if refresh_validation:
        installed = json.loads(RECEIPT.read_bytes())
        for row in installed['installed_outputs']:
            if identity(ROOT / row['path']) != row:
                raise ValueError('Installed grade bytes changed before validation refresh')
        installed['validation'] = identity(validation)
        installed['validation_result'] = identity(result_path)
        installed['validation_refresh'] = identity(Path(__file__).resolve())
        RECEIPT.write_bytes((json.dumps(installed, ensure_ascii=False, indent=2)+'\n').replace('\n','\r\n').encode())
        print('Refreshed grade validation against the actual production consumer and absent old resource.', flush=True)
        return
    if not finalize:
        for row in proof['outputs']:
            if identity(ROOT / row['path']) != row['previous']:
                raise ValueError('Preserve another session change: ' + row['path'])
        for row in proof['retire']:
            if identity(ROOT / row['path']) != row:
                raise ValueError('Preserve changed legacy grade resource')
        for row in proof['outputs']:
            (ROOT / row['path']).write_bytes((ROOT / row['staged']['path']).read_bytes())
        installed = dict(proof, installation_generator=identity(Path(__file__).resolve()),
            validation=identity(validation), validation_result=identity(result_path),
            installed_outputs=[identity(ROOT / row['path']) for row in proof['outputs']], retired=False)
        RECEIPT.write_bytes((json.dumps(installed, ensure_ascii=False, indent=2)+'\n').replace('\n','\r\n').encode())
        print('Installed current native grade. Delete the two verified legacy runtime files, then finalize.', flush=True)
        return
    installed = json.loads(RECEIPT.read_bytes())
    for row in installed['installed_outputs']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Installed current grade changed')
    if any((ROOT / row['path']).exists() for row in proof['retire']):
        raise ValueError('Delete the superseded runtime grade files first')
    installed['retired'] = True
    installed['installation_generator'] = identity(Path(__file__).resolve())
    installed['scope'] = 'Current native grade prefab and typed serialized bindings installed at the generic path. Actual route selection, close, save recovery and all eight original grade states passed. Other route prefabs retain their separately recorded historical sources.'
    RECEIPT.write_bytes((json.dumps(installed, ensure_ascii=False, indent=2)+'\n').replace('\n','\r\n').encode())
    images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
    images = json.loads(images_path.read_bytes()); changed = {r['path'] for r in installed['installed_outputs']}
    for row in images['outputs']:
        if row['path'] in changed:
            row['sha256'] = identity(ROOT / row['path'])['sha256']
    prefab = 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonGradeItem.prefab'
    images['outputs'] = [r for r in images['outputs'] if r['path'] != prefab] + [identity(ROOT / prefab)]
    images_path.write_bytes((json.dumps(images, ensure_ascii=False, indent=2)+'\n').replace('\n','\r\n').encode())
    consumer_path = ROOT / 'assets/reference/dungeon-ui/route-presenter-source-manifest.json'
    consumer = json.loads(consumer_path.read_bytes())
    consumer['current_grade_bindings'] = RECEIPT.relative_to(ROOT).as_posix()
    consumer_path.write_bytes((json.dumps(consumer, ensure_ascii=False, indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers()
    print('Finalized current native grade and refreshed its source consumers.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--finalize', action='store_true')
    parser.add_argument('--refresh-validation', action='store_true'); args = parser.parse_args()
    install(args.work.resolve(), args.finalize, args.refresh_validation)
