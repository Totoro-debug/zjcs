"""Stage current dungeon leaf prefabs with complete native component bindings."""
import argparse
import copy
import json
from pathlib import Path

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_dungeon_window import WindowResources, native_bytes
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid
from home_native_prefab import restore_original_empty_values
from UnityPy.classes.PPtr import PPtr

NAMES = ('ArenaGuardSkillGridSlot','ArenaRuleAwardTitle','DailyDungeonEndTransitionEffect',
         'DailyDungeonMiniMapRoomItem','DailyDungeonRoomItem')


def stage(work):
    work = work_directory(work); folder = work / 'current-dungeon-fragments'; folder.mkdir(exist_ok=True)
    recovery, recovered = open_current_recovery(work)
    try:
        binding = WindowResources(work,recovery=recovery,allow_checkpoint=True)
        images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
        images = json.loads(images_path.read_bytes())
        if images['manifest'] != recovery.apk.version: raise ValueError('Use current installed native sprites')
        sprites = {r['identity'].lower():r for r in images['sprites']}
        font = ROOT / 'unity/Assets/Game/Resources/Combat/FZY4K-Dynamic.asset'
        font_guid = guid(Path(str(font)+'.meta'))
        font_data, = [r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
        outputs = []; prefabs = []; used_images = {}
        def write(relative,raw):
            target = ROOT / relative; staged = folder / 'staged' / relative
            staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs.append(dict(path=relative,previous=identity(target) if target.is_file() else None,staged=identity(staged)))
        for name in NAMES:
            selected, = [r for r in recovered['prefabs'] if r['name'] == name]
            path = work / 'current-dungeon-native' / selected['output']
            if identity(path)['sha256'] != selected['output_sha256']: raise ValueError('Current native fragment changed: '+name)
            data = json.loads(path.read_bytes()); docs = copy.deepcopy(data['documents'])
            restored = []
            for key,pointer in data['external'].items():
                obj = binding.original(key);binding.objects[pointer['guid']] = obj
                if key.lower() in sprites:
                    row = sprites[key.lower()]
                    if identity(ROOT / row['path'])['sha256'] != row['sha256']: raise ValueError('Current fragment sprite changed')
                    binding.redirects[pointer['guid']] = dict(fileID=21300000,guid=row['guid'],type=2)
                    used_images[key] = dict(original=key,payload=identity(ROOT / row['path']))
                elif obj.type.name == 'MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName == 'TMP_FontAsset':
                    binding.redirects[pointer['guid']] = dict(fileID=11400000,guid=font_guid,type=2)
                elif obj.type.name == 'Material' and obj.read(check_read=False).m_Name.startswith('FZY4K'):
                    binding.redirects[pointer['guid']] = dict(font_data['material'],guid=font_guid,type=2)
                if pointer['guid'] in binding.redirects: binding.script_guids.add(binding.redirects[pointer['guid']]['guid'])
            for key,file_id in data['objectMap'].items():
                obj = binding.original(key);binding.learn(recovery.fields(obj),next(iter(docs[str(file_id)].values())),obj)
            room_fields = []
            for row in data['scripts']:
                original = recovery.fields(binding.original(row['original']))
                fields = docs[str(row['nativeFileID'])]['MonoBehaviour']
                changes = restore_original_empty_values(original,fields)
                if changes: restored.append(dict(original=row['original'],fields=changes))
                full = '.'.join(filter(None,(row['namespace'],row['type'])))
                if full not in binding.scripts: raise ValueError('Port current fragment component: '+full)
                fields['m_Script'] = binding.scripts[full]
                if row['type'] == 'DailyDungeonRoomItem':
                    fields['RewardIconImage'] = fields.pop('mRewardIconImage')
                    fields['RoomRoadDatas'] = [dict(Object=r['RoadObj'],Image=r['RoadImage'],OffsetType=r['OffsetType'],Animation=r['Animation']) for r in fields['RoomRoadDatas']]
                    room_fields.append(dict(component=row['nativeFileID'],road_directions=[r['OffsetType'] for r in fields['RoomRoadDatas']]))
            converted = binding.replace(docs)
            relative = 'unity/Assets/Game/Resources/Dungeons/UI/'+name+'.prefab'
            write(relative,native_bytes(converted));write(relative+'.meta',(ROOT / (relative+'.meta')).read_bytes())
            prefabs.append(dict(name=name,source=identity(path),selection=selected,documents=len(docs),
                transforms=sum(next(iter(d)) in ('Transform','RectTransform') for d in docs.values()),
                restorations=restored,room_fields=room_fields))
            print('Staged current native fragment:',name,len(docs),'documents.',flush=True)
        cursor = 0
        while cursor < len(binding.queue):
            item = binding.queue[cursor][2];cursor += 1
            if isinstance(item,dict):binding.replace(item)
        for relative,token,item in binding.queue:
            raw = native_bytes(binding.replace(item)) if isinstance(item,dict) else item
            target = 'unity/Assets/Official/Dungeons/Fragments/'+relative.as_posix();write(target,raw)
            kind, = {r['type'] for r in binding.proof.values() if r.get('guid') == token}
            file_id = {'Material':2100000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000,'AnimatorController':9100000}.get(kind)
            if file_id is None:raise ValueError('Declare native fragment importer: '+kind)
            importer = 'ShaderImporter:\n  externalObjects: {}\n' if kind == 'Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
            write(target+'.meta',('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        proof = dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            prefabs=prefabs,images=list(used_images.values()),runtime_scripts=binding.script_sources,
            native_inputs=binding.inputs,dependencies=binding.proof,outputs=outputs,
            scope='Five complete native leaf prefabs staged against existing ports. Import, original room rendering, controller integration, installation and removal of superseded files remain pending.')
        (folder / 'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Current native fragment staging complete:',len(outputs),'outputs.',flush=True)
    finally: recovery.apk.close()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
