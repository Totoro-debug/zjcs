"""Stage the current native travel-entry sprites omitted by historical embedded layouts."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import uuid
from official_apk import Apk,ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_images import DungeonImages,RESOURCES,RUNTIME
from prepare_partner_card_native import guid


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-entry-images';folder.mkdir(exist_ok=True)
    base=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json'
    proof=copy.deepcopy(json.loads(base.read_bytes()));native_outputs={};new_bindings=[]
    document=ROOT/'unity/Assets/Game/Resources/Dungeons/matching-panel-bindings.json'
    selected={}
    def visit(value):
        if isinstance(value,dict):
            if isinstance(value.get('file'),str)and value['file'].startswith('Sprites/'):
                selected[value['file']]=value
            for child in value.values():visit(child)
        elif isinstance(value,list):
            for child in value:visit(child)
    for prefab in json.loads(document.read_bytes())['prefabs']:visit(json.loads(prefab['layoutJson']))
    existing={row['key']for row in proof['bindings']}
    with Apk.current()as apk:
        native=DungeonImages(apk)
        for key,row in sorted(selected.items()):
            if key in existing:continue
            bundle=row['source']['bundle'];path_id=int(row['source']['path_id'])
            obj,=[o for o in apk.objects(bundle)if o.type.name=='Sprite' and o.path_id==path_id]
            if obj.read().m_Name!=row['name']:raise ValueError('Resolve exact current travel entry Sprite')
            sprite=native.sprite(obj)
            binding=dict(key=key,original=sprite['identity'],sprite_path=sprite['path'],guid=sprite['guid'],
                sha256=sprite['sha256'],source=apk.provenance(obj))
            new_bindings.append(binding);proof['bindings'].append(binding)
        proof['sprites'].extend(native.sprites.values());proof['textures'].extend(native.textures.values());native_outputs.update(native.outputs)
    catalog_path=RESOURCES/'catalog.json';catalog=json.loads(catalog_path.read_bytes())
    for row in new_bindings:
        sprite=next(v for v in proof['sprites']if v['identity']==row['original'])
        name=hashlib.sha256(row['original'].lower().encode()).hexdigest()[:32]
        path=RESOURCES/'References'/(name+'.asset')
        body='''%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: 0}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 11500000, guid: SCRIPT, type: 3}
  m_Name: NAME
  m_EditorClassIdentifier: ''
  Sprite: {fileID: 21300000, guid: SPRITE, type: 2}
  SourceSha256: SHA
  SourceIdentity: IDENTITY
'''.replace('SCRIPT',guid(Path(str(RUNTIME/'OfficialDungeonSpriteReference.cs')+'.meta'))).replace('NAME',json.dumps(sprite['expected']['name'])).replace('SPRITE',row['guid']).replace('SHA',row['sha256']).replace('IDENTITY',row['original'])
        native_outputs[path]=body.encode()
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-images:'+path.relative_to(ROOT).as_posix()).hex
        native_outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+token+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode()
        catalog['entries'].append(dict(key=row['key'],resource='Dungeons/Images/References/'+name,sha256=row['sha256'],identity=row['original'],name=sprite['expected']['name']))
    catalog_raw=(json.dumps(catalog,ensure_ascii=False,separators=(',',':'))+'\n').replace('\n','\r\n').encode()
    native_outputs[catalog_path]=catalog_raw
    script=RUNTIME/'OfficialDungeonSpriteCatalog.cs';text=script.read_text('utf-8-sig')
    text=re.sub(r'const string CatalogSha256 = "[0-9a-f]{64}";', 'const string CatalogSha256 = "'+hashlib.sha256(catalog_raw).hexdigest()+'";',text)
    text=re.sub(r'document.entries.Length != \d+', 'document.entries.Length != '+str(len(catalog['entries'])),text)
    native_outputs[script]=text.replace('\r\n','\n').replace('\n','\r\n').encode()
    outputs=[]
    for path,raw in native_outputs.items():
        if path.is_file()and path.read_bytes()==raw:continue
        relative=path.relative_to(ROOT).as_posix();target=folder/'staged'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        outputs.append(dict(path=relative,previous=identity(path)if path.is_file()else None,staged=identity(target),entry_image_output=True))
    proof['entry_extension']=dict(generator=identity(Path(__file__).resolve()),base_catalog=identity(base),selection=identity(document),outputs=outputs)
    effective=folder/'effective-catalog.json';effective.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged missing current native travel images:',len(new_bindings),'bindings;',len(outputs),'changed/new outputs.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);stage(p.parse_args().work.resolve())
