"""Stage result titles for every difficulty in the verified current dungeon catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid
import struct
import xxhash

from official_apk import ROOT,Apk
from official_source import OfficialSource
from npc_travel_language import language
from prepare_current_battle_hud import identity,work_directory


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-titles';folder.mkdir(parents=True,exist_ok=True);source=OfficialSource()
    catalog_path=ROOT/'unity/Assets/Game/Resources/Dungeons/dungeons-runtime.json'
    receipt_path=ROOT/'assets/reference/dungeons-runtime-source-manifest.json';receipt=json.loads(receipt_path.read_bytes())
    expected,=[r for r in receipt['outputs']if r['path']==catalog_path.relative_to(ROOT).as_posix()]
    if identity(catalog_path)!=expected or receipt['manifest']!=source.version:raise ValueError('Use the verified current dungeon catalog')
    enum_path=source.prepared_path/'official-code/common-source/Common/DailyDungeonDifficulty.cs';source.verify_code_files([enum_path])
    names={int(v):k for k,v in re.findall(r'(\w+)\s*=\s*(\d+)',enum_path.read_text('utf-8-sig'))}
    catalog=json.loads(catalog_path.read_bytes());rows=[]
    for dungeon in catalog['dungeons']:
        for difficulty in dungeon['difficulties']:
            value=difficulty['difficulty'];rows.append(dict(dungeonId=dungeon['id'],difficulty=value,
                key='ui_daily_dungeon_item_title_'+str(dungeon['id'])+'_'+names[value]))
    texts,inputs=language([r['key']for r in rows],source=source)
    if set(r['key']for r in rows)!=texts.keys():raise ValueError('Recover every current dungeon result title')
    for row in rows:row['title']=texts[row['key']]
    outputs=[]
    def write(target,text):
        staged=folder/target.name;staged.write_bytes(text.replace('\r\n','\n').replace('\n','\r\n').encode())
        outputs.append(dict(path=target.relative_to(ROOT).as_posix(),staged=identity(staged),previous=identity(target)if target.exists()else None))
    target=ROOT/'unity/Assets/StreamingAssets/Dungeons/UI/result-bindings.json';data=json.loads(target.read_bytes())
    data['difficulties']=rows;data['difficultyTitlesManifest']=source.version
    write(target,json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    target=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonUiBindingModule.cs';text=target.read_text('utf-8-sig')
    before='            if (result) difficultyTitles = document.difficulties;'
    after='''            if (result)
            {
                if (string.IsNullOrEmpty(document.difficultyTitlesManifest))
                    throw new FormatException("Official dungeon difficulty title source differs.");
                difficultyTitles = document.difficulties;
            }'''
    if before not in text and after not in text:raise ValueError('Review independently changed dungeon result title loader')
    text=text.replace(before,after).replace('public string manifest, imagesManifest, artworkManifest;','public string manifest, imagesManifest, artworkManifest, difficultyTitlesManifest;')
    write(target,text)
    retired=[];language_files=[];all_entries={}
    with Apk.current()as apk:
        for label,name in (('launch','wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile'),
            ('game','wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile')):
            resource=apk.reader.read('WwiseBnk',name);raw=resource.data
            if hashlib.sha256(raw).hexdigest()!=inputs[name]['sha256']:raise ValueError('Current language input changed')
            old=ROOT/'unity/Assets/StreamingAssets/Map13/NativeText'/(label+'-zh_CN.bytes')
            target=ROOT/'unity/Assets/StreamingAssets/Localization'/old.name;staged=folder/old.name;staged.write_bytes(raw)
            outputs.append(dict(path=target.relative_to(ROOT).as_posix(),staged=identity(staged),previous=identity(target)if target.exists()else None))
            count=struct.unpack_from('<i',raw)[0];start=4+count*12
            for i in range(count):
                key,offset=struct.unpack_from('<Qi',raw,4+i*12);at=start+offset
                if offset<0 or at+2>len(raw):raise ValueError('Current language index outside input')
                length=struct.unpack_from('<H',raw,at)[0]
                if at+2+length>len(raw):raise ValueError('Current language string outside input')
                all_entries.setdefault(key,raw[at+2:at+2+length].decode('utf-8'))
            previous_file=next(r for r in json.loads((ROOT/'unity/Assets/Official/World/Map/13/Source/native-label-language.json').read_bytes())['files']if r['name']==label)
            language_files.append(dict(previous_file,path=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),entries=count,
                md5=hashlib.md5(raw).hexdigest(),source=dict(resource.provenance)))
            old_meta=Path(str(old)+'.meta');target_meta=Path(str(target)+'.meta');staged_meta=folder/(old.name+'.meta')
            staged_meta.write_bytes((old_meta if old_meta.exists()else target_meta).read_bytes())
            outputs.append(dict(path=target_meta.relative_to(ROOT).as_posix(),staged=identity(staged_meta),previous=identity(target_meta)if target_meta.exists()else None))
            if old.exists():retired.extend([identity(old),identity(old_meta)])
    target=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeLabelResources/LocalLanguageFiles.cs';text=target.read_text('utf-8-sig')
    before='Path.Combine(streamingAssetsPath, "Map13", "NativeText")';after='Path.Combine(streamingAssetsPath, "Localization")'
    if before not in text and after not in text:raise ValueError('Review independently changed shared language loader')
    write(target,text.replace(before,after))
    target=ROOT/'unity/Assets/StreamingAssets/Localization.meta'
    if not target.exists():
        guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:shared-localization-folder').hex
        write(target,'fileFormatVersion: 2\nguid: '+guid+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n')
    target=ROOT/'unity/Assets/Official/World/Map/13/Source/native-label-language.json';reference=json.loads(target.read_bytes())
    reference['files']=language_files
    for row in reference['texts']:
        key=xxhash.xxh64_intdigest(row['key'].encode());row['value']=all_entries[key]
    reference['samples']=[dict(hash=str(k),value=v)for k,v in sorted(all_entries.items(),key=lambda row:len(row[1]),reverse=True)[:3]]
    reference['localizationManifest']=source.version
    write(target,json.dumps(reference,ensure_ascii=False,indent=2)+'\n')
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,catalog=identity(catalog_path),enum=identity(enum_path),
        language_inputs=inputs,outputs=outputs,retired_language_files=retired,generator=identity(Path(__file__).resolve()),
        scope='Exact current localized result titles for every configured dungeon difficulty; retained result layout and behaviour keep their recorded source.')
    (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged',len(rows),'exact current dungeon result titles.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
