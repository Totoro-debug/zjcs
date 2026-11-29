"""Stage the complete current route window against the existing offline ports."""
import argparse
import copy
import json
from pathlib import Path
import yaml

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_room import RoomResources
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper, guid
from home_native_prefab import register_script, restore_original_empty_values
from UnityPy.enums import ClassIDType
from UnityPy.classes.PPtr import PPtr


class WindowResources(RoomResources):
    def controller(self, source_guid, obj):
        path = self.native_path(source_guid, obj)
        relative = path.relative_to(self.cache / self.recovery.export_name).as_posix()
        meta = Path(str(path) + '.meta')
        if (identity(path)['sha256'] != self.checked[relative]
                or identity(meta)['sha256'] != self.checked[relative + '.meta']
                or guid(meta) != source_guid):
            raise ValueError('Current window controller export changed')
        docs = documents(path.read_text('utf-8-sig'))
        root, = [key for key, value in docs.items() if 'AnimatorController' in value]
        from partner_gift_animator_binding import verify_controller
        visited = verify_controller(self, obj, docs, root)
        pointer = dict(fileID=root, guid=self.asset_guid(source_guid), type=2)
        self.redirects[source_guid] = pointer
        target = path.relative_to(self.native)
        key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
        self.inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
        self.inputs[meta.relative_to(ROOT).as_posix()] = identity(meta)['sha256']
        self.proof[key] = dict(source=self.recovery.apk.provenance(obj), type='AnimatorController',
            original_sha256=__import__('hashlib').sha256(obj.get_raw_data()).hexdigest(),
            output=target.as_posix(), guid=pointer['guid'], verified_runtime_subassets=visited)
        self.queue.append((target, pointer['guid'], docs))
        return pointer

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        aliases = {
            'AppearanceCombineSkin': 'Official/PartnersUI/Detail/AppearanceCombineSkin.cs',
            'AppearanceSystem.AppearanceUILite': 'Official/ProfessionUI/AppearanceUILite.cs',
            'AppearanceSystem.NpcAppearance': 'Official/ActivityRankUI/NpcAppearance.cs',
            'AppearanceSystem.SkeletonGraphicProxy': 'Official/PartnersUI/Detail/SkeletonGraphicProxy.cs',
            'ButtonSound': 'Official/ProfessionUI/ButtonSound.cs',
            'CloseWindowBtn': 'Official/ProfessionUI/CloseWindowBtn.cs',
            'DailyDungeonBigMapDialog': 'Presentation/World/OfficialDungeonRoutePresenter.cs',
            'DailyDungeonBigMapDialogGradeGrid': 'Official/WorldUI/WorldDailyDungeonBigMapDialogGradeGrid.cs',
            'GameCharacterHpUI': 'Official/ProfessionUI/WorldGameCharacterHpUI.cs',
            'NpcIconUI': 'Official/TeamUI/TeamNpcIconUI.cs',
            'PopupWindow': 'Official/WorldUI/WorldPopupWindow.cs',
            'PopupWindowSound': 'Official/WorldUI/WorldPopupWindowSound.cs',
            'SafeArea': 'Official/WorldUI/WorldSafeArea.cs',
            'SlicedFilledImage': 'Official/WorldUI/SlicedFilledImage.cs',
            'SpineLazyAnimLoad': 'Official/PartnersUI/Detail/SpineLazyAnimLoad.cs',
            'TeamMemberIcon': 'Official/TeamUI/TeamMemberIcon.cs',
            'UGUIJszx.HorizontalLayoutGroupJSZX': 'Official/WorldUI/HorizontalLayoutGroupJSZX.cs',
            'UnityEngine.UI.LoopVerticalScrollRect': 'Official/WorldUI/LoopScroll/LoopVerticalScrollRect.cs',
            'LocalRouteActor': 'Offline/PartnersUI/PartnerNativeUiActor.cs',
        }
        for name, relative in aliases.items():
            register_script(self, name, runtime / relative)


def native_bytes(docs):
    text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
    for file_id, doc in docs.items():
        text += '--- !u!' + str(int(getattr(ClassIDType, next(iter(doc))))) + ' &' + str(file_id) + '\n'
        text += yaml.dump(doc, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=10000)
    return text.replace('\r\n', '\n').replace('\n', '\r\n').encode()


def stage(work):
    work = work_directory(work); folder = work / 'current-dungeon-route'
    recovery, recovered = open_current_recovery(work)
    try:
        binding = WindowResources(work, recovery=recovery, allow_checkpoint=True)
        selected, = [r for r in recovered['prefabs'] if r['name'] == 'DailyDungeonBigMapDialog']
        source_path = work / 'current-dungeon-native' / selected['output']
        if identity(source_path)['sha256'] != selected['output_sha256']:
            raise ValueError('Recovered current route window changed')
        data = json.loads(source_path.read_bytes()); docs = copy.deepcopy(data['documents'])
        native_path = ROOT / selected['nativeSource']
        if identity(native_path)['sha256'] != selected['native_sha256']:
            raise ValueError('Current route window template changed')
        template = documents(native_path.read_text('utf-8-sig'))
        images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
        images = json.loads(images_path.read_bytes())
        if images['manifest'] != recovery.apk.version:
            raise ValueError('Install current images first')
        sprites = {r['identity'].lower(): r for r in images['sprites']}
        actor_path = folder / 'actor-staged/npc_middle_model.asset'
        actor_guid = guid(Path(str(actor_path) + '.meta'))
        font = ROOT / 'unity/Assets/Game/Resources/Combat/FZY4K-Dynamic.asset'
        font_guid = guid(Path(str(font) + '.meta'))
        font_data, = [r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
        image_inputs = []; restorations = []; headers = []
        for key, pointer in data['external'].items():
            obj = binding.original(key); binding.objects[pointer['guid']] = obj
            if key.lower() in sprites:
                row = sprites[key.lower()]
                if identity(ROOT / row['path'])['sha256'] != row['sha256']:
                    raise ValueError('Current window image changed')
                binding.redirects[pointer['guid']] = dict(fileID=21300000, guid=row['guid'], type=2)
                image_inputs.append(dict(original=key, payload=identity(ROOT / row['path'])))
            elif pointer['guid'] == 'da64ba3009871b24e9ce598486bf5a1e':
                binding.redirects[pointer['guid']] = dict(fileID=11400000, guid=actor_guid, type=2)
            elif pointer['guid'] == '4fbee218f2ec4024a82d5fa0df2a4207':
                target = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonGradeItem.prefab.meta'
                binding.redirects[pointer['guid']] = dict(pointer, guid=guid(target))
            elif pointer['guid'] == 'e44452bdc65dc9a418eabaa47eda9950':
                target = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonBigMapRoomItem.prefab.meta'
                binding.redirects[pointer['guid']] = dict(pointer, guid=guid(target))
            elif obj.type.name == 'MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'], assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName == 'TMP_FontAsset':
                binding.redirects[pointer['guid']] = dict(fileID=11400000, guid=font_guid, type=2)
            elif obj.type.name == 'Material' and obj.read(check_read=False).m_Name.startswith('FZY4K'):
                binding.redirects[pointer['guid']] = dict(font_data['material'], guid=font_guid, type=2)
            if pointer['guid'] in binding.redirects:
                binding.script_guids.add(binding.redirects[pointer['guid']]['guid'])
        for key, file_id in data['objectMap'].items():
            obj = binding.original(key)
            binding.learn(recovery.fields(obj), next(iter(docs[str(file_id)].values())), obj)
        actor_bindings = []
        for row in data['scripts']:
            obj = binding.original(row['original']); original = recovery.fields(obj)
            fields = docs[str(row['nativeFileID'])]['MonoBehaviour']
            restored = restore_original_empty_values(original, fields)
            if restored: restorations.append(dict(original=row['original'], fields=restored))
            name = '.'.join(filter(None, (row['namespace'], row['type'])))
            if name not in binding.scripts:
                raise ValueError('Migrate current window component: ' + name)
            fields['m_Script'] = binding.scripts[name]
            if row['type'] == 'RawImage':
                value = original['m_UVRect']; header = template[row['nativeFileID']]['MonoBehaviour']['m_UVRect']
                if header.get('serializedVersion') != 2 or any(header[k] != value[k] for k in value):
                    raise ValueError('Current portrait UV rectangle differs')
                fields['m_UVRect'] = dict(serializedVersion=2, **value)
                headers.append(dict(original=row['original'], field='m_UVRect', value=value))
            if row['type'] == 'SkeletonGraphic' and fields['skeletonDataAsset']['fileID']:
                go_id = str(fields['m_GameObject']['fileID']); go = docs[go_id]['GameObject']
                rect_id, = [r['component']['fileID'] for r in go['m_Component'] if 'RectTransform' in docs[str(r['component']['fileID'])]]
                actor_id = 114900000000000000 + len(actor_bindings)
                if str(actor_id) in docs: raise ValueError('Actor file ID collision')
                actor = {k:copy.deepcopy(v) for k,v in fields.items() if k.startswith('m_') and k in ('m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Enabled','m_EditorHideFlags','m_Name','m_EditorClassIdentifier')}
                actor.update(m_Script=binding.scripts['LocalRouteActor'], graphic=dict(fileID=row['nativeFileID']), renderRoot=dict(fileID=rect_id))
                docs[str(actor_id)] = dict(MonoBehaviour=actor); go['m_Component'].append(dict(component=dict(fileID=actor_id)))
                actor_bindings.append(dict(graphic=row['nativeFileID'], actor=actor_id, payload=identity(actor_path)))
        controller, = [r for r in data['scripts'] if r['type'] == 'DailyDungeonBigMapDialog']
        fields = docs[str(controller['nativeFileID'])]['MonoBehaviour']
        team_go = docs[str(fields['mTeamGo']['fileID'])]['GameObject']
        hidden_team = dict(game_object=fields['mTeamGo']['fileID'], original_active=team_go['m_IsActive'])
        team_go['m_IsActive'] = 0
        converted = binding.replace(docs)
        cursor = 0
        while cursor < len(binding.queue):
            item = binding.queue[cursor][2]; cursor += 1
            if isinstance(item, dict): binding.replace(item)
        outputs = []
        def write(relative, raw):
            target = ROOT / relative; staged = folder / 'window-staged' / relative
            staged.parent.mkdir(parents=True, exist_ok=True); staged.write_bytes(raw)
            outputs.append(dict(path=relative, previous=identity(target) if target.exists() else None, staged=identity(staged)))
        prefab = 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonBigMapDialog.prefab'
        write(prefab, native_bytes(converted)); write(prefab+'.meta', (ROOT / (prefab+'.meta')).read_bytes())
        for relative, token, item in binding.queue:
            raw = native_bytes(binding.replace(item)) if isinstance(item, dict) else item
            target = 'unity/Assets/Official/Dungeons/Window/' + relative.as_posix(); write(target, raw)
            kind, = {r['type'] for r in binding.proof.values() if r.get('guid') == token}
            file_id = {'Material':2100000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000,'TextAsset':4900000,'AnimatorController':9100000}.get(kind)
            if file_id is None: raise ValueError('Declare window dependency importer: ' + kind)
            importer = 'ShaderImporter:\n  externalObjects: {}\n' if kind == 'Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
            write(target+'.meta', ('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        proof = dict(manifest=recovery.apk.version, apk_sha256=recovery.apk.source.apk_sha256, selection=selected,
            source=identity(source_path), generator=identity(Path(__file__).resolve()), images=image_inputs,
            runtime_scripts=binding.script_sources, dependencies=binding.proof, native_inputs=binding.inputs,
            outputs=outputs, actor_bindings=actor_bindings, original_empty_value_restorations=restorations,
            native_serialization_headers=headers, offline_hidden_team=hidden_team,
            scope='Complete current native window staged. Existing offline route presenter supplies dialog behaviour; original no-active-faction branch hides the team. Current local NPC actor and exact High textures replace online skeleton loading. Import, lifecycle, route/render verification and installation remain pending.')
        (folder / 'window-source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print('Staged current route window:',len(converted),'documents;',len(binding.queue),'dependencies;',len(actor_bindings),'NPC actors.',flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
