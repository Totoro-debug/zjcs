"""Recover the selected rebate items for the original direct ItemDetailDialog path."""
import argparse
import json
import re
import uuid
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from official_manifest import read_asset_manifest
from item_source_projection import verified_source_rows
from prepare_workbench_item_details import AGENTS
from prepare_pet_score_chest_preview import original_method
from prepare_home_income_item_details import TABLES
from prepare_pet_item_detail_native import PetItemDetailBinding, enum_names, DEST as SHARED
from prepare_partner_card_native import PartnerCardBinding, guid, sha
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_identity
from prepare_current_battle_hud import identity, work_directory
from home_native_assets import write_staged_assets
from npc_travel_language import language
from prepare_home_airship_rebate_confirmation import transfer, install

FOLDER='native-rebate-item-details'
RECEIPT=ROOT/'assets/reference/home-rebate-item-details-source-manifest.json'
RESOURCE='unity/Assets/Game/Resources/HomeAirship/Rebate'
DEPENDENCIES='unity/Assets/Official/Home/Airship/Rebate/ItemDetails'


def configuration():
    source=OfficialSource();code=source.prepared_path/'official-code'
    with Apk.current() as apk:
        constructors=Constructors(code)
        mapping={name.rsplit('/',1)[-1]:kind for kind,name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)',constructors.source('Tables'))}
        tables,proofs={},{}
        for bundle in ('defaultpackage_assets_config_luban.bundle','defaultpackage_assets_config_luban_map.bundle',
                       'defaultpackage_assets_config_luban_arena.bundle'):
            for obj in apk.objects(bundle):
                if obj.type.name!='TextAsset':continue
                value=obj.read();name=value.m_Name.rsplit('/',1)[-1].removesuffix('.g')
                if name not in TABLES:continue
                if name in tables:raise ValueError('Ambiguous original rebate item table: '+name)
                raw=value.m_Script.encode('utf8','surrogateescape')
                tables[name]=constructors.table(raw,mapping[name])
                proofs[name]=dict(source=apk.provenance(obj),sha256=sha(raw),constructor=mapping[name])
        if set(tables)!=set(TABLES):raise ValueError('Original rebate source tables are incomplete')
        settings=tables['game_settings']
        wanted=set(settings['TopUpRebateCharacterAppearanceItemId'].values())|{settings['Pay']['VoucherId']}
        obj=apk.asset('config_luban','/append_appearance.g.bytes')
        raw=obj.read().m_Script.encode('utf8','surrogateescape')
        appearances=[row for row in constructors.table(raw,mapping['append_appearance'])
            if row['ClassId'] in settings['TopUpRebateCharacterAppearanceItemId'].values()]
        if len(appearances)!=len(settings['TopUpRebateCharacterAppearanceItemId']) or any(row['IconDict'] for row in appearances):
            raise ValueError('Bind the original sex-dependent rebate appearance icons')
        proofs['append_appearance']=dict(source=apk.provenance(obj),sha256=sha(raw),constructor=mapping['append_appearance'])
        items=[row for row in tables['item'] if row['ClassId'] in wanted]
        if {row['ClassId'] for row in items}!=wanted or any(row['CanUse'] or row['ShowUseDetail'] for row in items):
            raise ValueError('Review the original direct rebate item-detail branch')
        common=code/'common-source/Common';types=enum_names(common/'ItemType.cs');qualities=enum_names(common/'Quality.cs')
        register=original_method((common/'ItemSourceDataManager.cs').read_text('utf-8-sig'),'private void Register(')
        actual=[kind or 'ItemSourceConfigAgent' for kind,_ in re.findall(
            r'BindAgent\(new (\w+)\(\)\)|BindAgent\((mDefaultAgent)\)',register)]
        if actual!=list(AGENTS):raise ValueError('Review original item-source registration')
        sources=verified_source_rows(tables,wanted,settings,types,enum_names(common/'ItemSourceType.cs'),
                                     enum_names(common/'AchievementType.cs'))
        if any(row['Rows'] for row in sources):raise ValueError('Bind every original rebate item source')
        if wanted & set(settings['OutputAdditionSetting']['ItemOutputGroupTypeDict'] or {}) or any(
                row['ClassId'] in wanted for row in tables['item_count_limit']):
            raise ValueError('Bind original rebate item count/output details')
        definitions=[];keys={'{0}'}
        for row in items:
            item=row['ClassId']
            entry={key:row[key] for key in ('ClassId','RawIcon','IconEffect','Quality','ItemType','CanOverlap',
                                           'ShowPlayerItemCount','ShowUseDetail')}
            entry.update(NameKey=f'item_{item}_name',DescriptionKey=f'item_{item}_desc',
                FunctionDescriptionKey=f'item_{item}_func_desc',TypeKey='ItemType.'+types[row['ItemType']])
            keys.update(entry[key] for key in ('NameKey','DescriptionKey','FunctionDescriptionKey','TypeKey'))
            keys.add('Quality.'+qualities[row['Quality']]);definitions.append(entry)
        texts,language_inputs=language(keys,source)
        if any(row['NameKey'] not in texts for row in definitions):raise ValueError('Original rebate item names are missing')
        paths=[Path(__file__),ROOT/'scripts/item_source_projection.py',ROOT/'scripts/item_source_analysis.py',
               ROOT/'scripts/official_tables.py',ROOT/'official-source.json',code/'global-metadata.dat',
               *[ROOT/'scripts'/name for name in ('prepare_home_income_item_details.py','prepare_workbench_item_details.py',
                   'prepare_pet_score_chest_preview.py','prepare_pet_item_detail_native.py','npc_travel_language.py')]]
        paths.extend(common/(name+'.cs') for name in constructors.sources if (common/(name+'.cs')).is_file())
        paths.extend(common/(name+'.cs') for name in ('ItemInfo','ItemSourceDataManager','LanguageUtils','ItemType','Quality',
            'ItemSourceType','AchievementType'))
        for name in AGENTS:
            candidates=[path for path in (common/(name+'.cs'),common.parent/(name+'.cs')) if path.is_file()]
            if len(candidates)!=1:raise ValueError('Locate the exact original item-source agent: '+name)
            paths.extend(candidates)
        originals=source.verify_code_files([code/'client-source/PayRebateTakePanel.cs',code/'client-source/ItemDetailDialog.cs',
            code/'client-source/ItemDetailDialogFactory.cs',common/'AppendAppearanceInfo.cs',common/'ItemPartInfo.cs',
            *[path for path in paths if path.suffix=='.cs']])
        data=dict(manifest=source.version,Items=definitions,VerifiedSources=sources,
                  VerifiedSourceFreeItems=sorted(wanted),Texts=[dict(Key=key,Value=texts[key]) for key in sorted(texts)])
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,tables=proofs,original_code=originals,append_appearances=appearances,
                   inputs={row['path']:row['sha256'] for row in map(identity,sorted(set(paths)))},language=language_inputs)
        return data,proof,qualities


class RebateImages(PartnerCardBinding):
    def register_scripts(self):self.script_guids,self.original_refs=set(),{}
    def asset_guid(self,source_guid):return uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:rebate-items:'+source_guid).hex
    def load(self,source_guid):
        if source_guid in self.redirects:return self.redirects[source_guid]
        obj=self.objects.get(source_guid);key=object_identity(obj) if obj is not None else None
        shared=self.shared['objects'].get(key,{})
        if obj is not None and obj.type.name=='Texture2D' and shared.get('type')=='Texture2D':
            if shared['original_sha256']!=sha(obj.get_raw_data()):raise ValueError('Original shared rebate texture differs')
            path=SHARED/shared['output']
            for item in (path,Path(str(path)+'.meta')):
                relative=item.relative_to(ROOT).as_posix();digest=sha(item.read_bytes())
                if digest!=self.shared['outputs'][relative]:raise ValueError('Shared item detail texture changed: '+relative)
                self.inputs[relative]=digest
            if guid(Path(str(path)+'.meta'))!=shared['guid']:raise ValueError('Shared rebate texture GUID differs')
            result=dict(fileID=2800000,guid=shared['guid'],type=2)
            self.redirects[source_guid]=result;self.script_guids.add(result['guid']);self.borrowed[key]=shared
            return result
        return super().load(source_guid)


def stage(work):
    work=work_directory(work);folder=work/FOLDER;folder.mkdir(exist_ok=True)
    data,proof,qualities=configuration()
    recovery=PartnerNativeRecovery()
    try:
        binding=RebateImages(work,recovery=recovery,allow_checkpoint=True)
        binding.shared=json.loads((ROOT/'assets/reference/pet-item-detail-native-source-manifest.json').read_bytes())
        if binding.shared['manifest']!=proof['manifest']:raise ValueError('Use the selected shared item resources')
        binding.records=read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage',recovery.apk.archive))
        binding.resources=[];binding.dynamic_sources={};binding.borrowed={}
        for path in sorted({row['RawIcon'] for row in data['Items']}|{
                'UI/ItemDetailDialog/Img'+qualities[row['Quality']]+'_PopUps' for row in data['Items']}):
            PetItemDetailBinding.sprite(binding,path)
        for _,_,value in binding.queue:
            if isinstance(value,dict):
                resolved=binding.replace(value);value.clear();value.update(resolved)
        staged=folder/'staged';destination=staged/DEPENDENCIES
        outputs=write_staged_assets(binding.queue,destination)
        proof.update(native_inputs=binding.inputs,objects=binding.proof,sprites=binding.dynamic_sources,borrowed=binding.borrowed)
        proof['outputs']=[dict(path=DEPENDENCIES+'/'+path,previous=None,staged=identity(destination/path)) for path in outputs]
        script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject=dict(fileID=0),m_PrefabInstance=dict(fileID=0),
            m_PrefabAsset=dict(fileID=0),m_GameObject=dict(fileID=0),m_Enabled=1,m_EditorHideFlags=0,
            m_Script=dict(fileID=11500000,guid=guid(Path(str(script)+'.meta')),type=3),
            m_Name='RebateItemImages',m_EditorClassIdentifier='',Entries=[dict(Path=row['path'],AssetGuid=row['assetGuid'],
                Asset=row['asset']) for row in binding.resources])
        catalog=staged/RESOURCE
        catalog_outputs=write_staged_assets([(Path('RebateItemImages.asset'),
            uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:RebateItemImages').hex,{11400000:dict(MonoBehaviour=fields)})],catalog)
        proof['outputs'].extend(dict(path=RESOURCE+'/'+path,previous=None,staged=identity(catalog/path)) for path in catalog_outputs)
        relative=RESOURCE+'/rebate-item-details.json'
        for path,raw in ((relative,(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()),(relative+'.meta',
                ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:'+relative).hex+'\nTextScriptImporter:\n  externalObjects: {}\n').encode())):
            target=staged/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            proof['outputs'].append(dict(path=path,previous=None,staged=identity(target)))
        font_proof=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
        proof['language_font'],=[row for row in font_proof['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
        proof['images']=[]
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        (folder/'language.json').write_text(json.dumps({row['Key']:row['Value'] for row in data['Texts']},ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        print('REBATE_ITEM_DETAILS_STAGED',len(data['Items']),'items;',len(binding.resources),'sprites',flush=True)
    finally:recovery.apk.reader.close()


def record(work):
    folder=work/FOLDER;proof=json.loads((folder/'source-manifest.json').read_bytes())
    result=json.loads((work/'rebate-items-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the actual direct native rebate item details first')
    tested=json.loads((work/'rebate-items-fixture-inputs.json').read_bytes())['inputs']
    for path,digest in tested.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native rebate item validation input changed: '+path)
    data,current,_=configuration()
    if data!=json.loads((ROOT/RESOURCE/'rebate-item-details.json').read_bytes()):
        raise ValueError('Installed rebate item data differs from the selected original rules')
    proof.update(current)
    outputs=json.loads((folder/'installed-outputs.json').read_bytes())
    for path,digest in outputs.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Installed native rebate item resource changed: '+path)
    sources=[Path(__file__),ROOT/'scripts/prepare_rebate_items_native_validation.py',
        ROOT/'scripts/fixtures/rebate_items_native_validation.cs',ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',
        ROOT/'scripts/test_rebate_confirmation_native.ps1',ROOT/'scripts/home_native_assets.py',ROOT/'scripts/prepare_partner_card_native.py',
        ROOT/'unity/Assets/Game/Runtime/Presentation/Home/OfflineNativeItemDetails.cs',
        ROOT/'unity/Assets/Game/Runtime/Presentation/Home/OfflineNativeItemDetailWindows.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/ItemDetailUI/ItemDetailDialog.cs']
    for key in ('outputs','images','language_font'):proof.pop(key,None)
    proof.update(installed_outputs=outputs,module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        shared_details=identity(ROOT/'assets/reference/pet-item-detail-native-source-manifest.json'),
        scope='The original direct rebate ItemDetailDialog path is verified in the complete independent Unity project with selected item/quality sprites, exact descriptions, original source visibility, real saved quantities, repeated closing and unchanged saves. General appearance-factory pages, rebate parent/entry, reward panels and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Use the selected rebate item source')
    for key in ('inputs','native_inputs','original_code','installed_outputs','module_sources'):
        for path,digest in proof[key].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native rebate item input/output changed: '+path)
    row=proof['shared_details']
    if identity(ROOT/row['path'])!=row:raise ValueError('The shared original item-detail binding changed')
    print('NATIVE_REBATE_ITEM_DETAILS_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--project',type=Path);parser.add_argument('--install',action='store_true')
    parser.add_argument('--record',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    work=args.work.resolve()
    if args.install:install(work,folder_name=FOLDER,result_name='rebate-items-result.json')
    elif args.record:record(work)
    elif args.project:transfer(work,args.project,folder_name=FOLDER)
    else:stage(work)
