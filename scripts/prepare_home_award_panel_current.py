"""Recover the fixed-source native award panel and its authored item template."""
import argparse
import json
from pathlib import Path

from current_native_ui_recovery import recover_roots
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_apk import ROOT
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
import prepare_home_airship_rebate_confirmation as shared

FOLDER='native-award-panel-roots'
STAGED='native-award-panel-current'
RECEIPT=ROOT/'assets/reference/home-award-panel-current-source-manifest.json'


def voucher_factory():
    source=OfficialSource();cache=source.prepared_path/'native-conversion'
    relative='ExportedProject/Assets/ScriptableConfig/Modules/ItemIcon/ItemIconManagerConfig.asset'
    checkpoint=json.loads((cache/'native-export-source-manifest.json').read_bytes())
    if checkpoint['manifest']!=source.version:raise ValueError('Use the fixed source icon factory')
    original,=[row for row in checkpoint['outputs'] if row['path']==relative]
    path=cache/'native-export'/relative
    if identity(path)['sha256']!=original['sha256']:raise ValueError('The original icon factory changed')
    from prepare_current_partner_native import documents
    import struct
    fields=next(iter(documents(path.read_text('utf-8-sig')).values()))['MonoBehaviour']
    types=fields['TypeList']
    if isinstance(types,str):
        raw=bytes.fromhex(types);types=struct.unpack('<'+'i'*(len(raw)//4),raw)
    if 16 in (fields['IdList'] or []) or 1 in types:raise ValueError('Review the changed native voucher icon override')
    prefab='Prefabs/UI/Item/ItemIconDefault.prefab';native=cache/'native-export/ExportedProject/Assets'/prefab
    from prepare_partner_card_native import guid
    metadata=Path(str(native)+'.meta')
    if guid(metadata)!=fields['DefPrefab']['guid']:raise ValueError('Resolve the original default voucher icon')
    for asset in (native,metadata):
        expected,=[row for row in checkpoint['outputs'] if row['path']==asset.relative_to(cache/'native-export').as_posix()]
        if identity(asset)['sha256']!=expected['sha256']:raise ValueError('The original default icon export changed')
    selected,=[row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage')) if row['path']=='Assets/'+prefab]
    code=source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs')
        for name in ('ItemIconManager','IconConfigPool')])
    return dict(config=identity(path),default_prefab=identity(native),default_prefab_metadata=identity(metadata),
        item_id=16,item_type=1,selection=selected,original_code=code,
        rule='No item-ID or currency-type override; use the original default icon through the existing shared native icon owner.')


class AwardResources(shared.RebateConfirmationResources):
    output_folder=STAGED
    extra_text_keys=('AwardPanel.CommonTitle',)
    def load(self,source_guid):
        obj=self.objects.get(source_guid)
        if obj is not None and obj.type.name=='Mesh':
            from home_native_prefab import load_mesh
            return load_mesh(self,source_guid,obj)
        return super().load(source_guid)
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'AwardPanel':'HomeCartWindowsUI/AwardPanel.cs','AwardContent':'HomeCartWindowsUI/AwardContent.cs',
            'AwardPanelItem':'HomeCartWindowsUI/AwardPanelItem.cs',
            'AwardLoopScrollRect':'BattleResultUI/AwardLoopScrollRect.cs',
            'AwardPanelLayoutElement':'WorldUI/AwardPanelLayoutElement.cs',
            'LoopScrollGridLayoutGroup':'WorldUI/LoopScroll/LoopScrollGridLayoutGroup.cs',
            'MultiLanguageTMPControler':'World/MainlineMiniMapHud/MultiLanguageTMPControler.cs',
            'NoDrawingRayCast':'WorldUI/NoDrawingRayCast.cs',
            'PreviewTool':'WorldUI/WorldPreviewTool.cs',
            'UIMesh':'WorldUI/UIMesh.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime/Official'/path)

    def prepare_documents(self,docs,data):
        previous=getattr(self,'language_texts',{});previous_inputs=getattr(self,'language_inputs',[])
        super().prepare_documents(docs,data)
        self.language_texts={**previous,**self.language_texts}
        # Source receipts are identical for the same native language input.
        if previous_inputs and previous_inputs!=self.language_inputs:raise ValueError('Native award language inputs disagree')
        (self.work/STAGED/'language.json').write_text(json.dumps(self.language_texts,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        item=json.loads((self.work/FOLDER/'AwardPanelItem.json').read_bytes())
        roots=[int(key) for key,row in item['documents'].items() if 'GameObject' in row and row['GameObject']['m_Name']=='AwardPanelItem']
        if len(roots)!=1:raise ValueError('Resolve the original native award item root')
        token=self.new_prefab_metadata('AwardPanelItem',item).decode().split('guid: ')[1].splitlines()[0]
        self.script_guids.add(token)
        for row in data['scripts']:
            if row['type']=='AwardLoopScrollRect':
                docs[str(row['nativeFileID'])]['MonoBehaviour']['DefaultPrefabSource']['Prefab']=dict(fileID=roots[0],guid=token,type=3)


def recover(work):
    source=OfficialSource();assets=read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    roots=[]
    for name in ('AwardPanel','AwardPanelItem'):
        path='Prefabs/UI/Award/'+name+'.prefab'
        row,=[row for row in assets if row['path']=='Assets/'+path]
        roots.append((name,row['bundle'],path))
    return recover_roots(work,roots,folder_name=FOLDER,generator=Path(__file__),
        code_paths=[source.prepared_path/'official-code/client-source'/(name+'.cs')
            for name in ('AwardPanel','AwardContent','AwardPanelItem','AwardPanelItemBase')])


def stage(work):
    work=work.resolve();source=OfficialSource()
    old_open=shared.open_selected_recovery;old_stage=shared.controls.stage
    shared.open_selected_recovery=lambda directory:old_open(directory,recovered_folder=FOLDER)
    # Reuse verified font/audio/localization and dependency restoration while
    # preserving both original roots in one binding operation.
    def selected_stage(directory,font_source_bytes=None,**kwargs):
        kwargs['names']=('AwardPanel','AwardPanelItem');kwargs['recovered_folder']=FOLDER
        return old_stage(directory,font_source_bytes=font_source_bytes,**kwargs)
    shared.controls.stage=selected_stage
    try:
        shared.stage(work,name='AwardPanel',folder_name=STAGED,resources=AwardResources,
            text_asset='award-panel-current-texts.json',native_adaptations=[dict(
                operation='Bind the focused original award presentation service and its actual icon owner. Keep separate native-container identities for these selected current roots and point the original loop source to the selected current AwardPanelItem.',
                retained='Complete authored root/item hierarchies, state-switcher fields, layout and row template, native delays, sequential reveal, click-through, window and item animations, original sounds, and reward-close callback order.')])
    finally:
        shared.controls.stage=old_stage;shared.open_selected_recovery=old_open
    path=work/STAGED/'source-manifest.json';proof=json.loads(path.read_bytes())
    binding=object.__new__(AwardResources)
    for row in proof['outputs']:
        if row['path'].endswith(('/AwardPanel.prefab.meta','/AwardPanelItem.prefab.meta')):
            name=Path(row['path']).name.split('.')[0];target=ROOT/row['staged']['path']
            target.write_bytes(binding.new_prefab_metadata(name,None));row['staged']=identity(target)
    proof['award_source']=source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs') for name in
        ('AwardPanel','AwardContent','AwardPanelItem','AwardPanelItemBase','AwardLoopScrollRect')])
    # The same fixed-source reveal animation is already installed by the shared
    # dungeon row. Its verified YAML retains empty root paths rather than null.
    receipt=ROOT/'assets/reference/dungeon-ui/current-award-row-source-manifest.json'
    prior=json.loads(receipt.read_bytes());reused=[]
    if prior['manifest']!=source.version:raise ValueError('Use the fixed-source shared award animation')
    for key,dependency in proof['dependencies'].items():
        if dependency['type']!='AnimationClip' or not dependency.get('output','').endswith('AwardPanelItem_Show.anim'):continue
        original=prior['dependencies'][key]
        if original['source']!=dependency['source'] or original['original_sha256']!=dependency['original_sha256']:
            raise ValueError('The shared reveal animation has another original source')
        installed=[row for row in prior['installed_outputs'] if row['path'].endswith('/'+dependency['output'])]
        if len(installed)!=1:raise ValueError('Resolve the installed original reveal animation')
        expected=installed[0];raw=(ROOT/expected['path']).read_bytes()
        if identity(ROOT/expected['path'])!=expected:raise ValueError('The verified shared reveal animation changed')
        row,=[row for row in proof['outputs'] if row['path'].endswith('/'+dependency['output'])]
        target=ROOT/row['staged']['path']
        from prepare_current_partner_native import documents
        current=documents(target.read_text('utf-8-sig'));canonical=documents(raw.decode('utf-8-sig').replace('\r\n','\n'))
        def restore_paths(value,expected):
            if isinstance(value,dict) and isinstance(expected,dict):
                return {k:('' if k=='path' and v is None and expected.get(k)=='' else restore_paths(v,expected.get(k))) for k,v in value.items()}
            if isinstance(value,list) and isinstance(expected,list) and len(value)==len(expected):
                return [restore_paths(v,e) for v,e in zip(value,expected)]
            return value
        if restore_paths(current,canonical)!=canonical:raise ValueError('Review differing native reveal animation payloads')
        target.write_bytes(raw);row['staged']=identity(target)
        reused.append(dict(manifest=identity(receipt),original=key,asset=expected))
    proof['reused_current_assets']=reused
    path.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def record(work):
    work=work.resolve();proof=json.loads((work/STAGED/'source-manifest.json').read_bytes())
    result=json.loads((work/'rebate-award-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the current native award exercise first')
    tested=json.loads((work/'rebate-award-fixture-inputs.json').read_bytes())
    for path,digest in tested['inputs'].items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native award validation input changed: '+path)
    reference=work/'source/unity/Assets/HomeCurrencyWindowsNativeValidation/CurrentAwardSourceReference.cs'
    import hashlib
    if hashlib.sha256(reference.read_bytes()).hexdigest()!=tested['original_merge_reference_sha256']:
        raise ValueError('The unchanged compiled original merge reference changed')
    installed=json.loads((work/STAGED/'installed-outputs.json').read_bytes())
    for path,digest in installed.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Installed native award asset changed: '+path)
    for row in proof['runtime_scripts'].values():
        if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Restage the current native award component: '+row['path'])
    runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[Path(__file__),ROOT/'scripts/prepare_home_award_panel_runtime.py',
        ROOT/'scripts/prepare_rebate_award_native_validation.py',ROOT/'scripts/fixtures/rebate_award_native_validation.cs',
        ROOT/'scripts/test_rebate_confirmation_native.ps1',ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',
        ROOT/'scripts/home_native_prefab.py',runtime/'Presentation/Home/OfflineHomeCartServices.cs',
        runtime/'Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
        runtime/'Presentation/Home/OfflineHomeBedAwards.cs',runtime/'Presentation/Home/OfflineNativeItemDetails.cs',
        runtime/'Presentation/Home/OfflineNativeItemDetailWindows.cs',
        runtime/'Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs']
    for name in ('OfflineHomeAwardPanel','OfflineHomeAwardPanelServices','OfflineHomeNativeLanguage'):
        sources.extend(runtime/'Presentation/Home'/(name+suffix) for suffix in ('.cs','.cs.meta'))
    selections=[]
    for row in proof['prefabs']:
        selection=dict(row['selection'])
        for key in ('output','subtree'):selection.pop(key,None)
        selections.append(selection)
    data=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],original_code=proof['award_source'],
        original_prefabs=selections,shared_runtime=identity(ROOT/'assets/reference/home-award-panel-runtime-source-manifest.json'),
        module_sources={row['path']:row['sha256'] for row in map(identity,sources)},installed_outputs=installed,
        shared_icon_owner=identity(ROOT/'assets/reference/home-award-queue-native-source-manifest.json'),
        shared_item_details=identity(ROOT/'assets/reference/home-rebate-item-details-source-manifest.json'),
        voucher_factory=voucher_factory(),
        native_dependencies=proof['dependencies'],reused_current_assets=proof['reused_current_assets'],
        language=proof['language'],audio=proof['audio'],adaptations=proof['native_adaptations'],
        scope='Fixed-source complete original award panel and row installed. Independent complete Unity project checks original mesh import before rendering, focused native services, exact compiled original merge behavior, actual committed voucher receipts, original reveal/close guard, actual voucher-detail pointer input, unchanged saves and disposal. The selected voucher icon uses the existing proven shared native icon owner; appearance icon factory, take/confirmation integration, building entry and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    from prepare_home_award_panel_runtime import verify as verify_runtime
    verify_runtime();proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Use the fixed current award source')
    for field in ('original_code','module_sources','installed_outputs'):
        for path,digest in proof[field].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Current native award source changed: '+path)
    for field in ('shared_runtime','shared_icon_owner','shared_item_details'):
        row=proof[field]
        if identity(ROOT/row['path'])!=row:raise ValueError('Current native award shared owner changed: '+row['path'])
    for row in proof['reused_current_assets']:
        if identity(ROOT/row['asset']['path'])!=row['asset']:raise ValueError('Shared current native reveal animation changed')
    factory=proof['voucher_factory']
    for field in ('config','default_prefab','default_prefab_metadata'):
        if identity(ROOT/factory[field]['path'])!=factory[field]:raise ValueError('Original voucher icon factory changed')
    for path,digest in factory['original_code'].items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Original voucher factory code changed')
    print('CURRENT_AWARD_PANEL_NATIVE_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--stage',action='store_true');parser.add_argument('--project',type=Path)
    parser.add_argument('--install',action='store_true');parser.add_argument('--record',action='store_true')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    if args.install:shared.install(args.work,folder_name=STAGED,result_name='rebate-award-result.json')
    elif args.record:record(args.work)
    elif args.stage:stage(args.work)
    elif args.project:shared.transfer(args.work,args.project,folder_name=STAGED)
    else:recover(args.work)
