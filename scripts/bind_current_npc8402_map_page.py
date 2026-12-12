"""Bind the current NPC 8402 map page to existing current material/texture assets."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from official_apk import ROOT
from prepare_current_partner_native import documents


MATERIAL='unity/Assets/Official/World/Map/13/NativeEntityMaterials/4d735e1c27fce8d8a947d431d00e12e3/-2812753711028434485.mat'
TEXTURE='unity/Assets/Official/Dungeons/Actors/Textures/e5184a69175a9733.asset'
MATERIAL_KEY='CAB-b9b1514d5b015c219a6e35eb0745556e:Material:-2812753711028434485'
TEXTURE_KEY='Assets/AppearanceAssets/Npc/npc_middle_model/Atlas/High/map.png'


def bind(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    destination=ROOT/'assets/reference/official-map/current-npc8402-map-page-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    npc_path=ROOT/'assets/reference/official-map/current-shared-npc-skeleton-data-source-manifest.json'
    window_path=ROOT/'assets/reference/dungeon-ui/current-window-source-manifest.json'
    npc_raw,window_raw=npc_path.read_bytes(),window_path.read_bytes()
    npc,window=json.loads(npc_raw),json.loads(window_raw)
    stage_raw=(work/'current-npc-skeleton-data.json').read_bytes()
    if sha(stage_raw)!=npc['source_extraction']['staged_plan_sha256']:raise ValueError('Current NPC extraction changed')
    stage=json.loads(stage_raw)
    if npc['manifest']!=current_version() or window['manifest']!=npc['manifest'] or window['apk_sha256']!=npc['apk_sha256']:
        raise ValueError('Existing dependencies belong to another selected source')
    model,=[r for r in stage['skeletons']if r['name']=='npc_middle_model_SkeletonData']
    official_material=model['atlases'][0]['materials'][0]['source']
    if official_material['path_id']!='-2812753711028434485' or official_material['fields']['m_Name']!='npc_middle_model_map':
        raise ValueError('Official current atlas material order changed')
    bindings=[]
    def visit(value):
        if isinstance(value,dict):
            if value.get('address')==TEXTURE_KEY and value.get('source',{}).get('path_id')=='8281451777613581642':bindings.append(value)
            for child in value.values():
                if isinstance(child,(dict,list)):visit(child)
        elif isinstance(value,list):
            for child in value:visit(child)
    visit(window['high_atlas'])
    texture_binding,=bindings
    installed={r['path']:r['sha256']for r in window['installed_outputs']}
    if sha((ROOT/TEXTURE).read_bytes())!=installed[TEXTURE] or sha((ROOT/(TEXTURE+'.meta')).read_bytes())!=installed[TEXTURE+'.meta']:
        raise ValueError('Existing current full map texture changed')
    material_raw,material_meta=(ROOT/MATERIAL).read_bytes(),(ROOT/(MATERIAL+'.meta')).read_bytes()
    current_proofs=[]
    for path in (ROOT/'assets/reference/official-map').glob('current*source-manifest.json'):
        data=json.loads(path.read_bytes())
        if data.get('manifest')!=npc['manifest']:continue
        for row in data.get('outputs',[]):
            if isinstance(row,dict)and row.get('path')==MATERIAL:
                if row['sha256']!=sha(material_raw)or row['meta_sha256']!=sha(material_meta):raise ValueError('Current map material changed')
                current_proofs.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path.read_bytes())))
    if len(current_proofs)!=1:raise ValueError('Require a unique current installed map material proof')
    material_guid,=re.findall(rb'^guid: ([a-f0-9]{32})',material_meta,re.M)
    texture_guid,=re.findall(rb'^guid: ([a-f0-9]{32})',(ROOT/(TEXTURE+'.meta')).read_bytes(),re.M)
    if texture_guid.decode()!=texture_binding['pointer']['guid']:raise ValueError('Current map texture binding GUID changed')
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    plans=[]
    for suffix,key,guid,file_id in [('material',MATERIAL_KEY,material_guid.decode(),2100000),('texture',TEXTURE_KEY,texture_guid.decode(),2800000)]:
        name=f'unity/Assets/Game/Resources/Map13/Native/npc-follower-{suffix}-catalog.asset'
        if name in dirty or name+'.meta'in dirty:raise ValueError('Concurrent follower catalog changes')
        raw=(ROOT/name).read_bytes();meta=(ROOT/(name+'.meta')).read_bytes()
        docs=documents(raw.decode().replace('\r\n','\n'));body=docs[11400000]['MonoBehaviour']
        if any(r['OfficialPath']==key for r in body['Bindings']):raise ValueError('Map page is already bound')
        newline=b'\r\n'if b'\r\n'in raw else b'\n'
        addition=f'  - OfficialPath: {key}\n    Asset: {{fileID: {file_id}, guid: {guid}, type: 2}}\n'.encode().replace(b'\n',newline)
        payload=raw+addition
        updated=documents(payload.decode().replace('\r\n','\n'))[11400000]['MonoBehaviour']
        expected=dict(body,Bindings=body['Bindings']+[dict(OfficialPath=key,Asset=dict(fileID=file_id,guid=guid,type=2))])
        if updated!=expected:raise ValueError('Follower catalog structure changed')
        plans.append((name,raw,payload,meta))
    for name,raw,payload,meta in plans:
        if (ROOT/name).read_bytes()!=raw or (ROOT/(name+'.meta')).read_bytes()!=meta:raise ValueError('Concurrent catalog edit before installation')
    for name,raw,payload,meta in plans:(ROOT/name).write_bytes(payload)
    proof=dict(format=1,manifest=npc['manifest'],apk_sha256=npc['apk_sha256'],npcClassId=8402,page='map',
        inputs=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(raw))for p,raw in ((npc_path,npc_raw),(window_path,window_raw))]+current_proofs,
        original_material=official_material,original_texture=texture_binding,
        reused=[dict(path=p,sha256=sha((ROOT/p).read_bytes()),meta_sha256=sha((ROOT/(p+'.meta')).read_bytes()))for p in (MATERIAL,TEXTURE)],
        outputs=[dict(path=n,sha256=sha(p),previous_sha256=sha(r),meta_sha256=sha(m))for n,r,p,m in plans],
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())),
        operation='Bind the additional map page used by the current existing NPC 8402 skin. Reuse the existing current map atlas material and the current full texture already used by the dungeon actor. No new image, material or unused animation is converted.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=[n for n,_,_,_ in plans]+[destination.relative_to(ROOT).as_posix(),Path(__file__).relative_to(ROOT).as_posix(),
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialNativeNpcModelView.cs']
    (work/'map-page-own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print('Bound NPC 8402 map page to two existing current assets')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
