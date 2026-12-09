"""Stage the required current quick-buy group, selected item and icon dependencies."""
import argparse, copy, hashlib, json, re, subprocess, uuid
from pathlib import Path
import yaml
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from current_native_apk import CurrentNativeApk
from official_manifest import read_asset_manifest
from npc_travel_language import language
from prepare_current_partner_native import documents
from prepare_unity_profession_skill_icons import ProfessionSprites
from stage_current_partner_detail_window_prefab import PrefabDumper
from inventory_resource_source_versions import sha

RULES='unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'
TEXTS='unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-texts.json'
IMAGES='unity/Assets/Game/Resources/Home/OfflineHomeCurrencyImages.asset'
GROUPS='unity/Assets/Game/Resources/QuickBuy/quick-buy-groups.json'

def stage(work):
    assert work.parent==ROOT/'output/validation'
    source=OfficialSource();inputs={};outputs={};native=[]
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    def read(path):
        assert path not in dirty,path
        raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    base=json.loads(read(RULES));texts=json.loads(read(TEXTS));image_raw=read(IMAGES)
    c=Constructors(source.prepared_path/'official-code')
    mapping={name.rsplit('/',1)[-1]:kind for kind,name in re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)',c.source('Tables'))}
    tables={}
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name!='TextAsset':continue
            name=obj.read().m_Name.rsplit('/',1)[-1].removesuffix('.g')
            if name not in {'item','quick_buy','quick_buy_limit_group','item_count_limit','level_number'}:continue
            payload=obj.read().m_Script.encode('utf8','surrogateescape')
            path=(source.prepared_path/('official-data/'+name+'.g.bytes')).relative_to(ROOT).as_posix()
            assert payload==read(path)
            tables[name]=c.table(payload,mapping[name]);native.append(dict(table=name,source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()),payload_sha256=sha(payload),constructor=mapping[name]))
        selected={row['ItemId'] for row in base['tables']['quick_buy']}
        groups=[row for row in tables['quick_buy_limit_group'] if row['NormalItemId'] in selected or row['EnhancedItemId'] in selected]
        needed={row[key] for row in groups for key in ('NormalItemId','EnhancedItemId')}
        assert needed=={105,110}
        for name,key in [('quick_buy','ItemId'),('item','ClassId')]:
            existing={row[key] for row in base['tables'][name]}
            base['tables'][name].extend(row for row in tables[name] if row[key] in needed-existing)
        for info in base['tables']['quick_buy']:
            assert info['ItemId'] not in needed or info in tables['quick_buy']
        # Only source-required coefficient and inventory-limit rows are added.
        scales={row[key] for row in base['tables']['quick_buy'] if row['ItemId'] in needed for key in ('SubRankScaleId','LevelScaleId')}-{0}
        existing={row['Id'] for row in base['tables']['level_number']}
        base['tables']['level_number'].extend(row for row in tables['level_number'] if row['Id'] in scales-existing)
        existing={row['ClassId'] for row in base['tables']['item_count_limit']}
        base['tables']['item_count_limit'].extend(row for row in tables['item_count_limit'] if row['ClassId'] in needed-existing)
        # Resolve exactly the two selectable native item icons.
        assets=read_asset_manifest(source.manifest_bytes('DefaultPackage',apk.archive))
        images=next(iter(documents(image_raw.decode('utf8')).values()))['MonoBehaviour']
        converter=ProfessionSprites(apk);converter.folder=ROOT/'unity/Assets/Official/Home/UI/CurrencyWindows/QuickBuyItems'
        original_write=converter.write
        def write(kind,obj,fields):
            row=original_write(kind,obj,fields);path=ROOT/row['path'];meta=Path(str(path)+'.meta')
            guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-home-quick-buy:'+row['identity']).hex
            converter.outputs[meta]=converter.outputs[meta].replace(row['guid'].encode(),guid.encode());row['guid']=guid
            return row
        converter.write=write
        for item_id in sorted(needed):
            item=next(row for row in tables['item'] if row['ClassId']==item_id)
            address='Assets/Image/'+item['RawIcon']
            if any(row['Path']==address for row in images['Entries']):continue
            asset,=[row for row in assets if row.get('address')==address or row['path'].removesuffix('.png')==address]
            obj,=[ptr.deref() for path,ptr in apk.container(asset['bundle']) if path==asset['path'] and ptr.deref().type.name=='Sprite']
            sprite=converter.sprite(obj)
            images['Entries'].append(dict(Path=address,AssetGuid=asset['guid'],Asset=dict(fileID=21300000,guid=sprite['guid'],type=2)))
        outputs.update({p.relative_to(ROOT).as_posix():raw for p,raw in converter.outputs.items()})
        image_payload=image_raw[:image_raw.index(b'--- !u!')]+b'--- !u!114 &11400000\n'+yaml.dump({'MonoBehaviour':images},Dumper=PrefabDumper,sort_keys=False,allow_unicode=True,width=1000000).encode()
        outputs[IMAGES]=image_payload
        assert sha(read(apk.native_union_identity['path']))==apk.native_union_identity['sha256']
    keys={row['key'] for row in texts['texts']}|{'item_105_name','QUICK_BUY_CONDITION_NOT_MET','QUICK_BUY_DAILY_LIMIT','ui_quick_buy_own_count'}
    values,lang=language(keys,source)
    assert keys<=values.keys(),keys-values.keys()
    texts['texts']=[dict(key=key,text=values[key]) for key in sorted(keys)]
    outputs[RULES]=(json.dumps(base,ensure_ascii=False,indent=2)+'\n').encode()
    outputs[TEXTS]=(json.dumps(texts,ensure_ascii=False,indent=2)+'\n').encode()
    # Native ServerInfoManager uses CN when no remote region is supplied.
    code=source.prepared_path/'official-code'
    names=['common-source/Common/QuickBuyLimitUtils.cs','common-source/Common/QuickBuyLimitGroupInfo.cs','common-source/Common/PlayerQuickBuyDataExt.cs','common-source/Common/ServerInfoManager.cs','launch-source/Common/RegionCodeEnum.cs','client-source/QuickBuyDialog.cs','client-source/QuickBuyItemOptions.cs','client-source/QuickBuyUtils.cs','framework-source/PreviewTool.cs','common-source/BroadcastManager.cs','common-source/Common/ErrCode.cs']
    verified=source.verify_code_files([code/name for name in names]);inputs.update(verified)
    assert 'return RegionCodeEnum.CN;' in (code/'common-source/Common/ServerInfoManager.cs').read_text()
    assert re.search(r'\{\s*CN\s*,', (code/'launch-source/Common/RegionCodeEnum.cs').read_text())
    outputs[GROUPS]=(json.dumps(dict(manifest=source.version,region=0,groups=groups),ensure_ascii=False,indent=2)+'\n').encode()
    for path in (GROUPS,GROUPS.rsplit('/',1)[0]):
        if not (ROOT/(path+'.meta')).exists():
            outputs[path+'.meta']=('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs-current-quick-buy/'+path).hex+'\n'+('folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n' if '.' not in Path(path).name else 'TextScriptImporter:\n  externalObjects: {}\n')).encode()
    for folder in {str(Path(path).parent).replace('\\','/') for path in outputs if '/QuickBuyItems/' in path}:
        if not (ROOT/(folder+'.meta')).exists():outputs[folder+'.meta']=('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs-current-quick-buy/'+folder).hex+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    rows=[]
    for path,raw in outputs.items():
        target=work/'quick-buy-data-stage'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        rows.append(dict(path=path,sha256=sha(raw),previous_sha256=sha((ROOT/path).read_bytes()) if (ROOT/path).exists() else None,staged=target.relative_to(ROOT).as_posix()))
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=rows,native_tables=native,language=lang,groups=groups,sprites=list(converter.sprites.values()),textures=list(converter.textures.values()),installed=False,operation='Only the existing quick-buy window and the two source-selected normal/enhanced item dependencies. Preserve existing table rows, GUIDs and price formulas. Reuse current native hierarchy dependencies. Local CN region follows the original no-server default; common daily counters and sticky unlocked group state share atomic inventory transactions.')
    (work/'home-quick-buy-data-plan.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged required quick-buy data:',len(rows),'outputs',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);stage(p.parse_args().work.resolve())
