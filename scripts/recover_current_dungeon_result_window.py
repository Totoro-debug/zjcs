"""Recover the complete current daily-dungeon result window and shared reward roots."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from current_component_records import ComponentRecords
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_partner_native import documents

ROOTS=(
    ('GameEndPanelDailyDungeon','defaultpackage_assets_prefabs_ui_fight_gameendpaneldailydungeon.bundle','Prefabs/UI/Fight/GameEndPanelDailyDungeon.prefab'),
    ('AwardPanelItem','defaultpackage_assets_prefabs_ui_award.bundle','Prefabs/UI/Award/AwardPanelItem.prefab'),
    ('ItemAwardIcon','defaultpackage_assets_prefabs_ui_item.bundle','Prefabs/UI/Item/ItemAwardIcon.prefab'),
    ('ItemIcon','defaultpackage_assets_prefabs_ui_item.bundle','Prefabs/UI/Item/ItemIcon.prefab'),
)


def recover(work,*,roots=ROOTS,folder_name='current-dungeon-result-window-native'):
    work=work_directory(work);folder=work/folder_name;source=OfficialSource();recovery,_=open_current_recovery(work)
    try:
        cache=recovery.cache;checkpoint_path=cache/'native-export-source-manifest.json';checkpoint=json.loads(checkpoint_path.read_bytes())
        if checkpoint['manifest']!=source.version or checkpoint['input_manifest_sha256']!=identity(cache/'source-manifest.json')['sha256'] or checkpoint['code_manifest_sha256']!=identity(source.prepared_path/'code-manifest.json')['sha256']:
            raise ValueError('Current native result-window checkpoint differs')
        needed={'ExportedProject/Assets/'+relative+suffix for _,_,relative in roots for suffix in ('','.meta')}
        verified={r['path']:r['sha256'] for r in checkpoint['outputs'] if r['path'] in needed}
        if needed!=verified.keys():raise ValueError('Export the missing current result-window inputs: '+str(sorted(needed-verified.keys())))
        recovery.native_verified=verified
        index_path=cache/'component-fields-all/source-manifest.json';wanted={bundle for _,bundle,_ in roots};selected_path=folder/'component-index.json';folder.mkdir(exist_ok=True)
        selected=json.loads(selected_path.read_bytes()) if selected_path.is_file() else None
        if selected is None or selected['source']!=identity(index_path):
            reader=ComponentRecords(index_path);records=[row for row in reader.selected(lambda _:True) if row['bundle'] in wanted]
            if reader.metadata['manifest']!=source.version:raise ValueError('Current result-window component source differs')
            selected=dict(source=identity(index_path),records=records);selected_path.write_text(json.dumps(selected,ensure_ascii=False)+'\n',encoding='utf-8')
        recovery.cached.update({row['cab'].lower()+':'+row['path_id']:row for row in selected['records']});recovery.outputs=[]
        recovery.bundle='';recovery.objects=[]
        recovery.proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),prefabs=[],
                            component_cache=identity(selected_path),native_checkpoint=identity(checkpoint_path),global_export_complete=False,
                            scope='Each selected current native root is verified against its checkpoint and original APK/CDN hierarchy; global export completion is not asserted. Runtime porting and installation remain pending.')
        for name,bundle,relative in roots:
            original,=[pointer.deref() for address,pointer in recovery.apk.container(bundle) if address=='Assets/'+relative and pointer.deref().type.name=='GameObject']
            path=recovery.native/relative;docs=documents(path.read_text('utf-8-sig'))
            native_root,=[key for key,row in docs.items() if 'GameObject' in row and row['GameObject']['m_Name']==name
                          and not next(iter(docs[row['GameObject']['m_Component'][0]['component']['fileID']].values()))['m_Father']['fileID']]
            recovery.recover(name,folder,bundle=bundle,native_relative=relative,source_root=original,native_root_id=native_root)
        recovery.finalize();proof=recovery.proof
        proof['native_inputs']=[identity(cache/'native-export'/path) for path in sorted(verified)]
        proof['unresolved']={key:value for _,_,data,_ in recovery.outputs for key,value in data['unresolved'].items()}
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Recovered complete current result-window/shared item roots:',len(proof['prefabs']),'; unresolved dependencies:',len(proof['unresolved']),flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);recover(parser.parse_args().work.resolve())
