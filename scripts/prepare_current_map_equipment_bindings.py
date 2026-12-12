"""Bind current original map equipment tables and verify retained shared readers."""
from official_source import current_version
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_mainline_shared_world_data import meta

RUNTIME = ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMapEquipmentPresentation'
DEST = ROOT/'unity/Assets/Official/World/Shared/SharedEquipmentConfiguration'
RECEIPT = ROOT/'assets/reference/official-map/current-map-equipment-bindings-source-manifest.json'
SHARED = ROOT/'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
SHARED_SHA = '5ff2019c868764f8e6afa6a5ff3bd569d4e3d39365a39dc0327a738391e8b64d'
NAMES = ('EquipAgentComponent','EquipInfo','EquipInfoParser','EquipTypeInfo','EquipTypeInfoParser','TbEquipInfo','TbEquipTypeInfo')

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def tokens(text): return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))

def bodies(text, pattern):
    result = []
    for match in re.finditer(pattern, text):
        start = text.index('{',match.end()); end=start+1;depth=1
        while depth:
            depth += (text[end]=='{')-(text[end]=='}');end+=1
        result.append(tokens(text[start:end]))
    return result

def verify_readers(source, work):
    if sha(SHARED) != SHARED_SHA: raise ValueError('Installed current shared assembly differs')
    provenance=json.loads((ROOT/'assets/reference/official-map/current-shared-map-resources-source-manifest.json').read_text('utf8'))
    row,=[v for v in provenance['outputs'] if v['path']==SHARED.relative_to(ROOT).as_posix()]
    if provenance['manifest']!=current_version() or row['sha256']!=SHARED_SHA or sha(ROOT/row['native']['path'])!=SHARED_SHA:
        raise ValueError('Installed current shared assembly provenance differs')
    directory=work/'equipment-shared-sources';directory.mkdir(exist_ok=True)
    evidence=[]
    for name in NAMES:
        with (directory/(name+'.log')).open('wb') as log:
            subprocess.run([str(ROOT/'.tools/dotnet/dotnet.exe'),
                str(ROOT/'.tools/ilspycmd/tools/net10.0/any/ilspycmd.dll'),'-t','Common.'+name,
                '-o',str(directory),str(SHARED)],stdout=log,stderr=subprocess.STDOUT,check=True)
        old=(directory/('Common.'+name+'.decompiled.cs')).read_text('utf8')
        current=(source/(name+'.cs')).read_text('utf-8-sig')
        if name in ('EquipAgentComponent','EquipInfoParser','TbEquipInfo','TbEquipTypeInfo'):
            if tokens(old)!=tokens(current): raise ValueError('Original shared class differs: '+name)
            evidence.append(dict(type=name,scope='whole class',tokens_sha256=hashlib.sha256(tokens(current).encode()).hexdigest()))
        else:
            patterns=[r'public '+name+r'\(ByteBuf\b'] if name in ('EquipInfo','EquipTypeInfo') else [
                r'public override void PostParse\(\)',r'public int CanEquip\(Profession profession, ItemType type\)',
                r'public int CanEquip\(Profession profession, ItemType type, EquipPos pos\)']
            if name=='EquipInfo': patterns.append(r'public void PostParse\(\)')
            for pattern in patterns:
                a,b=bodies(old,pattern),bodies(current,pattern)
                if not a or a!=b: raise ValueError('Original shared equipment method differs: '+name+' '+pattern)
                evidence.append(dict(type=name,method_pattern=pattern,bodies=len(a),tokens_sha256=hashlib.sha256('\n'.join(b).encode()).hexdigest()))
    return evidence

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    if RECEIPT.exists():
        for path,expected in json.loads(RECEIPT.read_text('utf8'))['outputs'].items():
            if sha(ROOT/path)!=expected:raise ValueError('Preserve changed equipment table: '+path)
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/common-source/Common'
    inputs=source.verify_code_files([code/(name+'.cs') for name in NAMES]+[
        code/'PlayerItemDataWrap.cs',code/'PlayerItemData.cs',code/'ItemInfo.cs',
        code/'EquipPos.cs',code/'PlayerViewPart.cs'])
    compatibility=verify_readers(code,work)
    folder=DEST/'Resources/MainlineSharedWorld/EquipmentConfiguration';folder.mkdir(parents=True,exist_ok=True)
    apk=CurrentNativeApk(source.prepared_path/'native-conversion',source.version)
    tables=[];entries=[]
    try:
        for table,config in [('equip_type','EquipTypeInfo'),('equip','EquipInfo')]:
            obj=apk.asset('config_luban','/'+table+'.g.bytes');raw=obj.read().m_Script.encode('utf8','surrogateescape')
            target=folder/(table+'.g.bytes');target.write_bytes(raw);meta(target)
            digest=sha(target);tables.append(dict(apk.provenance(obj),sha256=digest))
            entries.append(dict(Config=config,Resource='MainlineSharedWorld/EquipmentConfiguration/'+table+'.g',
                OriginalPath='Config/Luban/'+table+'.g.bytes',Sha256=digest))
        catalog=folder/'catalog.json';catalog.write_text(json.dumps(dict(Manifest=source.version,Entries=entries),indent=2)+'\n','utf8',newline='\n');meta(catalog)
    finally:apk.close()
    for directory in [DEST,*sorted(p for p in DEST.rglob('*') if p.is_dir())]:meta(directory)
    for path in [RUNTIME,*RUNTIME.iterdir()]:
        if path.suffix!='.meta':meta(path)
    inputs[SHARED.relative_to(ROOT).as_posix()]=sha(SHARED)
    for path in [Path(__file__),ROOT/'assets/reference/official-map/current-shared-map-resources-source-manifest.json',
                 ROOT/'scripts/fixtures/map_equipment_shared_checks.cs',
                 ROOT/'scripts/prepare_current_map_equipment_shared_validation.py',
                 *sorted(p for p in RUNTIME.iterdir() if p.is_file())]:
        inputs[path.relative_to(ROOT).as_posix()]=sha(path)
    outputs={p.relative_to(ROOT).as_posix():sha(p) for p in [Path(str(DEST)+'.meta'),*DEST.rglob('*'),Path(str(RUNTIME)+'.meta')] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,tables=tables,
        installed_shared=dict(manifest=source.version,path=SHARED.relative_to(ROOT).as_posix(),sha256=SHARED_SHA,
            verified_current_equipment_compatibility=compatibility),outputs=outputs,
        scope='Current complete equipment tables with original shared deserialization, parser PostParse and CanEquip; live read projections of the owning original component/item. Resource services, full 3001 prefab, formal player binding and playthrough remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Bound current original map equipment tables and shared state projections',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
