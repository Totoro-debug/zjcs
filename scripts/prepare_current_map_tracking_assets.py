"""Recover current native tracking assets and their original component bindings."""
from official_source import current_version
import argparse
import json
import hashlib
import copy
import re
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_island_npc_views import IslandNpcRecovery
from native_spine_assets import sha, identity
from prepare_current_chat_emoji_assets import EmojiBinding
from prepare_current_partner_native import documents
from home_native_prefab import register_script, bind_prefab
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets
from UnityPy.classes.PPtr import PPtr
from npc_travel_language import language

DEST = ROOT / 'unity/Assets/Official/World/Shared/MapTrackingNativeCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-tracking-assets-source-manifest.json'


class TrackingBinding(EmojiBinding):
    def load(self, source_guid):
        obj = self.objects.get(source_guid)
        if source_guid not in self.redirects and obj is not None and obj.type.name == 'GameObject':
            matches = [r for r in self.manifest_rows if r['guid'] == source_guid]
            if not matches:
                name = obj.read(check_read=False).m_Name
                matches = [r for r in self.manifest_rows if r['path'].endswith('/' + name + '.prefab')]
            for row in matches:
                roots = [ptr.deref() for path, ptr in self.recovery.apk.container(row['bundle'])
                    if path.casefold() == row['path'].casefold() and ptr.deref().type.name == 'GameObject']
                if len(roots) == 1 and identity(roots[0]) == identity(obj):
                    result = self.bind_prefab(row)
                    self.redirects[source_guid] = result['pointer']
                    return result['pointer']
            path, raw = self.checked_native(source_guid, obj)
            docs = documents(raw.decode('utf8'))
            roots = [key for key, value in docs.items() if value.get('GameObject', {}).get('m_Name') == obj.read(check_read=False).m_Name
                and (docs[value['GameObject']['m_Component'][0]['component']['fileID']].get('Transform')
                    or docs[value['GameObject']['m_Component'][0]['component']['fileID']].get('RectTransform'))['m_Father']['fileID'] == 0]
            native_root, = roots
            evidence = self.recovery.apk.provenance(obj)
            _, _, pointer, proof = bind_prefab(self, evidence['bundle'], path.relative_to(self.native).as_posix(),
                'Referenced_' + obj.read(check_read=False).m_Name, 'zjcs:map-tracking:' + self.recovery.apk.version,
                source_root=obj, native_root_id=native_root, register_root=True)
            self.redirects[source_guid] = pointer
            return pointer
        try: return super().load(source_guid)
        except Exception:
            obj = self.objects.get(source_guid)
            print('Unresolved tracking resource:', source_guid, obj.type.name if obj is not None else None,
                getattr(obj.read(check_read=False), 'm_Name', None) if obj is not None else None, flush=True)
            raise
    def bind_prefab(self, row):
        try: return super().bind_prefab(row)
        except Exception:
            if self.recovery.outputs:
                panel = self.recovery.outputs[-1][2]
                print('Remaining native tracking controllers:', sorted({'.'.join(filter(None, [s['namespace'], s['type']])) for s in panel['scripts']} - self.scripts.keys()), flush=True)
            raise
    def replace(self, value):
        if isinstance(value, dict) and value == {'class': 'StateMultiLanguageConfig', 'ns': '', 'asm': 'Framework'}:
            return {'class': 'StateMultiLanguageConfig', 'ns': 'Zjcs.Official.PartnersUI', 'asm': 'Zjcs.Official.PartnerDetailUI'}
        if isinstance(value, dict) and value == {'class': 'StateMultiLanguageConfig', 'ns': 'Zjcs.Official.PartnersUI', 'asm': 'Zjcs.Official.PartnerDetailUI'}:
            return value
        if isinstance(value, dict) and 'm_Script' in value:
            pointer = value['m_Script']
            if pointer.get('guid') not in self.script_guids and pointer.get('fileID') not in self.class_ids:
                raise ValueError('Unbound queued tracking script: ' + repr(value)[:1200])
        return super().replace(value)

    def register_scripts(self):
        super().register_scripts()
        folder = ROOT / 'unity/Assets/Game/Runtime/Official/MapTracking'
        register_script(self, 'UIClickSound', ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/UIClickSound.cs')
        for name, relative in {
            'PlayerIconMe': 'ProfessionUI/PlayerIconMe',
            'PlayerInfoUI': 'ProfessionUI/PlayerInfoUI',
            'HeadCharacterPortrait': 'TeamUI/TeamHeadCharacterPortrait',
            'NoDrawingRayCast': 'WorldUI/NoDrawingRayCast',
            'GraphicCapsuleMeshClipper': 'WorldUI/GraphicCapsuleMeshClipper',
            'PreviewTool': 'World/Map13MiniMapWindows/PreviewTool',
            'SlicedFilledImage': 'WorldUI/SlicedFilledImage',
            'RotateAnimation': 'MainlandUI/RotateAnimation',
            'WwiseEventReference': 'ProfessionUI/WwiseEventReference',
            'ItemIcon': 'ProfessionUI/ItemIcon',
            'ItemIconAttachment': 'ProfessionUI/ItemIconAttachment',
            'ItemProgress': 'WorldUI/WorldItemProgress',
            'LayoutElementClamper': 'SkillsUI/LayoutElementClamper',
            'SetCountSlider': 'HomeCountControlsUI/SetCountSlider',
            'LongTouch': 'HomeCountControlsUI/LongTouch',
            'PopupWindow': 'World/Map13MiniMapWindows/PopupWindow',
            'PopupWindowSound': 'World/Map13MiniMapWindows/PopupWindowSound',
            'BgDialogElement': 'WorldUI/WorldBgDialogElement',
            'MirrorImage': 'WorldUI/MirrorImage',
            'UGUIJszx.VerticalLayoutGroupJSZX': 'WorldUI/VerticalLayoutGroupJSZX',
            'GameFramework.MyPlayableSequence': 'StoryPlayables/MyPlayableSequence',
            'GameFramework.ApplyBySource': 'StoryPlayables/ApplyBySource',
            'GameFramework.ApplyEnableOnPlay': 'StoryPlayables/ApplyEnableOnPlay',
            'MyPlayableAttachToBone': 'StoryAttachment/MyPlayableAttachToBone',
            'WindowBlurMask': 'World/Map13MiniMapWindows/WindowBlurMask',
            'WindowMaskEffectColor': 'World/Map13MiniMapWindows/WindowMaskEffectColor',
        }.items():
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official' / (relative + '.cs'))
        for path in folder.glob('*.cs'):
            # Interfaces, value objects and services have no native MonoScript.
            if path.stem in {'DirectionGuiderDisplayConfig', 'PlayerDirectionGuiderItemUI',
                'MapPosListDirectionGuiderItemUI', 'MapRegionEntityDirectionGuiderItemUI',
                'MapItemDirectionGuiderItemUI', 'MapMonsterDirectionGuiderItemUI',
                'EntityInteractionDirectionGuiderItemUI', 'MapEntityGuider',
                'ShowMapRequireItemCount', 'ShowMapRequireTaskProcess', 'DirectionGuiderWorldWayProvider', 'GoddessDialogIcon',
                'AutoInteractionDialog', 'AutoInteractionTouchItemDialog', 'AutoInteractionKillMonsterDialog', 'MapAutoInteractionHandlerConfig',
                'CountRedDotImage','MapPlayerInteractionTrackerConfig'}:
                register_script(self, path.stem, path)
        register_script(self, 'Zjcs.Official.MapTracking.MapTrackingNativeAssets', folder / 'MapTrackingNativeAssets.cs')


def prepare(work):
    work = work.resolve()
    recipe_inputs = {p: sha(p.read_bytes()) for p in (Path(__file__).resolve(), ROOT / 'scripts/prepare_current_map_tracking.py')}
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_map_world.bundle')
    binding = TrackingBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    try:
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        binding.manifest_rows = rows
        from prepare_current_island_npc_playables import verify_shared_bodies
        shared_inputs, shared_bodies = verify_shared_bodies(apk)
        binding.inputs.update(shared_inputs)
        by_path = {row['path']: row for row in rows}
        scope = 'zjcs:map-tracking:' + apk.version
        arrows = []
        for name in ('PlayerDirectionGuiderItemUI', 'MapItemDirectionGuiderItemUI', 'MapMonsterDirectionGuiderItemUI',
            'MapPosListDirectionGuiderItemUI', 'MapRegionEntityDirectionGuiderItemUI', 'EntityInteractionDirectionGuiderItemUI'):
            row = by_path['Assets/Prefabs/UI/DirectionGuider/New/' + name + '.prefab']
            result = binding.bind_prefab(row)
            arrows.append(result)
            print('Recovered original tracking arrow:', name, flush=True)
        auto_prefabs = {}
        for key, name in (('AutoTouchDialog', 'AutoInteractionTouchItemDialog'), ('AutoKillDialog', 'AutoInteractionKillMonsterDialog')):
            path = 'Assets/Prefabs/UI/Map/AutoInteraction/' + name + '.prefab'
            auto_prefabs[key] = binding.bind_prefab(by_path[path])
            print('Recovered original auto-interaction dialog:', name, flush=True)
        container_bundle = 'defaultpackage_assets_prefabs_ui_main.bundle'
        containers = [obj for obj in apk.objects(container_bundle) if obj.type.name == 'MonoBehaviour'
            and obj.read(check_read=False).m_Script.read().m_ClassName == 'WindowContainer'
            and recovery.fields(obj)['mContainerType'] == 0]
        container, = containers
        container_fields = recovery.fields(container)
        masks = [(i, PPtr(**value, assetsfile=container.assets_file).deref()) for i, value in enumerate(container_fields['MaskList'])]
        mask_index, mask_component = next((i, obj) for i, obj in masks if recovery.fields(obj)['mMaskType'] == 3)
        main_relative = 'Prefabs/UI/Main/MainCanvas.prefab'
        main_native = documents((binding.native / main_relative).read_text('utf8'))
        from prepare_partner_card_native import script_id
        script = container.read(check_read=False).m_Script.read()
        native_container, = [row['MonoBehaviour'] for row in main_native.values() if row.get('MonoBehaviour', {}).get('mContainerType') == 0
            and row['MonoBehaviour']['m_Script']['fileID'] == script_id(script.m_Namespace, script.m_ClassName)]
        native_mask = main_native[native_container['MaskList'][mask_index]['fileID']]['MonoBehaviour']
        _, _, mask_pointer, mask_proof = bind_prefab(binding, container_bundle, main_relative, 'AutoWindowBlurMask', scope,
            source_root=mask_component.read(check_read=False).m_GameObject.deref(), native_root_id=native_mask['m_GameObject']['fileID'])
        auto_mask = dict(pointer=mask_pointer, proof=mask_proof)
        binding.script_guids.add(mask_pointer['guid'])
        config_row, = [r for r in rows if r['path'].endswith('/MapAutoInteractionHandlerConfig.asset')]
        auto_config, auto_config_source = binding.resource(config_row, 'MonoBehaviour')
        tracker_row, = [r for r in rows if r['path'].endswith('/MapPlayerInteractionTrackerConfig.asset')]
        tracker_config, tracker_source = binding.resource(tracker_row,'MonoBehaviour')
        row = by_path['Assets/Prefabs/UI/Map/World/WorldCanvas.prefab']
        relative = Path(row['path']).relative_to('Assets').as_posix()
        native = documents((binding.native / relative).read_text('utf8'))
        selected = json.loads((work / 'tracking-native-components.json').read_bytes())
        selected = [v for r in selected for v in r['components'] if v.get('hierarchy')]
        safe_area, = [v for v in selected if v['type'] == 'SafeArea' and v['hierarchy'] == '/WorldCanvas/Content/Content']
        # Exact exported subtree identities; parent placement remains an explicit
        # binding to the existing official HUD hierarchy.
        prefabs = {}
        for kind, name in (('ShowMapRequireItemCount', 'ItemPanel'), ('ShowMapRequireTaskProcess', 'TaskPanel'),
            ('DirectionGuiderWorldWayProvider', 'WorldWay')):
            record, = [v for v in selected if v['type'] == kind]
            owner = binding.original(record['identity'])
            root = PPtr(**recovery.fields(owner)['m_GameObject'], assetsfile=owner.assets_file).deref()
            original_name = root.read(check_read=False).m_Name
            root_id, = [file_id for file_id, value in native.items() if value.get('GameObject', {}).get('m_Name') == original_name]
            _, _, pointer, proof = bind_prefab(binding, row['bundle'], relative, name, scope,
                source_root=root, native_root_id=root_id)
            binding.script_guids.add(pointer['guid'])
            prefabs[name] = dict(pointer=pointer, proof=proof, parent=record['hierarchy'].rsplit('/', 1)[0].lstrip('/'))
            print('Recovered original tracking subtree:', name, flush=True)
        config_row = next(row for row in rows if row['guid'] == '42f7c7d337558cb428f8905f9b30da83')
        config, = [ptr.deref() for path, ptr in apk.container(config_row['bundle']) if path.casefold() == config_row['path'].casefold()]
        original_config = recovery.fields(config)
        config_data = []
        component_pointers = {}
        for result in arrows:
            token = result['pointer']['guid']
            for original, file_id in result['objects'].items(): component_pointers[original] = dict(fileID=file_id, guid=token, type=3)
        for row_data in original_config['ConfigDatas']:
            if row_data['GuiderItemType'] not in (0, 1, 2, 3, 6): continue
            target = copy.deepcopy(row_data)
            target['ItemUIList'] = [component_pointers[identity(PPtr(**pointer, assetsfile=config.assets_file).deref())] for pointer in row_data['ItemUIList']]
            config_data.append(target)
        display_token = hashlib.md5((scope + ':display-config').encode()).hexdigest()
        config_fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject={'fileID': 0}, m_PrefabInstance={'fileID': 0},
            m_PrefabAsset={'fileID': 0}, m_GameObject={'fileID': 0}, m_Enabled=1, m_EditorHideFlags=0,
            m_Script=binding.scripts['DirectionGuiderDisplayConfig'], m_Name='DirectionGuiderDisplayConfig', m_EditorClassIdentifier='',
            ConfigDatas=config_data, RelationDict=copy.deepcopy(original_config['RelationDict']))
        binding.script_guids.add(display_token)
        binding.queue.append((Path('DisplayConfig.asset'), display_token, {11400000: {'MonoBehaviour': config_fields}}))
        data_path = ROOT / 'unity/Assets/Official/World/Shared/MapTrackingDataCurrent/Resources/MapTracking/data.json'
        data = json.loads(data_path.read_bytes())
        binding.inputs[data_path.relative_to(ROOT).as_posix()] = sha(data_path.read_bytes())
        manager_row, = [r for r in rows if r['path'].endswith('/ItemIconManagerConfig.asset')]
        manager_obj = apk.asset(manager_row['bundle'], manager_row['path'])
        manager_fields = recovery.fields(manager_obj)
        selected_types = {r['ItemType'] for r in data['Items']}
        selected_ids = {r['ClassId'] for r in data['Items']}
        if selected_ids.intersection(manager_fields['IdList']) or selected_types.intersection(manager_fields['TypeList']):
            raise ValueError('Bind selected original tracking icon overrides: ' + repr(manager_fields))
        default_icon = PPtr(**manager_fields['DefPrefab'], assetsfile=manager_obj.assets_file).deref()
        item_row, = [r for r in rows if r['path'] == 'Assets/Prefabs/UI/Item/' + default_icon.read(check_read=False).m_Name + '.prefab']
        item_icon = binding.bind_prefab(item_row)
        if item_icon['original'] != identity(default_icon): raise ValueError('Original tracking default icon identity differs')
        requested = {r['RawIcon'] for r in data['Items']} | {'ItemIcon/GameHeadIcon/Monster/G_' + str(r['IconId']) for r in data['Monsters']}
        requested |= {r['Icon'] for r in data['Extensions'] if r['Icon']}
        resources, resource_sources, unaddressed = [], [], []
        for address in sorted(requested - {None, ''}):
            matches = [r for r in rows if r['address'] == 'Assets/Image/' + address]
            if not matches:
                # The official path loader cannot resolve a path absent from its
                # address manifest. Retain its failed/null handle branch.
                unaddressed.append(address)
                continue
            if len(matches) != 1: raise ValueError('Ambiguous tracking Sprite manifest address: ' + address)
            pointer, evidence = binding.resource(matches[0], 'Sprite')
            resources.append(dict(Path=address, Asset=pointer)); resource_sources.append(evidence)
        print('Recovered original dynamic tracking Sprites:', len(resources), flush=True)
        marker_data = ROOT / 'unity/Assets/Game/Resources/MainlineMiniMap/current-marker-data.json'
        marker = json.loads(marker_data.read_bytes())
        binding.inputs[marker_data.relative_to(ROOT).as_posix()] = sha(marker_data.read_bytes())
        heads = {r.get('IconHeadPrefab') for r in marker['Displays']} - {None, ''}
        heads.add('WorldStageIconhead/0default_icon_Head')
        unaddressed_prefabs = []
        for address in sorted(heads):
            matches = [r for r in rows if r['path'] == 'Assets/Prefabs/' + address + '.prefab']
            if not matches:
                unaddressed_prefabs.append(address)
                continue
            row, = matches
            result = binding.bind_prefab(row)
            resources.append(dict(Path=address, Asset=result['pointer'])); resource_sources.append(result)
            print('Recovered original tracking head:', address, flush=True)
        text_keys = set()
        def collect_text(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in ('myKey', 'Value') and isinstance(child, str): text_keys.add(child)
                    else: collect_text(child)
            elif isinstance(value, list):
                for child in value: collect_text(child)
        for _, _, value in binding.queue: collect_text(value)
        text_keys.update(('AutoInteraction_Entity_FunctionDisable_Tip','autoInteraction_lack_of_tili','ui_common_count_plus'))
        texts, language_sources = language(text_keys - {''}, apk.source)
        sounds = {}
        def collect_sounds(value, owner):
            if isinstance(value,dict):
                reference = value.get('WwiseObjectReference')
                if isinstance(reference,dict) and reference.get('m_PathID'):
                    obj = PPtr(**reference, assetsfile=owner.assets_file).deref()
                    if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'WwiseEventReference':
                        event = recovery.fields(obj)
                        sounds[event['id']] = binding.sound(value,owner)
                for child in value.values(): collect_sounds(child,owner)
            elif isinstance(value,list):
                for child in value:collect_sounds(child,owner)
        for _,_,panel,_ in recovery.outputs:
            for script in panel['scripts']:
                owner=binding.original(script['original']); collect_sounds(recovery.fields(owner),owner)
        queued={token for _,token,_ in binding.queue}
        for path,(token,raw) in binding.audio_outputs.items():
            if token not in queued:binding.queue.append((path,token,raw));queued.add(token)
        settings = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject={'fileID': 0}, m_PrefabInstance={'fileID': 0},
            m_PrefabAsset={'fileID': 0}, m_GameObject={'fileID': 0}, m_Enabled=1, m_EditorHideFlags=0,
            m_Script=binding.scripts['Zjcs.Official.MapTracking.MapTrackingNativeAssets'], m_Name='Assets', m_EditorClassIdentifier='',
            DisplayConfig=dict(fileID=11400000, guid=display_token, type=2), ItemPanel=prefabs['ItemPanel']['pointer'],
            TaskPanel=prefabs['TaskPanel']['pointer'], WorldWay=prefabs['WorldWay']['pointer'],
            ItemParent=prefabs['ItemPanel']['parent'], TaskParent=prefabs['TaskPanel']['parent'], WayParent=prefabs['WorldWay']['parent'],
            Resources=resources, Texts=[dict(Key=k, Value=v) for k, v in sorted(texts.items())], ItemIconPrefab=item_icon['pointer'],
            SafeAreaPath=safe_area['hierarchy'].lstrip('/'), **{k: safe_area['fields'][k] for k in ('PaddingTop','PaddingBottom','DisableTopAdapt','DisableBottomAdapt')},
            **{key: row['pointer'] for key, row in auto_prefabs.items()}, AutoConfig=auto_config, AutoWindowMask=auto_mask['pointer'])
        settings['Sounds']=[dict(EventId=event,Clip=pointer) for event,pointer in sorted(sounds.items())]
        settings['InteractionTrackerConfig']=tracker_config
        settings_token = hashlib.md5((scope + ':assets').encode()).hexdigest(); binding.script_guids.add(settings_token)
        binding.queue.append((Path('Resources/MapTracking/Assets.asset'), settings_token, {11400000: {'MonoBehaviour': settings}}))
        binding.resolve_all()
        remap = {token: hashlib.md5((scope + ':asset:' + token).encode()).hexdigest() for _, token, _ in binding.queue}
        def rewrite(value):
            if isinstance(value, dict): return {k: remap.get(v, v) if k == 'guid' and isinstance(v, str) else rewrite(v) for k, v in value.items()}
            if isinstance(value, list): return [rewrite(v) for v in value]
            return value
        binding.queue = [(path, remap[token], rewrite(data) if isinstance(data, dict) else data) for path, token, data in binding.queue]
        outputs = write_staged_assets(binding.queue, work / 'map-tracking-assets')
        for relative in tuple(outputs):
            if not relative.endswith('.wav.meta'): continue
            path = work / 'map-tracking-assets' / relative
            token = re.search(r'(?m)^guid: ([0-9a-f]{32})',path.read_text('utf8'))[1]
            path.write_text('fileFormatVersion: 2\nguid: '+token+'\nAudioImporter:\n  externalObjects: {}\n'
                '  serializedVersion: 7\n  defaultSettings:\n    serializedVersion: 2\n    loadType: 0\n'
                '    sampleRateSetting: 0\n    sampleRateOverride: 44100\n    compressionFormat: 0\n'
                '    quality: 1\n    conversionMode: 0\n  platformSettingOverrides: {}\n  forceToMono: 0\n'
                '  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n','utf8')
            outputs[relative]=sha(path.read_bytes())
        refs = verify_staged_asset_references(work / 'map-tracking-assets', outputs, binding.script_sources)
        for p, expected in recipe_inputs.items():
            if sha(p.read_bytes()) != expected: raise ValueError('Tracking recipe changed during recovery: ' + str(p))
            binding.inputs[p.relative_to(ROOT).as_posix()] = expected
        proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
            arrows=arrows, prefabs=prefabs, item_icon=item_icon, safe_area=safe_area, auto_prefabs=auto_prefabs, auto_config_source=auto_config_source,
            original_icon_manager=manager_fields, generated_guid_remap=remap,
            auto_window_mask=auto_mask, shared_playable_bodies=shared_bodies,
            audio_sources=binding.audio_proof,
            interaction_tracker_source=tracker_source,
            resource_sources=resource_sources, language_sources=language_sources,
            unaddressed_sprite_paths=unaddressed, unaddressed_prefab_paths=unaddressed_prefabs,
            config_source=apk.provenance(config), original_config=original_config,
            selected_display_types=[0, 1, 2, 3, 6], recovery=recovery.proof, staged_outputs=outputs, references=refs)
        (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    finally: apk.close()


def install(work):
    work = work.resolve(); proof = json.loads((work / RECEIPT.name).read_bytes())
    for relative, digest in proof['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != digest: raise ValueError('Changed tracking resource source: ' + relative)
    previous = json.loads(RECEIPT.read_bytes()).get('installed_outputs',{}) if RECEIPT.is_file() else {}
    staged = work / 'map-tracking-assets'
    # An existing scoped installation already resolved global GUID ownership.
    # Upgrade only that exact set, preserving GUIDs and verifying every old byte.
    upgrading = bool(previous) and all((DEST / name).relative_to(ROOT).as_posix() in previous for name in proof['staged_outputs'])
    if upgrading:
        for relative, expected in previous.items():
            if sha((ROOT / relative).read_bytes()) != expected:
                raise ValueError('Preserve changed installed tracking asset: ' + relative)
        for relative, expected in proof['staged_outputs'].items():
            origin, target = staged / relative, DEST / relative
            if sha(origin.read_bytes()) != expected: raise ValueError('Changed staged tracking asset: ' + relative)
            if relative.endswith('.meta'):
                guid = lambda p: re.search(rb'(?m)^guid: ([a-f0-9]{32})',p.read_bytes())[1]
                if guid(origin) != guid(target): raise ValueError('Tracking upgrade cannot change asset GUID: ' + relative)
        for relative in proof['staged_outputs']:
            origin, target = staged / relative, DEST / relative
            if origin.read_bytes() != target.read_bytes(): target.write_bytes(origin.read_bytes())
        proof['installed_outputs'] = {name:sha((ROOT / name).read_bytes()) for name in previous}
    else:
        proof['installed_outputs'] = install_staged_assets(work, staged, proof['staged_outputs'], DEST, 'map-tracking-current', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')


def inspect(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_map_world.bundle')
    try:
        apk = recovery.apk
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        chosen = [r for r in rows if r['path'].endswith('/WorldCanvas.prefab')
            or r['path'].startswith('Assets/Prefabs/UI/DirectionGuider/New/')
            or r['guid'] == '42f7c7d337558cb428f8905f9b30da83']
        result = []
        seen = set()
        for row in chosen:
            if row['bundle'] in seen: continue
            seen.add(row['bundle'])
            objects = apk.objects(row['bundle'])
            selected = []
            paths = {}
            roots = [ptr.deref() for path,ptr in apk.container(row['bundle'])
                if path.casefold() == row['path'].casefold() and ptr.deref().type.name == 'GameObject']
            def visit(go, path):
                value = go.read(check_read=False)
                path += '/' + value.m_Name
                for entry in value.m_Component: paths[identity(entry.component.deref())] = path
                transform = value.m_Component[0].component.deref().read(check_read=False)
                for child in transform.m_Children: visit(child.deref().read(check_read=False).m_GameObject.deref(), path)
            for root in roots: visit(root, '')
            for obj in objects:
                if obj.type.name != 'MonoBehaviour': continue
                mono = obj.read(check_read=False)
                script = mono.m_Script.read()
                name = script.m_ClassName
                if name == 'SafeArea' or name.startswith(('ShowMapRequire', 'DirectionGuider', 'MapItemDirection', 'MapMonsterDirection', 'MapPosListDirection')):
                    selected.append(dict(identity=identity(obj), type=name, hierarchy=paths.get(identity(obj)), fields=recovery.fields(obj), raw_sha256=sha(obj.get_raw_data())))
            result.append(dict(asset=row, components=selected))
        (work / 'tracking-native-components.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n', 'utf8')
        print('Inspected native tracking component fields:', work / 'tracking-native-components.json', flush=True)
    finally: recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--prepare', action='store_true'); parser.add_argument('--install', action='store_true')
    args = parser.parse_args(); (install if args.install else prepare if args.prepare else inspect)(args.workspace)
