"""Stage the current native room hierarchy with the existing offline route port."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import yaml

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import DungeonResources, open_current_recovery
from prepare_partner_card_native import Dumper, guid, script_id
from home_native_prefab import register_script, restore_original_empty_values
from prepare_current_partner_native import documents
from UnityPy.enums import ClassIDType


class RoomResources(DungeonResources):
    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        aliases = {
            'AppearanceSystem.PlayerAnimationAppearance': 'Official/ProfessionUI/PlayerAnimationAppearance.cs',
            'AppearanceSystem.Runtime.AppearanceCharacter': 'Official/ProfessionUI/AppearanceCharacter.cs',
            'AppearanceSystem.Runtime.AppearanceSkinClip': 'Official/ProfessionUI/AppearanceSkinClip.cs',
            'AppearanceSystem.Runtime.AppearanceUI': 'Official/ProfessionUI/AppearanceUI.cs',
            'AppearanceUIPartHandler': 'Official/ProfessionUI/AppearanceUIPartHandler.cs',
            'HeadCharacterPortrait': 'Official/TeamUI/TeamHeadCharacterPortrait.cs',
            'OffScreenUISpinePlayer': 'Official/ProfessionUI/OffScreenUISpinePlayer.cs',
            'PlayerIcon': 'Official/TeamUI/TeamPlayerIcon.cs',
            'PlayerIconMe': 'Official/ProfessionUI/PlayerIconMe.cs',
            'PlayerIconOther': 'Official/TeamUI/TeamPlayerIconOther.cs',
            'PlayerInfoUI': 'Official/ProfessionUI/PlayerInfoUI.cs',
            'PreviewTool': 'Official/ProfessionUI/PreviewTool.cs',
            'Spine.Unity.SkeletonGraphic': 'Offline/ProfessionUI/ProfessionNativeUiGraphic.cs',
            'Spine.Unity.SkeletonSubmeshGraphic': 'Offline/ProfessionUI/ProfessionNativeUiBatchGraphic.cs',
            'UIClickSound': 'Official/ProfessionUI/UIClickSound.cs',
            'WwiseEventReference': 'Official/ProfessionUI/WwiseEventReference.cs',
            'DailyDungeonRoomItem': 'Official/WorldUI/WorldDailyDungeonRoomItem.cs',
        }
        for name, relative in aliases.items():
            register_script(self, name, runtime / relative)


def stage(work):
    work = work_directory(work); folder = work / 'current-dungeon-route'
    recovery, recovered_proof = open_current_recovery(work)
    try:
        binding = RoomResources(work, recovery=recovery, allow_checkpoint=True)
        selected, = [r for r in recovered_proof['prefabs'] if r['name'] == 'DailyDungeonBigMapRoomItem']
        source_path = work / 'current-dungeon-native' / selected['output']
        if identity(source_path)['sha256'] != selected['output_sha256']:
            raise ValueError('Recovered current room changed')
        data = json.loads(source_path.read_bytes()); docs = copy.deepcopy(data['documents'])
        native_path = ROOT / selected['nativeSource']
        if identity(native_path)['sha256'] != selected['native_sha256']:
            raise ValueError('Current room native serialization template changed')
        native_template = documents(native_path.read_text('utf-8-sig'))
        restorations = []; headers = []
        images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
        images = json.loads(images_path.read_bytes())
        if images['manifest'] != recovery.apk.version:
            raise ValueError('Use the installed current native dungeon images')
        sprites = {r['identity'].lower(): r for r in images['sprites']}; image_inputs = []
        for key, pointer in data['external'].items():
            obj = binding.original(key); binding.objects[pointer['guid']] = obj
            if key.lower() in sprites:
                row = sprites[key.lower()]
                if identity(ROOT / row['path'])['sha256'] != row['sha256']:
                    raise ValueError('Current room image changed')
                binding.redirects[pointer['guid']] = dict(fileID=21300000, guid=row['guid'], type=2)
                binding.script_guids.add(row['guid']); image_inputs.append(dict(original=key, payload=identity(ROOT / row['path'])))
        for key, file_id in data['objectMap'].items():
            obj = binding.original(key)
            binding.learn(recovery.fields(obj), next(iter(docs[str(file_id)].values())), obj)
        for row in data['scripts']:
            obj = binding.original(row['original']); original = recovery.fields(obj)
            fields = docs[str(row['nativeFileID'])]['MonoBehaviour']
            restored = restore_original_empty_values(original, fields)
            if restored: restorations.append(dict(original=row['original'], fields=restored))
            if row['namespace'] == 'UnityEngine.UI' and row['type'] == 'RawImage':
                value = original['m_UVRect']; template = native_template[row['nativeFileID']]['MonoBehaviour']['m_UVRect']
                if template.get('serializedVersion') != 2 or any(template[k] != value[k] for k in value):
                    raise ValueError('Current native portrait UV rectangle differs')
                fields['m_UVRect'] = dict(serializedVersion=2, **value)
                headers.append(dict(original=row['original'], field='m_UVRect', serializedVersion=2, value=value))
        small, = [r for r in data['scripts'] if r['type'] == 'DailyDungeonRoomItem']
        big, = [r for r in data['scripts'] if r['type'] == 'DailyDungeonBigMapRoomItem']
        fields = docs[str(small['nativeFileID'])]['MonoBehaviour']
        controller = docs[str(big['nativeFileID'])]['MonoBehaviour']
        if fields['m_GameObject'] != controller['m_GameObject'] or controller['RoomItem']['fileID'] != small['nativeFileID']:
            raise ValueError('Review current room component ownership before combining offline ports')
        states, = [r for r in controller['references']['RefIds'] if r['rid'] == controller['mRoomStateSwitcher']['mStateConfigs'][0]['rid']]
        state, = states['data']['mStateGameObjectData']['GoConfig']
        if states['type']['class'] != 'StateGameObjectConfig' or state['State']['mValue'] != 1 or len(state['GameObjects']) != 1:
            raise ValueError('Review original valid-and-choosing room content state')
        base_fields = {k:v for k,v in fields.items() if k.startswith('m_')}
        base_fields.update(SelectImage=fields['SelectImage'], FrameImage=fields['FrameImage'], IconImage=fields['IconImage'],
            RewardIconImage=fields['mRewardIconImage'], ShowContentObj=fields['ShowContentObj'], SelectContentObj=state['GameObjects'][0],
            RoomRoadDatas=[dict(Object=r['RoadObj'], Image=r['RoadImage'], OffsetType=r['OffsetType'], Animation=r['Animation']) for r in fields['RoomRoadDatas']],
            ClickBtn=controller['ClickBtn'], Animation=controller['mAnimation'], VoteAnimation=controller['mVoteAnimation'])
        docs[str(small['nativeFileID'])]['MonoBehaviour'] = base_fields
        go = docs[str(fields['m_GameObject']['fileID'])]['GameObject']
        go['m_Component'] = [r for r in go['m_Component'] if r['component']['fileID'] != big['nativeFileID']]
        del docs[str(big['nativeFileID'])]
        hidden = []
        for pointer in controller['mSelectedPlayerIcons']:
            icon = docs[str(pointer['fileID'])]['MonoBehaviour']; go_id = str(icon['m_GameObject']['fileID'])
            target = docs[go_id]['GameObject']; hidden.append(dict(game_object=go_id, original_active=target['m_IsActive']))
            target['m_IsActive'] = 0
        for row in data['scripts']:
            if row['nativeFileID'] == big['nativeFileID']:
                continue
            name = '.'.join(filter(None, (row['namespace'], row['type'])))
            if name not in binding.scripts:
                raise ValueError('Migrate current native room component: ' + name)
            docs[str(row['nativeFileID'])]['MonoBehaviour']['m_Script'] = binding.scripts[name]
        # Learn the whole non-MonoBehaviour graph as well: Legacy Animation
        # components reference clips outside the recovered MonoBehaviour fields.
        converted = binding.replace(docs)
        cursor = 0
        while cursor < len(binding.queue):
            item = binding.queue[cursor][2]; cursor += 1
            if isinstance(item, dict): binding.replace(item)
        outputs = []
        def write(relative, raw, previous=True):
            target = ROOT / relative; staged = folder / 'room-staged' / relative
            staged.parent.mkdir(parents=True, exist_ok=True); staged.write_bytes(raw)
            outputs.append(dict(path=relative, previous=identity(target) if target.exists() and previous else None, staged=identity(staged)))
        def native_bytes(documents):
            text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
            for file_id, doc in documents.items():
                text += '--- !u!' + str(int(getattr(ClassIDType, next(iter(doc))))) + ' &' + str(file_id) + '\n'
                text += yaml.dump(doc, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=10000)
            return text.replace('\r\n','\n').replace('\n','\r\n').encode()
        prefab = 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonBigMapRoomItem.prefab'
        write(prefab, native_bytes(converted)); write(prefab+'.meta', (ROOT / (prefab+'.meta')).read_bytes())
        for relative, token, item in binding.queue:
            raw = native_bytes(binding.replace(item)) if isinstance(item, dict) else item
            target = 'unity/Assets/Official/Dungeons/Room/' + relative.as_posix()
            write(target, raw)
            kind = next((r['type'] for r in binding.proof.values() if r.get('guid') == token), None)
            file_id = {'Material':2100000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000}.get(kind)
            if file_id is None: raise ValueError('Declare current native room dependency importer: ' + str(kind))
            importer = ('ShaderImporter:\n  externalObjects: {}\n' if kind=='Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n')
            write(target+'.meta', ('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        port = ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldDailyDungeonRoomItem.cs'
        text = port.read_text('utf-8-sig')
        changes = {
            '        public sealed class Road': '        [Serializable]\n        public sealed class Road',
            '        public GameObject ShowContentObj;': '        public GameObject ShowContentObj, SelectContentObj;',
            '                ShowContentObj.SetActive(false);': '                ShowContentObj.SetActive(false);\n                if (SelectContentObj != null) SelectContentObj.SetActive(false);',
            '            ShowContentObj.SetActive(true);': '            ShowContentObj.SetActive(true);\n            if (SelectContentObj != null) SelectContentObj.SetActive(isShowNextRoom);',
        }
        for before, after in changes.items():
            if text.count(before) != 1: raise ValueError('Review current native room port: '+before)
            text = text.replace(before, after)
        write(port.relative_to(ROOT).as_posix(), text.replace('\r\n','\n').replace('\n','\r\n').encode())
        runtime = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs'
        text = runtime.read_text('utf-8-sig')
        changes = {
            'prefabName == "DailyDungeonGradeItem" && binding.manifest': '(prefabName == "DailyDungeonGradeItem" || prefabName == "DailyDungeonBigMapRoomItem") && binding.manifest',
            'var prefab = Resources.Load<GameObject>("Dungeons/UI/884_156692/" + item.prefab);': 'var prefab = Resources.Load<GameObject>((item.prefab == "DailyDungeonBigMapRoomItem" ? "Dungeons/UI/" : "Dungeons/UI/884_156692/") + item.prefab);',
            '            if (existing != null) return existing;\n': '',
            '            var view = root.AddComponent<WorldDailyDungeonRoomItem>();': '            var view = existing ?? root.AddComponent<WorldDailyDungeonRoomItem>();',
        }
        for before, after in changes.items():
            if text.count(before) != 1: raise ValueError('Review current room runtime binding: '+before)
            text = text.replace(before, after)
        write(runtime.relative_to(ROOT).as_posix(), text.replace('\r\n','\n').replace('\n','\r\n').encode())
        route_path = folder / 'bindings.json'; route = json.loads(route_path.read_bytes())
        room, = [r for r in route['prefabs'] if r['name'] == 'DailyDungeonBigMapRoomItem']
        if room['manifest'] != recovery.apk.version: raise ValueError('Use the staged current room view fields')
        document_path = ROOT / 'unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json'
        document = json.loads(document_path.read_bytes()); index, = [i for i,r in enumerate(document['prefabs']) if r['name'] == room['name']]
        document['prefabs'][index] = room
        write(document_path.relative_to(ROOT).as_posix(), (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2)+'\n').replace('\n','\r\n').encode())
        original_code = [OfficialSource().prepared_path / 'official-code/client-source' / (name+'.cs') for name in ('DailyDungeonRoomItem','DailyDungeonBigMapRoomItem')]
        OfficialSource().verify_code_files(original_code)
        proof = dict(manifest=recovery.apk.version, apk_sha256=recovery.apk.source.apk_sha256, selection=selected,
            source=identity(source_path), generator=identity(Path(__file__).resolve()), images=image_inputs,
            original_code=[identity(p) for p in original_code], runtime_scripts=binding.script_sources, dependencies=binding.proof,
            native_inputs=binding.inputs, current_fields=identity(route_path), outputs=outputs,
            combined_components=dict(original=[small,big], target=small['nativeFileID'], valid_content_state=state),
            offline_hidden_selected_players=hidden, original_empty_value_restorations=restorations, native_serialization_headers=headers,
            scope='Current source hierarchy staged with both room behaviours supplied by the existing offline route port; original valid-and-choosing content state restored. Online vote portraits remain hidden by the existing offline adaptation. Import, route/render/animation validation and installation remain pending.')
        (folder / 'room-source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print('Staged current native room:',len(converted),'native documents and',len(binding.queue),'dependencies.',flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
