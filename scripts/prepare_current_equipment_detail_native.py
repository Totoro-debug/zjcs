"""Stage the current native equipment detail, comparison and property controls."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, documents
from prepare_current_dungeon_controls import ControlResources
from prepare_current_dungeon_window import native_bytes
from prepare_current_battle_hud import identity, work_directory
from prepare_partner_card_native import guid
from home_native_prefab import register_script, restore_original_empty_values, bind_prefab
from UnityPy.classes.PPtr import PPtr
from prepare_current_partner_native import identity as original_identity
from prepare_current_creation_ui_sprites import CurrentUiSprites

NAMES = ('CharacterPanelEquipComparePanel', 'EquipDetailDialog')


def token(name):
    return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-equipment-detail-ui:' + name).hex


class EquipmentDetailResources(ControlResources):
    def asset_guid(self, source_guid):
        return token(source_guid)

    def load(self, source_guid):
        pointer = super().load(source_guid)
        # bind_prefab revisits its shared dependency queue when another native
        # subobject is resolved. Converted asset references must stay resolved.
        if pointer.get('guid'):
            self.script_guids.add(pointer['guid'])
        return pointer

    def replace(self, value):
        if isinstance(value, dict) and value.get('guid') and value.get('fileID'):
            if value['guid'] in getattr(self, 'audio_guid_remap', {}):
                return dict(value, guid=self.audio_guid_remap[value['guid']])
            original = self.prefab_subobjects.get((value['guid'], value['fileID']))
            if original is not None:
                return self.prefab_subobject(original, value['guid'])
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'}:
            if (value['ns'] == value['asm'] == 'Zjcs.Official.WorldUI'
                    and value['class'] in ('WorldStateGameObjectConfig', 'WorldStateUIColorConfig', 'WorldStateMultiLanguagesConfig')):
                return dict(value)
            if value == dict(**{'class': 'StateSpriteAssetProxyConfig', 'ns': 'Zjcs.Official.HomeHudUI', 'asm': 'Zjcs.Official.HomeHudUI'}):
                return dict(value)
            if value == {'class': 'StateUIColorConfig', 'ns': '', 'asm': 'Framework'}:
                return dict(value, **{'class': 'WorldStateUIColorConfig',
                    'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'})
            if value == {'class': 'StateSpriteAssetProxyConfig', 'ns': '', 'asm': 'Framework'}:
                return dict(value, ns='Zjcs.Official.HomeHudUI', asm='Zjcs.Official.HomeHudUI')
        if isinstance(value, dict) and value.get('mAssetGuid') and 'ContainerSource' in value:
            self.bind_dynamic_sprite(value['mAssetGuid'])
        return super().replace(value)

    def prefab_subobject(self, obj, source_guid):
        if obj.type.name == 'GameObject':
            root = obj
        else:
            root = PPtr(**self.recovery.fields(obj)['m_GameObject'], assetsfile=obj.assets_file).deref()
        while True:
            transform, = [entry.component.deref() for entry in root.read().m_Component
                          if entry.component.deref().type.name in ('Transform', 'RectTransform')]
            parent = transform.read().m_Father
            if not parent.path_id:
                break
            root = parent.read().m_GameObject.deref()
        key = original_identity(root)
        if key not in self.external_prefabs:
            path = self.native_path(source_guid, root)
            relative = path.relative_to(self.native).as_posix()
            docs = documents(path.read_text('utf8'))
            native_root, = [file_id for file_id, row in docs.items() if 'GameObject' in row
                and (docs[row['GameObject']['m_Component'][0]['component']['fileID']].get('Transform')
                  or docs[row['GameObject']['m_Component'][0]['component']['fileID']].get('RectTransform'))['m_Father']['fileID'] == 0]
            scope = 'zjcs:current-equipment-detail-native'
            name = 'EquipmentPrefab_' + hashlib.sha256(key.encode()).hexdigest()[:16]
            _, _, pointer, selection = bind_prefab(self, self.recovery.apk.provenance(root)['bundle'],
                relative, name, scope, source_root=root, native_root_id=native_root,
                prepare_component=prepare_component,
                external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
            self.script_guids.add(pointer['guid'])
            self.external_prefabs[key] = dict(pointer=pointer, selection=selection)
        record = self.external_prefabs[key]
        file_id = record['selection']['objects'].get(original_identity(obj))
        if file_id is None:
            raise ValueError('Native equipment prefab lost its original subobject: ' + original_identity(obj))
        return dict(fileID=file_id, guid=record['pointer']['guid'], type=3)

    def bind_dynamic_sprite(self, asset_guid):
        if not hasattr(self, 'dynamic_sprites_by_guid'):
            self.dynamic_sprites_by_guid = {}
            self.asset_manifest = read_asset_manifest(
                self.recovery.apk.source.manifest_bytes('DefaultPackage', self.recovery.apk.archive))
        if asset_guid in self.dynamic_sprites_by_guid:
            return
        record, = [row for row in self.asset_manifest if row['guid'] == asset_guid]
        obj, = [p.deref() for path, p in self.recovery.apk.container(record['bundle'])
            if path.casefold() == record['path'].casefold() and p.deref().type.name == 'Sprite']
        source_key, source_id = self.recovery.fields(obj)['m_RenderDataKey']
        render_guid = ''.join(format(source_key['data[' + str(i) + ']'], '08x')[::-1] for i in range(4))
        if render_guid != asset_guid:
            raise ValueError('Dynamic equipment sprite differs from original GUID')
        # Decode the original Sprite/atlas directly. Name-based native exports
        # can contain several historical representations of the same render
        # key; the shared current Sprite converter verifies the actual mesh,
        # UVs, texture mip chain and sampling settings without selecting one.
        if not hasattr(self, 'dynamic_converter'):
            self.dynamic_converter = CurrentUiSprites(self.recovery.apk, self.work / 'equipment-detail-sprites')
            self.dynamic_texture_guids = {}
        native = self.dynamic_converter.sprite(obj)
        for identity_key, row in self.dynamic_converter.textures.items():
            if row['guid'] in self.dynamic_texture_guids:
                continue
            scoped = token('dynamic-texture:' + identity_key)
            self.dynamic_texture_guids[row['guid']] = scoped
            path = ROOT / row['path']
            if identity(path)['sha256'] != row['sha256']:
                raise ValueError('Current equipment texture conversion changed')
            self.queue.append((Path('DynamicTextures') / (hashlib.sha256(identity_key.encode()).hexdigest()[:20] + '.asset'), scoped, path.read_bytes()))
            self.script_guids.add(scoped)
            self.inputs[row['path']] = row['sha256']
            self.inputs[row['path'] + '.meta'] = row['meta_sha256']
        path = ROOT / native['path']
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != native['sha256']:
            raise ValueError('Current equipment Sprite conversion changed')
        for original, scoped in self.dynamic_texture_guids.items():
            raw = raw.replace(('guid: ' + original).encode(), ('guid: ' + scoped).encode())
        scoped = token('dynamic-sprite:' + original_identity(obj))
        self.queue.append((Path('DynamicSprites') / (hashlib.sha256(original_identity(obj).encode()).hexdigest()[:20] + '.asset'), scoped, raw))
        self.script_guids.add(scoped)
        self.inputs[native['path']] = native['sha256']
        self.inputs[native['path'] + '.meta'] = native['meta_sha256']
        pointer = dict(fileID=native['file_id'], guid=scoped, type=2)
        self.dynamic_sprites_by_guid[asset_guid] = dict(pointer=pointer, manifest_asset=record,
            original=original_identity(obj), original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            source=self.recovery.apk.provenance(obj), native=native)

    def learn(self, source, native, owner):
        # Unity's built-in asset file contains many sprites under one GUID;
        # fileID distinguishes Background/Knob/etc. Keep the verified native
        # pointer, as replace() already does, rather than treating the file's
        # GUID as a one-to-one original-object identity.
        if (isinstance(source, dict) and source.get('m_PathID') and isinstance(native, dict)
                and native.get('guid') == '0000000000000000f000000000000000'):
            obj = PPtr(**source, assetsfile=owner.assets_file).deref()
            if obj.type.name != 'Sprite':
                raise ValueError('Review original built-in equipment dependency')
            fields = self.recovery.fields(obj)
            key, file_id = fields['m_RenderDataKey']
            if file_id != native['fileID'] or key != {'data[0]': 0, 'data[1]': 0, 'data[2]': 15, 'data[3]': 0}:
                raise ValueError('Original built-in equipment sprite identity differs')
            self.builtin_sprites[obj.assets_file.name + ':' + str(obj.path_id)] = dict(
                source=self.recovery.apk.provenance(obj), raw_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
                name=fields['m_Name'], pointer=dict(native))
            return
        if (isinstance(source, dict) and source.get('m_PathID') and isinstance(native, dict)
                and native.get('guid') and native.get('fileID')
                and not native['guid'].startswith('0000000000000000')):
            obj = PPtr(**source, assetsfile=owner.assets_file).deref()
            if (obj.type.name == 'GameObject' or (obj.type.name in ('MonoBehaviour', 'RectTransform', 'Transform')
                    and self.recovery.fields(obj).get('m_GameObject', {}).get('m_PathID'))):
                pointer_key = native['guid'], native['fileID']
                previous = self.prefab_subobjects.get(pointer_key)
                if previous is not None and original_identity(previous) != original_identity(obj):
                    raise ValueError('Native equipment prefab subobject identity collides')
                self.prefab_subobjects[pointer_key] = obj
                return
        return super().learn(source, native, owner)

    def register_scripts(self):
        super().register_scripts()
        self.builtin_sprites = {}
        self.prefab_subobjects = {}
        self.external_prefabs = {}
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        for name in ('CharacterPanelEquipComparePanel', 'EquipDetailDialog', 'EquipPropPanel', 'EquipMutillPropItem', 'EquipSpecialPropItem', 'EquipSuitPropItem', 'EquipSuitPropsGroupUI', 'EquipSuitGridItem', 'EquipSuitTipUI', 'RankIsMatchDesc', 'EquipCompareRedDotItem', 'EquipPanelHaveBetterRedDotItem', 'PlayerGemPropItem', 'PlayerGemBlessPropItem'):
            register_script(self, name, runtime / 'Official/EquipmentUI' / (name + '.cs'))
        register_script(self, 'StoryNodeRegister', runtime / 'Official/StoryNodes/StoryNodeRegister.cs')
        official = runtime / 'Official'
        register_script(self, 'ButtonSound', official / 'WorldUI/WorldButtonSound.cs')
        for path in (official / 'ItemDetailUI').glob('*.cs'):
            if Path(str(path) + '.meta').exists():
                register_script(self, path.stem, path)
        for name, path in {
            'GMFunction.ItemDetailGmTools': 'ItemDetailUI/ItemDetailGmTools.cs',
            'EquipLockUI': 'EquipmentUI/EquipLockUI.cs',
            'EquipPosListConfig': 'HomeHudUI/EquipPosListConfig.cs',
            'IntroductionPopBtn': 'HomePlayerInfoUI/HomeIntroductionPopBtn.cs',
            'BlessPropBtn': 'ProfessionUI/ProfessionBlessPropBtn.cs',
            'HyperLinkClickListener': 'ProfessionUI/HyperLinkClickListener.cs',
            'PlayerPropItem': 'ProfessionUI/ProfessionPlayerPropItem.cs',
            'PropUpgradeEffectAgent': 'ProfessionUI/PropUpgradeEffectAgent.cs',
            'ShareItemBtn': 'TreasureDetailUI/ShareItemBtn.cs',
            'TMPColorGradient': 'World/NativeLabelUI/TMPColorGradient.cs',
            'UIToggleObject': 'SkillsUI/UIToggleObject.cs',
            'LoopVerticalScrollWithMaxHeight': 'SkillsUI/LoopVerticalScrollWithMaxHeight.cs',
            'AwardPanelLayoutElement': 'WorldUI/AwardPanelLayoutElement.cs',
            'UITouchPass': 'PartnersUI/DialoguePlayback/UITouchPass.cs',
            'ShowRemainTimeInfo': 'ProfessionUI/ShowRemainTimeInfo.cs',
            'RedDotInHomeItem': 'ProfessionUI/ProfessionRedDotInHomeItem.cs',
            'RedDotMirrorItem': 'ProfessionUI/ProfessionRedDotMirrorItem.cs',
            'RedDotMutexItem': 'ProfessionUI/ProfessionRedDotMutexItem.cs',
        }.items(): register_script(self, name, official / path)


def prepare_component(binding, script, fields):
    original = binding.recovery.fields(binding.original(script['original']))
    restore_original_empty_values(original, fields)
    if script['type'] == 'ButtonSound':
        owner = binding.original(script['original'])
        fields['ClickEvent'] = binding.sound(original['ClickEvent'], owner)
        if fields['ClickEvent'].get('guid'):
            binding.script_guids.add(fields['ClickEvent']['guid'])
    if script['type'] == 'PopupWindowSound':
        owner = binding.original(script['original'])
        for key in ('ShowSound', 'HideSound'):
            fields[key] = binding.sound(original[key], owner)


def stage(work):
    work = work_directory(work)
    recovered = work / 'current-equipment-detail-native'
    recovery = PartnerNativeRecovery()
    apk = recovery.apk
    assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    for name in NAMES:
        asset, = [row for row in assets if row['path'].endswith('/' + name + '.prefab')]
        recovery.recover(name, recovered, bundle=asset['bundle'], native_relative=asset['path'].removeprefix('Assets/'))
    recovery.finalize()
    roots = tuple(recovery.outputs)
    binding = EquipmentDetailResources(work, recovery=recovery, allow_checkpoint=True)
    root_guids = {}
    for source, output, data, record in roots:
        key = guid(Path(str(source) + '.meta'))
        root_guids[key] = dict(fileID=data['root'], guid=token(record['name']), type=3)
        binding.redirects[key] = root_guids[key]
        binding.script_guids.add(root_guids[key]['guid'])
    font = ROOT / 'unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    font_guid = guid(Path(str(font) + '.meta'))
    font_data, = [r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
    for consumed in (font, Path(str(font) + '.meta')):
        binding.inputs[consumed.relative_to(ROOT).as_posix()] = identity(consumed)['sha256']
    binding.script_guids.add(font_guid)
    converted, proofs = {}, []
    for source, output, data, record in roots:
        docs = data['documents']
        text_materials = {docs[r['nativeFileID']]['MonoBehaviour']['m_sharedMaterial'].get('guid')
            for r in data['scripts'] if r['type'] == 'TextMeshProUGUI'}
        for key, pointer in data['external'].items():
            obj = binding.original(key)
            binding.objects[pointer['guid']] = obj
            if obj.type.name == 'MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'], assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName == 'TMP_FontAsset':
                binding.redirects[pointer['guid']] = dict(fileID=11400000, guid=font_guid, type=2)
            elif obj.type.name == 'Material' and pointer['guid'] in text_materials:
                binding.redirects[pointer['guid']] = dict(font_data['material'], guid=font_guid, type=2)
        for key, file_id in data['objectMap'].items():
            obj = binding.original(key)
            binding.learn(recovery.fields(obj), next(iter(docs[file_id].values())), obj)
        missing = sorted({'.'.join(filter(None, (row['namespace'], row['type']))) for row in data['scripts']} - binding.scripts.keys())
        if missing:
            raise ValueError('Port original equipment components: ' + ', '.join(missing))
        restored = []
        for row in data['scripts']:
            fields = docs[row['nativeFileID']]['MonoBehaviour']
            changes = restore_original_empty_values(recovery.fields(binding.original(row['original'])), fields)
            if changes:
                restored.append(dict(original=row['original'], fields=changes))
            fields['m_Script'] = binding.scripts['.'.join(filter(None, (row['namespace'], row['type'])))]
            prepare_component(binding, row, fields)
        converted[record['name']] = binding.replace(docs)
        proofs.append(dict(record, restorations=restored))
    # These addresses are constructed by LanguageUtils at runtime rather than
    # serialized into the native hierarchy. Convert the actual current assets.
    quality_backgrounds = [row for row in assets if re.fullmatch(
        r'Assets/Image/UI/ItemDetailDialog/Img(White|Blue|Purple|Orange|Gold|Red|Rainbow)_PopUps(_Small)?\.png', row['path'])]
    required_backgrounds = {'Assets/Image/UI/ItemDetailDialog/ImgWhite_PopUps.png',
                            'Assets/Image/UI/ItemDetailDialog/ImgWhite_PopUps_Small.png'}
    if not required_backgrounds.issubset({row['path'] for row in quality_backgrounds}):
        raise ValueError('Resolve the current original first-equipment quality backgrounds')
    for row in quality_backgrounds:
        binding.bind_dynamic_sprite(row['guid'])
    cursor = 0
    while cursor < len(binding.queue):
        item = binding.queue[cursor][2]
        cursor += 1
        if isinstance(item, dict):
            binding.replace(item)
    queued = {asset_guid for _, asset_guid, _ in binding.queue}
    for relative, (asset_guid, raw) in binding.audio_outputs.items():
        if asset_guid not in queued:
            binding.queue.append((relative, asset_guid, raw))
            queued.add(asset_guid)
    binding.audio_guid_remap = {asset_guid: token('audio:' + asset_guid)
        for asset_guid, _ in binding.audio_outputs.values()}
    binding.script_guids.update(binding.audio_guid_remap.values())
    folder = work / 'current-equipment-detail'
    outputs = []

    def write(relative, raw):
        target = folder / 'staged' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs.append(dict(path=relative, staged=identity(target), previous=identity(ROOT / relative) if (ROOT / relative).is_file() else None))

    from current_initial_equipment_sources import verify as verify_initial_sources
    initial_sources = verify_initial_sources(apk)
    relative = 'unity/Assets/Game/Resources/Equipment/initial-item-sources.json'
    write(relative, (json.dumps(dict(Manifest=apk.version, Items=initial_sources['Items']), ensure_ascii=False, indent=2) + '\n').encode())
    write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token('initial-item-sources') + '\nTextScriptImporter:\n  externalObjects: {}\n').encode())

    for name, docs in converted.items():
        relative = 'unity/Assets/Game/Resources/Equipment/UI/' + name + '.prefab'
        write(relative, native_bytes(binding.replace(docs)))
        write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token(name) + '\nPrefabImporter:\n  externalObjects: {}\n').encode())
    dynamic = getattr(binding, 'dynamic_sprites_by_guid', {})
    image_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
    image_catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
        m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1,
        m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=guid(Path(str(image_script) + '.meta')), type=3),
        m_Name='Original equipment detail sprite bindings', m_EditorClassIdentifier='',
        Entries=[dict(Path=row['manifest_asset']['path'], AssetGuid=key, Asset=row['pointer'])
                 for key, row in dynamic.items()])
    relative = 'unity/Assets/Game/Resources/Equipment/DetailImages.asset'
    write(relative, native_bytes({11400000: dict(MonoBehaviour=image_catalog)}))
    write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token('detail-images') + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    for relative, asset_guid, item in binding.queue:
        raw = native_bytes(binding.replace(item)) if isinstance(item, dict) else item
        target = 'unity/Assets/Official/Equipment/NativeDetail/' + relative.as_posix()
        write(target, raw)
        asset_guid = binding.audio_guid_remap.get(asset_guid, asset_guid)
        importer = {'.shader': 'ShaderImporter', '.ttf': 'TrueTypeFontImporter', '.otf': 'TrueTypeFontImporter',
            '.prefab': 'PrefabImporter', '.wav': 'AudioImporter'}.get(relative.suffix, 'NativeFormatImporter')
        settings = '' if importer != 'AudioImporter' else ('  serializedVersion: 7\n  defaultSettings:\n'
            '    loadType: 0\n    sampleRateSetting: 0\n    compressionFormat: 0\n    quality: 1\n'
            '  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n')
        write(target + '.meta', ('fileFormatVersion: 2\nguid: ' + asset_guid + '\n' + importer + ':\n  externalObjects: {}\n' + settings).encode())
    from prepare_map16_story_source import decode_localization
    keys = {fields['myKey'] for docs in converted.values() for value in docs.values()
        if (fields := value.get('MonoBehaviour', {})).get('myKey')}
    for _, _, item in binding.queue:
        if isinstance(item, dict):
            keys.update(fields['myKey'] for value in item.values()
                if (fields := value.get('MonoBehaviour', {})).get('myKey'))
    original_code = apk.source.prepared_path / 'official-code'
    for name in ('EquipDetailDialog', 'EquipPropPanel', 'EquipSpecialPropItem', 'EquipSuitPropsGroupUI',
                 'EquipSuitTipUI', 'PlayerGemPropItem', 'PlayerGemBlessPropItem', 'CharacterPanelEquipComparePanel'):
        text = (original_code / 'client-source' / (name + '.cs')).read_text('utf-8-sig')
        keys.update(re.findall(r'"((?:ui_|CharacterPanel\.|GemItem\.)[^"\r\n]+)"', text))
    # LanguageUtils.GetItemNameKey for the initial weapon awards. These are
    # dynamic controller inputs, not serialized text labels in the prefab.
    keys.update(('item_20000_name', 'item_20500_name'))
    keys.update(('ItemType.Sword', 'ItemType.Wand'))
    keys.update('Quality.' + name for name in ('White', 'Blue', 'Purple', 'Orange', 'Gold', 'Red', 'Rainbow'))
    optional_keys = {'item_' + str(item) + suffix for item in (20000, 20500, 30000, 30500)
                     for suffix in ('_desc', '_func_desc')}
    keys.update(optional_keys)
    keys.update(('item_30000_name', 'item_30500_name'))
    literal_candidates = {key for key in keys if not re.sub(r'<[^>]+>|\{\d+\}', '', key).strip('+-0123456789.,%[](): /')}
    texts, language = decode_localization(apk, keys, keys - literal_candidates - optional_keys)
    literal_keys = literal_candidates - texts.keys()
    texts.update({key: key for key in literal_keys})
    relative = 'unity/Assets/Game/Resources/Equipment/UI/detail-texts.json'
    write(relative, (json.dumps(dict(texts=[dict(key=key, text=value) for key, value in texts.items()], literal_keys=sorted(literal_keys)),
        ensure_ascii=False, indent=2) + '\n').encode())
    write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token('detail-texts') + '\nTextScriptImporter:\n  externalObjects: {}\n').encode())
    sources = apk.source.verify_code_files([original_code / 'client-source' / (name + '.cs')
        for name in ('CharacterPanelEquipComparePanel', 'EquipDetailDialog', 'EquipPropPanel', 'EquipMutillPropItem', 'EquipSpecialPropItem', 'EquipSuitPropItem', 'EquipSuitPropsGroupUI', 'EquipSuitGridItem', 'EquipSuitTipUI', 'RankIsMatchDesc', 'EquipCompareRedDotItem', 'EquipPanelHaveBetterRedDotItem', 'EquipRedDotItemBase', 'PlayerGemPropItem', 'PlayerGemBlessPropItem', 'RedDotInHomeItem', 'RedDotMirrorItem', 'RedDotMutexItem')])
    sources[Path(__file__).resolve().relative_to(ROOT).as_posix()] = identity(Path(__file__).resolve())['sha256']
    sources.update(initial_sources['original_sources'])
    source_verifier = ROOT / 'scripts/current_initial_equipment_sources.py'
    sources[source_verifier.relative_to(ROOT).as_posix()] = identity(source_verifier)['sha256']
    proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, prefabs=proofs,
        original_sources=sources, inputs=binding.inputs, runtime_scripts=binding.script_sources,
        dependencies=binding.proof, outputs=outputs, language_font=identity(font), language=language,
        builtin_sprites=binding.builtin_sprites,
        dynamic_sprites=dynamic,
        external_prefabs=binding.external_prefabs,
        audio=binding.audio_proof, audio_guid_remap=binding.audio_guid_remap,
        scope='Current native equipment detail/comparison staging. Bind shared formal equipment, property, item-detail and window services before adopting these prefabs.',
        quality_backgrounds=quality_backgrounds, initial_item_sources=initial_sources)
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged original equipment detail:', len(converted), 'prefabs,', len(binding.queue), 'dependencies', flush=True)


def install(work):
    work = work_directory(work)
    proof = json.loads((work / 'current-equipment-detail/source-manifest.json').read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use the current equipment source')
    for path, expected in {**proof['original_sources'], **proof['inputs']}.items():
        if identity(ROOT / path)['sha256'] != expected:
            raise ValueError('Equipment detail input changed: ' + path)
    for row in proof['runtime_scripts'].values():
        for suffix, key in (('', 'sha256'), ('.meta', 'meta_sha256')):
            path = ROOT / (row['path'] + suffix)
            if identity(path)['sha256'] != row[key]:
                raise ValueError('Equipment detail runtime component changed: ' + row['path'])
    plan = []
    for row in proof['outputs']:
        staged, target = ROOT / row['staged']['path'], ROOT / row['path']
        if identity(staged) != row['staged']:
            raise ValueError('Equipment detail staging changed')
        if target.is_file() and identity(target)['sha256'] != row['staged']['sha256']:
            if row['previous'] is None or identity(target) != row['previous']:
                raise ValueError('Preserve changed equipment detail asset: ' + row['path'])
        plan.append((staged, target))
    for staged, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != staged.read_bytes():
            target.write_bytes(staged.read_bytes())
    parents = {parent for _, target in plan for parent in target.parents
        if parent.is_relative_to(ROOT / 'unity/Assets') and parent != ROOT / 'unity/Assets'}
    for parent in sorted(parents):
        meta = Path(str(parent) + '.meta')
        if not meta.exists():
            meta.write_text('fileFormatVersion: 2\nguid: ' + token(parent.relative_to(ROOT).as_posix())
                + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
    proof['installed_outputs'] = [identity(target) for _, target in plan]
    receipt = ROOT / 'assets/reference/character-ui/equipment-detail-native-source-manifest.json'
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed native equipment detail staging for runtime validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else stage(args.workspace)
