"""Install the validated native route window and its current local actor closure."""
import argparse
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory

RECEIPT = ROOT / 'assets/reference/dungeon-ui/current-window-source-manifest.json'
OLD = 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonBigMapDialog.prefab'


def install(work, finalize=False, refresh=False):
    work = work_directory(work); folder = work / 'current-dungeon-route'; source = OfficialSource()
    proof_path = folder / 'window-source-manifest.json'; proof = json.loads(proof_path.read_bytes())
    validation_path = folder / 'window-validation-inputs.json'; validation = json.loads(validation_path.read_bytes())
    result_path = work / 'dungeon-window-flow-result.json'
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current window official source differs')
    verify_recorded_source(proof['generator'])
    if validation['source'] != identity(proof_path) or json.loads(result_path.read_bytes()).get('passed') is not True:
        raise ValueError('Validate this exact current window package first')
    for key in ('generator','editor','runner','health_fixture'):
        verify_recorded_source(validation[key])
    for row in validation['runtime']:
        if row['source']['sha256'] != row['compiled']['sha256'] or identity(ROOT / row['compiled']['path']) != row['compiled']:
            raise ValueError('Actual compiled window consumer differs')
    original_code = [source.prepared_path / 'official-code' / relative for relative in (
        'client-source/GameCharacterHpUI.cs','client-source/DailyDungeonBigMapDialog.cs',
        'client-source/AppearanceSystem.Runtime/AppearanceUtils.cs',
        'framework-firstpass-source/SafeArea.cs','framework-firstpass-source/ScreenWidthAdapterUtils.cs')]
    source.verify_code_files(original_code)
    actor_validation_path = folder / 'actor-validation-inputs.json'
    actor_validation = json.loads(actor_validation_path.read_bytes())
    for row in actor_validation['runtime']:
        verify_recorded_source(row['source'])
    if finalize or refresh:
        installed = json.loads(RECEIPT.read_bytes())
        for row in installed['installed_outputs']:
            if identity(ROOT / row['path']) != row: raise ValueError('Installed native window changed')
        remaining = any((ROOT / row['path']).exists() for row in installed['retire'])
        if remaining and not refresh:
            raise ValueError('Delete both superseded runtime window files first')
        installed['retired'] = not remaining
        installed['installation_generator'] = identity(Path(__file__).resolve())
        installed['scope'] = 'Current native route window, room and grade dependencies and exact High NPC actor closure use generic paths. Native import, original health lifecycle, room selection, close and cold save restore passed. Other dungeon windows retain separately recorded sources.'
        RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        changed = {r['path'] for r in installed['installed_outputs']}
        caller_paths = [
            'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonRoutePresenter.cs',
            'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Dungeons.cs',
            'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Map12Buildings.cs',
            'unity/Assets/Game/Runtime/Official/ProfessionUI/WorldGameCharacterHpUI.cs']
        changed.update(caller_paths)
        images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
        images = json.loads(images_path.read_bytes()); existing = {r['path'] for r in images['outputs']}
        for row in images['outputs']:
            if row['path'] in changed: row.update(identity(ROOT / row['path']))
        for path in sorted(changed - existing):
            if '/Runtime/' in path or path.endswith('DailyDungeonBigMapDialog.prefab'):
                images['outputs'].append(identity(ROOT / path))
        images_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        for name in ('current-grade-source-manifest.json','current-room-source-manifest.json'):
            path = RECEIPT.parent / name; document = json.loads(path.read_bytes())
            for row in document['installed_outputs']:
                if row['path'] in changed: row.update(identity(ROOT / row['path']))
            document['shared_consumer_update'] = RECEIPT.relative_to(ROOT).as_posix()
            path.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        path = RECEIPT.parent / 'route-presenter-source-manifest.json'; document = json.loads(path.read_bytes())
        document['current_window_bindings'] = RECEIPT.relative_to(ROOT).as_posix()
        path.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        from prepare_current_dungeon_images import refresh_consumers
        refresh_consumers()
        print('Refreshed current native route window and source consumers; old runtime files retired:',not remaining,flush=True)
        return
    room = json.loads((RECEIPT.parent / 'current-room-source-manifest.json').read_bytes())
    existing_guids = {}
    for row in room['installed_outputs']:
        if row['path'].endswith('.meta'):
            tokens = re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT / row['path']).read_text(),re.M)
            if tokens and (ROOT / row['path'][:-5]).is_file(): existing_guids[tokens[0]] = row['path'][:-5]
    outputs = {r['path']:r for r in proof['outputs']}; selected = []; reused = []
    for row in proof['outputs']:
        if row['path'].endswith('.meta'): continue
        staged = ROOT / row['staged']['path']; meta = outputs[row['path']+'.meta']
        token, = re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT / meta['staged']['path']).read_text(),re.M)
        if token in existing_guids:
            canonical = ROOT / existing_guids[token]
            if staged.read_bytes() != canonical.read_bytes(): raise ValueError('Shared current native dependency differs')
            reused.append(dict(path=row['path'],canonical=identity(canonical),guid=token))
        else: selected += [row,meta]
    def add(target, staged):
        selected.append(dict(path=target,previous=identity(ROOT / target) if (ROOT / target).is_file() else None,staged=identity(staged)))
    actors = json.loads((folder / 'actor-source-manifest.json').read_bytes())
    if actors['manifest'] != source.version: raise ValueError('Use current native actor')
    for row in actors['outputs']:
        staged = ROOT / row['path']
        if identity(staged) != row: raise ValueError('Validated current actor payload changed')
        add('unity/Assets/Official/Dungeons/Actors/' + staged.name,staged)
    resources = json.loads((folder / 'resources-source-manifest.json').read_bytes())
    static = {r['guid']:r for r in resources['outputs']}
    tokens = {a['pointer']['guid'] for m in resources['high_atlas']['materials'] for a in m['assignments']}
    for token in sorted(tokens):
        row = static[token]; staged = ROOT / row['output']['path']
        if identity(staged) != row['output']: raise ValueError('Current High texture changed')
        add('unity/Assets/Official/Dungeons/Actors/Textures/' + staged.name,staged)
        meta = folder / 'actor-texture-metadata' / (staged.name+'.meta')
        meta.parent.mkdir(exist_ok=True)
        meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n').encode())
        add('unity/Assets/Official/Dungeons/Actors/Textures/' + staged.name+'.meta',meta)
    add('unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs',folder / 'window-binder.cs')
    add('unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json',folder / 'window-bindings.json')
    for row in selected:
        if identity(ROOT / row['staged']['path']) != row['staged']: raise ValueError('Current staged window changed')
        target = ROOT / row['path']
        if row['previous'] is None:
            if target.exists(): raise ValueError('Preserve existing target: ' + row['path'])
        elif identity(target) != row['previous']: raise ValueError('Preserve another session change: ' + row['path'])
    retired = [identity(ROOT / (OLD+suffix)) for suffix in ('','.meta')]
    folders = set(); base = ROOT / 'unity/Assets/Official/Dungeons'
    for row in selected:
        parent = (ROOT / row['path']).parent
        while parent.is_relative_to(base) and parent != base:
            if not Path(str(parent)+'.meta').is_file(): folders.add(parent)
            parent = parent.parent
    for row in selected:
        target = ROOT / row['path']; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT / row['staged']['path']).read_bytes())
    metadata = []
    for target in sorted(folders):
        meta = Path(str(target)+'.meta'); token = uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+target.relative_to(ROOT).as_posix()).hex
        meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
        metadata.append(identity(meta))
    installed = dict(proof,actor=actors,high_atlas=resources['high_atlas'],
        original_code=[identity(p) for p in original_code],actor_validation=identity(actor_validation_path),
        installation_generator=identity(Path(__file__).resolve()),validation=identity(validation_path),validation_result=identity(result_path),
        reused=reused,installed_outputs=[identity(ROOT / row['path']) for row in selected]+metadata,retire=retired,retired=False)
    RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    print('Installed current route window and local actor. Delete both verified old runtime files, then finalize.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--finalize',action='store_true');parser.add_argument('--refresh-consumers',action='store_true')
    args=parser.parse_args();install(args.work.resolve(),args.finalize,args.refresh_consumers)
