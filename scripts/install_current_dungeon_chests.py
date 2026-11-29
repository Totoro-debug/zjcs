"""Install the verified current settlement chest resources and retire their old payloads."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from conversion_provenance import verify_recorded_source
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-chests-source-manifest.json'


def write_json(path,data):
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())


def install(work,refresh=False):
    work=work_directory(work);folder=work/'current-dungeon-chests';source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes());result=work/'dungeon-chests-result.json'
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current chest source differs')
    if validation['source']!=identity(proof_path) or json.loads(result.read_bytes()).get('passed') is not True:raise ValueError('Validate these exact current chests first')
    for row in [proof['generator'],*proof['converters'],validation['generator'],validation['editor'],validation['runner']]:verify_recorded_source(row)
    for row in [proof['current_row'],validation['fixture'],validation['wrapper'],validation['compiled_runner'],*validation['outputs'],*validation['consumers']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated chest input changed: '+row['path'])
    for row in validation['runtime']+validation['reference']:
        if identity(ROOT/row['source']['path'])!=row['source'] or identity(ROOT/row['compiled']['path'])!=row['compiled'] or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Actual compiled chest input differs: '+row['source']['path'])
    for row in proof['aliases']:
        for key in ('canonical','meta'):
            if identity(ROOT/row[key]['path'])!=row[key]:raise ValueError('Shared current chest renderer input changed')
    for path,digest in proof['windows_inputs'].items():
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=digest:raise ValueError('Current Windows conversion input changed: '+path)
    original=[source.prepared_path/'official-code/client-source/DailyDungeonChestUI.cs',
              source.prepared_path/'official-code/client-source/AppearanceSystem/SkeletonGraphicAnimSequence.cs']
    # The code extraction uses namespace directories with a dot in some trees.
    if not original[1].is_file():original[1]=source.prepared_path/'official-code/client-source/AppearanceSystem.SkeletonGraphicAnimSequence.cs'
    source.verify_code_files(original)
    live_host=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPanelItem.prefab'
    if not live_host.is_file():live_host=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/DailyDungeon/DailyDungeonEndPanelItem.prefab'
    sequence_guid=guid(ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/Detail/SkeletonGraphicAnimSequence.cs.meta')
    sequences=[row['MonoBehaviour'] for row in documents(live_host.read_text('utf-8-sig')).values()
               if 'MonoBehaviour' in row and row['MonoBehaviour'].get('m_Script',{}).get('guid')==sequence_guid]
    live_sequence,=sequences
    if any(live_sequence[key]!=proof['sequence'][key] for key in ('mAnimDataList','mPlayOnEnable')):
        raise ValueError('Migrate the actual settlement host sequence before installing current chest data')
    if not refresh:
        for row in proof['outputs']:
            if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Staged current chest changed')
            target=ROOT/row['path']
            if row['previous'] is None:
                if target.exists():raise ValueError('Preserve an existing current chest: '+row['path'])
            elif identity(target)!=row['previous']:raise ValueError('Preserve another session change: '+row['path'])
        for row in proof['retire']:
            if identity(ROOT/row['path'])!=row:raise ValueError('Superseded chest input changed')
        folders=set()
        bases=[ROOT/'unity/Assets/Game/Resources/Dungeons',ROOT/'unity/Assets/Official/Dungeons']
        for row in proof['outputs']:
            parent=(ROOT/row['path']).parent
            base,=[base for base in bases if parent.is_relative_to(base)]
            while parent!=base:
                if not Path(str(parent)+'.meta').exists():folders.add(parent)
                parent=parent.parent
        for row in proof['outputs']:
            target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
        metadata=[]
        for path in sorted(folders):
            meta=Path(str(path)+'.meta')
            if path==ROOT/'unity/Assets/Game/Resources/Dungeons/Chests':
                original_meta=proof['previous_folder_meta'];raw=(ROOT/original_meta['path']).read_bytes()
                if identity(ROOT/original_meta['path'])!=original_meta:raise ValueError('Preserve the original chest folder identity')
            else:
                token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+path.relative_to(ROOT).as_posix()).hex
                raw=('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
            meta.write_bytes(raw);metadata.append(identity(meta))
        runtime=[]
        for name in ('DailyDungeonChestCatalog','DailyDungeonResultPlayerRowAdapter'):
            path=ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/(name+'.cs');runtime.extend([identity(path),identity(Path(str(path)+'.meta'))])
        installed=dict(proof,original_code=[identity(path) for path in original],validation=identity(validation_path),validation_result=identity(result),
                       installation_generator=identity(Path(__file__).resolve()),installed_outputs=[identity(ROOT/row['path']) for row in proof['outputs']]+metadata+runtime,
                       compatible_live_host=identity(live_host),retired=False)
        write_json(RECEIPT,installed)
        print('Installed current chest resources. Delete the verified retired files before importing the main project.',flush=True)
        return
    installed=json.loads(RECEIPT.read_bytes())
    if any((ROOT/row['path']).exists() for row in installed['retire']):raise ValueError('Delete the replaced old chest files first')
    for row in installed['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current chest changed: '+row['path'])
    installed.update(retired=True,installation_generator=identity(Path(__file__).resolve()),validation=identity(validation_path),validation_result=identity(result),
                     compatible_live_host=identity(live_host),
                     scope='Current APK-first settlement chest skeletons, full Windows textures, renderer material and original grade/row catalog installed at generic paths. All current animations were compared with the original SDK; actual local actor sequences and eight rendered states passed. Complete result-window and reward-effect migration remain separate.')
    write_json(RECEIPT,installed)
    images_path=RECEIPT.parent/'current-images-source-manifest.json';images=json.loads(images_path.read_bytes());changed={row['path']:row for row in installed['installed_outputs']}
    for row in images['outputs']:
        if row['path'] in changed:row.update(changed[row['path']])
    write_json(images_path,images)
    for name in ('daily-dungeon-result-ui-source-manifest.json','daily-dungeon-chest-native-source-manifest.json'):
        path=RECEIPT.parent/name
        if path.is_file():
            document=json.loads(path.read_bytes());document.setdefault('current_resource_replacements',{})['SettlementChests']=RECEIPT.relative_to(ROOT).as_posix();write_json(path,document)
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers();print('Finalized current chest resources and consumers.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--refresh-consumers',action='store_true')
    args=parser.parse_args();install(args.work.resolve(),args.refresh_consumers)
