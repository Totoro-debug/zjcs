"""Recover the original reusable payment information table and fixed-source CNY rows."""
import argparse
import hashlib
import json
import re
import subprocess
import uuid
from pathlib import Path
from official_apk import ROOT, Apk
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources, open_selected_recovery, transfer
from prepare_home_airship_rebate_confirmation import install
import prepare_current_dungeon_controls as controls

FOLDER='native-pay-info-table-assets'
RECOVERED='native-pay-info-table'
MODULE='unity/Assets/Game/Runtime/Official/PayInfoTableUI'
RECEIPT=ROOT/'assets/reference/home-pay-info-table-source-manifest.json'

def metadata(path,folder=False):
    importer=('folderAsset: yes\nDefaultImporter:\n' if folder else 'MonoImporter:\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n' if path.endswith('.cs') else 'AssemblyDefinitionImporter:\n')
    return ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:'+path).hex+'\n'+importer+'  externalObjects: {}\n').encode()

def port():
    source=OfficialSource();code=source.prepared_path/'official-code/client-source'
    paths=[code/(name+'.cs') for name in ('PayInfoTableDialog','PayInfoTableRowItem')]
    source.verify_code_files(paths)
    folder=ROOT/MODULE;folder.mkdir(exist_ok=True)
    for path in paths:
        text=path.read_text('utf8')
        text=re.sub(r'^using Common;\n','',text,flags=re.M)
        text=re.sub(r'^\[UIWindow\([^\n]+\n','',text,flags=re.M)
        text=re.sub(r'^\s*//IL_[^\n]+\n','\n',text,flags=re.M)
        text=text.replace('MultiLanguageText','WorldMultiLanguageText').replace('LanguageUtils.TextKeyArgWrap','ProfessionRuleTextKeyArg')
        if path.stem=='PayInfoTableDialog':
            text=text.replace('UIUtils.Instantiate(', 'InstantiateOriginal(')
            old='\t\tRuleTipInfoParser ruleTipInfoParser = Parsers.Instance.RuleTipInfoParser;'
            if text.count(old)!=1:raise ValueError('Review original rule-parser binding')
            text=text.replace(old,'\t\tIProfessionRuleTipData ruleTipInfoParser = rules ?? throw new InvalidOperationException("Original payment rule data is unbound.");')
            opening='public class PayInfoTableDialog : MonoBehaviour\n{'
            bind='''
    private IProfessionRuleTipData rules;
    private Func<GameObject,Transform,GameObject> instantiate;
    public void Bind(IProfessionRuleTipData rules, Func<GameObject,Transform,GameObject> instantiate)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original payment table before activation.");
        this.rules=rules??throw new ArgumentNullException(nameof(rules));
        this.instantiate=instantiate??throw new ArgumentNullException(nameof(instantiate));
    }
    private GameObject InstantiateOriginal(GameObject prefab,Transform parent)
    {
        var root=instantiate(prefab,parent);
        root.transform.localPosition=Vector3.zero;
        root.transform.localRotation=Quaternion.identity;
        root.transform.localScale=Vector3.one;
        root.SetActive(true);
        return root;
    }
'''
            if text.count(opening)!=1:raise ValueError('Review original table class')
            text=text.replace(opening,opening+bind)
        text='// Fixed-source original table controller; presentation/resource boundaries are explicit.\nusing System;\nusing Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\nusing Object=UnityEngine.Object;\nnamespace Zjcs.Official.PayInfoTableUI\n{\n'+text+'\n}\n'
        target=folder/path.name;target.write_text(text,'utf8',newline='\n')
        Path(str(target)+'.meta').write_bytes(metadata(MODULE+'/'+path.name))
    assembly=folder/'Zjcs.Official.PayInfoTableUI.asmdef'
    assembly.write_text(json.dumps(dict(name='Zjcs.Official.PayInfoTableUI',references=['Unity.ugui','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI']),indent=2)+'\n','utf8',newline='\n')
    Path(str(assembly)+'.meta').write_bytes(metadata(MODULE+'/'+assembly.name))
    Path(str(folder)+'.meta').write_bytes(metadata(MODULE,True))

def configuration():
    source=OfficialSource();inputs={};raw_tables={}
    with Apk.current() as apk:
        constructors=Constructors(source.prepared_path/'official-code')
        for name,table in (('money_cost','TbMoneyCostInfo'),('rule_tip','TbRuleTipInfo')):
            obj=apk.asset('config_luban','/'+name+'.g.bytes');raw=obj.read().m_Script.encode('utf8','surrogateescape')
            raw_tables[name]=constructors.table(raw,table)
            inputs[name]=dict(source=apk.provenance(obj),sha256=hashlib.sha256(raw).hexdigest(),constructor=table,
                constructor_code=source.verify_code_files([source.prepared_path/'official-code/common-source/Common'/(item+'.cs')
                    for item in (table,table.removeprefix('Tb'))]))
    seen=set();rows=[]
    # MoneyCostInfoParser.GetPriceOrderList keeps the first shown row for each
    # Float32 CNY price in native table order, then sorts selected IDs.
    for row in raw_tables['money_cost']:
        price=row['CurrencyCost'][0]
        if row['IsShow'] and price not in seen:
            seen.add(price);rows.append(dict(id=row['Id'],price=price,voucher=row['VoucherValue'][0],star=row['StartValueGet'][0]))
    rows.sort(key=lambda row:row['id'])
    rules={}
    for key in ('PayVoucherRule','AccumulatedPayRule'):
        orders=sorted(row['Order'] for row in raw_tables['rule_tip'] if row['RuleKey']==key)
        if orders.count(0)!=1:raise ValueError('Original rule title is missing: '+key)
        rules[key]=dict(title='rule_tip_'+key+'_0',tips=['rule_tip_'+key+'_'+str(value) for value in orders if value>0])
    return dict(manifest=source.version,rows=rows,rules=rules),inputs

class TableResources(RebateConfirmationResources):
    output_folder=FOLDER
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'PayInfoTableDialog':'Official/PayInfoTableUI/PayInfoTableDialog.cs',
            'PayInfoTableRowItem':'Official/PayInfoTableUI/PayInfoTableRowItem.cs',
            'TipInfo':'Official/ProfessionUI/TipInfo.cs',
            'RuleTipNumer':'Official/HomeHangUpWindowsUI/RuleTipNumer.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)

def stage(work):
    work=controls.work_directory(work);port();config,inputs=configuration()
    static_keys=set()
    for name in ('PayInfoTableDialog','PayInfoTableRowItem'):
        data=json.loads((work/RECOVERED/(name+'.json')).read_bytes())
        static_keys.update(data['documents'][str(row['nativeFileID'])]['MonoBehaviour']['myKey']
            for row in data['scripts'] if row['type']=='MultiLanguageText')
    static_keys-={'',None,'{0}'}
    TableResources.extra_text_keys=tuple(['UI_Cost_CNY','ui_voucher_table_column1','ui_voucher_table_column2',
        'ui_accumulated_pay_table_column1','ui_accumulated_pay_table_column2']+
        [key for rule in config['rules'].values() for key in [rule['title'],*rule['tips']]]+sorted(static_keys))
    recovery,recovered=open_selected_recovery(work,RECOVERED)
    controls.open_current_recovery=lambda _:(recovery,recovered)
    leave=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    row,=[row for row in leave['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    font=(ROOT/row['path']).read_bytes()
    if hashlib.sha256(font).hexdigest()!=row['sha256']:
        directory=Path(subprocess.check_output(['git','rev-parse','--absolute-git-dir'],cwd=ROOT,text=True).strip())
        digest=row['sha256'];font=(directory/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
    controls.stage(work,names=('PayInfoTableDialog','PayInfoTableRowItem'),folder_name=FOLDER,resources=TableResources,
        recovered_folder=RECOVERED,resource_folder='HomeAirship/Rebate/PayInfoTable',
        dependency_root='unity/Assets/Official/Home/Airship/Rebate/PayInfoTable',font_source_bytes=font)
    folder=work/FOLDER;proof=json.loads((folder/'source-manifest.json').read_bytes())
    proof['configuration_inputs']=inputs
    source=OfficialSource();code=source.prepared_path/'official-code'
    proof['original_code']=source.verify_code_files([code/path for path in (
        'client-source/PayInfoTableDialog.cs','client-source/PayInfoTableRowItem.cs','client-source/PayInfoTableUtils.cs',
        'client-source/MainlandPayHandle.cs','client-source/TipInfo.cs','client-source/RuleTipNumer.cs',
        'common-source/Common/MoneyCostInfoParser.cs','common-source/Common/RuleTipInfoParser.cs')])
    for name,data in (('pay-info-table-data.json',config),('pay-info-table-texts.json',json.loads((folder/'language.json').read_bytes()))):
        relative='unity/Assets/Game/Resources/HomeAirship/Rebate/'+name
        for target,raw in ((relative,(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()),
            (relative+'.meta',('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:'+relative).hex+'\nTextScriptImporter:\n  externalObjects: {}\n').encode())):
            path=folder/'staged'/target;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            proof['outputs'].append(dict(path=target,previous=None,staged=identity(path)))
    (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def record(work):
    proof=json.loads((work/FOLDER/'source-manifest.json').read_bytes())
    result=json.loads((work/'rebate-table-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Run the complete native payment table first')
    tested=json.loads((work/'rebate-table-fixture-inputs.json').read_bytes())['inputs']
    for path,digest in tested.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native payment-table validation input changed: '+path)
    config,inputs=configuration()
    if config!=json.loads((ROOT/'unity/Assets/Game/Resources/HomeAirship/Rebate/pay-info-table-data.json').read_bytes()):
        raise ValueError('Installed payment rows differ from the selected original configuration')
    proof['configuration_inputs']=inputs
    sources=[Path(__file__),ROOT/'scripts/prepare_rebate_table_native_validation.py',
        ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',ROOT/'scripts/test_rebate_confirmation_native.ps1',
        ROOT/'scripts/fixtures/rebate_table_native_validation.cs',ROOT/(MODULE+'.meta'),
        *sorted((ROOT/MODULE).iterdir()),ROOT/'unity/Assets/Game/Runtime/Offline/Commerce/OfflinePayInfoTableData.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Commerce/OfflinePayInfoTableData.cs.meta',
        ROOT/'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs']
    originals=[]
    for row in proof['prefabs']:
        selection=dict(row['selection'])
        for key in ('output','subtree'):selection.pop(key,None)
        originals.append(selection)
    installed=json.loads((work/FOLDER/'installed-outputs.json').read_bytes())
    for path,digest in installed.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Installed native table changed: '+path)
    data=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],original_code=proof['original_code'],
        original_prefabs=originals,configuration_inputs=proof['configuration_inputs'],language=proof['language'] if 'language' in proof else json.loads((work/FOLDER/'language-source.json').read_bytes()),
        installed_outputs=installed,module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        scope='Complete original reusable payment table and rows installed. Independent complete Unity project verifies native row values/order, description templates, alternating colors, scrolling, closing, repeated openings and unchanged real save. Rebate page integration and Player remain pending.')
    RECEIPT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def verify():
    data=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if data['manifest']!=source.version or data['apk_sha256']!=source.apk_sha256:raise ValueError('Fixed payment-table source changed')
    for key in ('module_sources','installed_outputs','original_code'):
        for path,digest in data[key].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native payment table changed: '+path)
    for row in data['configuration_inputs'].values():
        for path,digest in row['constructor_code'].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native payment table constructor changed: '+path)
    print('NATIVE_PAY_INFO_TABLE_SOURCE_VERIFIED',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',type=Path);p.add_argument('--project',type=Path)
    p.add_argument('--install',action='store_true');p.add_argument('--record',action='store_true');p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:p.error('--work is required')
    if args.install:install(args.work,folder_name=FOLDER,result_name='rebate-table-result.json')
    elif args.record:record(args.work)
    elif args.project:transfer(args.work,args.project,folder_name=FOLDER)
    else:stage(args.work)
