"""Install verified generic NPC selector art/data/icon services, before window-host binding."""
import argparse
import json
import os
import shutil
import uuid
from pathlib import Path
from PIL import Image
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from verify_current_npc_empty_icon import verify as verify_empty


RECEIPT=ROOT/'assets/reference/dungeon-ui/current-selection-library-source-manifest.json'


def install(work):
    work=work_directory(work)
    source=OfficialSource()
    source_paths=[work/name/'source-manifest.json' for name in (
        'current-npc-selection-images','current-npc-skill-icons','current-npc-selection-catalog')]
    proofs=[json.loads(path.read_bytes()) for path in source_paths]
    if any(row['manifest']!=source.version or row['apk_sha256']!=source.apk_sha256 for row in proofs):
        raise ValueError('Use the selected current official inputs for the entire library')
    asset_inputs_path=work/'current-npc-selection-asset-validation-inputs.json'
    asset_inputs=json.loads(asset_inputs_path.read_bytes())
    asset_result=work/'current-npc-selection-assets-result.json'
    flow_inputs_path=work/'current-npc-selection-item-flow-inputs.json'
    flow_inputs=json.loads(flow_inputs_path.read_bytes())
    flow_result=work/'dungeon-npc-selection-item-flow-result.json'
    flow_log=work/'current-npc-selection-item-flow-stars.log'
    if any(json.loads(path.read_bytes()).get('passed')is not True for path in (asset_result,flow_result)):
        raise ValueError('Pass exact current asset and guarded rendered item checks before installation')
    if 'CURRENT_NPC_SELECTION_ITEM_FLOW_PASSED'not in flow_log.read_text('utf-8-sig'):
        raise ValueError('Require the completed guarded rendered native item run')
    for row in (asset_inputs['generator'],asset_inputs['runner'],asset_inputs['compiled_runner'],asset_inputs['assembly'],
                flow_inputs['generator'],flow_inputs['runner'],flow_inputs['compiled_runner'],flow_inputs['assembly'],
                flow_inputs['editor_template'],flow_inputs['editor'],flow_inputs['assets'],*asset_inputs['sources'],*asset_inputs['outputs']):
        if identity(ROOT/row['path'])!=row:
            raise ValueError('Changed validated native library input: '+row['path'])
    if asset_inputs['runner']['sha256']!=asset_inputs['compiled_runner']['sha256']or flow_inputs['runner']['sha256']!=flow_inputs['compiled_runner']['sha256']:
        raise ValueError('Compile the exact asset and rendered-flow fixtures')
    dependency_path=work/'current-npc-icon-component-comparison/source-manifest.json'
    dependency=json.loads(dependency_path.read_bytes())
    if dependency['manifest']!=source.version:
        raise ValueError('Verify the current shared icon component declarations')
    for row in dependency['components']:
        for key in ('original','adapted','runtime'):
            record=row[key]
            if identity(ROOT/record['path'])!=record:
                raise ValueError('Changed validated shared icon dependency')
    empty=verify_empty()
    rendered=[]
    for suffix in ('','-empty','-star-mini','-star-number'):
        path=work/('current-npc-selection-item'+suffix+'.png')
        with Image.open(path)as frame:
            if frame.size!=(675,1463):
                raise ValueError('Use the guarded native portrait Game View')
        rendered.append(identity(path))
    marker=work/'current-npc-selection-library-installed.json'
    previous=json.loads(marker.read_bytes())if marker.is_file()else{}
    rows=[row for proof in proofs for row in proof['outputs']]
    if len({row['path']for row in rows})!=len(rows):
        raise ValueError('Resolve duplicate library output paths')
    installed=[]
    for row in rows:
        staged=ROOT/row['staged']['path']
        if identity(staged)!=row['staged']:
            raise ValueError('Changed current library payload: '+row['path'])
        target=ROOT/row['path']
        if target.exists():
            recorded=previous.get(row['path'])
            if recorded is None or identity(target)!=recorded or recorded['sha256']!=row['staged']['sha256']:
                raise ValueError('Preserve independently changed output: '+row['path'])
        else:
            if row['previous']is not None:
                raise ValueError('Review an unexpectedly removed prior output: '+row['path'])
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(staged,target)
        record=identity(target)
        installed.append(record)
        previous[row['path']]=record
        marker.write_bytes((json.dumps(previous,indent=2)+'\n').encode())
    folder_metas=[]
    if RECEIPT.is_file() and marker.is_file():
        prior=json.loads(RECEIPT.read_bytes())
        row_paths={row['path']for row in rows}
        for record in prior['installed_outputs']:
            path=ROOT/record['path']
            if record['path']not in row_paths and record['path'].endswith('.meta') and path.is_file() and b'folderAsset: yes'in path.read_bytes():
                if identity(path)!=record:
                    raise ValueError('Preserve changed installed folder metadata')
                folder_metas.append(record)
    for row in installed:
        parent=(ROOT/row['path']).parent
        while parent!=ROOT/'unity/Assets':
            meta=Path(str(parent)+'.meta')
            if not meta.exists():
                token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-npc-selection-folder:'+parent.relative_to(ROOT).as_posix()).hex
                meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
                folder_metas.append(identity(meta))
            parent=parent.parent
    for row in (empty['port'],identity(Path(str(ROOT/empty['port']['path'])+'.meta'))):
        installed.append(row)
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        sources=[identity(path)for path in source_paths],empty_icon=empty,shared_icon_dependencies=identity(dependency_path),
        images=proofs[0]['bindings'],professions=proofs[0]['professions'],profession_settings=proofs[0]['profession_settings'],
        native_icons=proofs[1]['prefabs'],native_dependencies=proofs[1]['dependencies'],native_adaptations=proofs[1].get('native_adaptations',[]),
        native_inputs=proofs[1]['native_inputs'],runtime_scripts=proofs[1]['runtime_scripts'],
        catalog_inputs={key:proofs[2][key]for key in ('data','images','icons','colors','original_rules')},
        asset_validation=identity(asset_inputs_path),asset_result=identity(asset_result),
        rendered_validation=identity(flow_inputs_path),rendered_result=identity(flow_result),runtime_log=identity(flow_log),rendered=rendered,
        installed_outputs=installed+folder_metas,
        scope='Current NPC selection images, typed loadout/rank/color data, native skill/empty/hint prefabs and explicit local resource/data/icon adapters are installed in generic paths. Complete native item rendering, original controller/pool behavior, popup argument dispatch, selection, mini/numbered stars, null-slot callback, reuse and resource/listener release were checked in the isolated current native item hierarchy. Player/save/popup host boundaries use scoped spies; production window integration, actual profile selection, full scroll flow and skill-detail contents remain pending. The validation-only selector item/window prefabs are not installed by this library step, and no superseded active window is deleted before its host is replaced.')
    temporary=work/('selection-library-receipt-'+uuid.uuid4().hex)
    temporary.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    os.replace(temporary,RECEIPT)
    print('Installed current native NPC art/data/icon library in generic paths:',len(installed),'files.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work.resolve())
