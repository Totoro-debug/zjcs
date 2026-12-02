"""Recover and bind the complete current original task window and its prefab closure."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from home_native_assets import write_staged_assets, verify_staged_asset_references
from home_native_prefab import bind_prefab, register_script, load_mesh, load_controller, namespace_loaded, restore_original_empty_values
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, identity
from prepare_home_task_ui_native import HomeTaskUiBinding
from prepare_partner_card_native import PartnerCardBinding, guid, sha
from npc_travel_language import language
from official_tables import Constructors

BUNDLE = 'defaultpackage_assets_prefabs_ui_task.bundle'
SCOPE = 'zjcs:home-task-window'


class HomeTaskWindowBinding(HomeTaskUiBinding):
    def __init__(self, work):
        # Use the selected active conversion checkpoint. The inherited roster
        # binder's bookkeeping is retained without changing its legacy defaults.
        self.original_pointers = {}
        self.prefab_object_pointers = {}
        self.prefab_references = {}
        self.original_objects_by_guid = {}
        PartnerCardBinding.__init__(self, work, recovery=PartnerNativeRecovery(bundle=BUNDLE), allow_checkpoint=True)
        self.bound_prefabs = {}
        self.dynamic_prefabs = {}
        self.empty_values = []
        self.material_classes = set()
        self.manifest_assets = read_asset_manifest(self.recovery.apk.source.manifest_bytes('DefaultPackage', self.recovery.apk.archive))
        self.by_asset_guid = {row['guid']: row for row in self.manifest_assets}
        self.tip_source_objects = {}

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for folder in ('HomeTaskUI', 'HomeTaskActivityUI', 'HomeTaskHonorUI', 'HomeTaskCostUI'):
            for path in (runtime / folder).glob('*.cs'):
                register_script(self, path.stem, path)
        for name in ('FunctionDisabledInterceptor', 'TabItemTopBarSwitcher', 'FlickerCounter', 'TopBarHandler', 'PanelTitle', 'PreviewTool'):
            register_script(self, name, runtime / 'ProfessionUI' / (name + '.cs'))
        paths = {
            'CountRedDotImage': 'WorldUI/WorldCountRedDotImage.cs',
            'MirrorImage': 'WorldUI/MirrorImage.cs',
            'ListItemShowSequence': 'PartnersUI/ListItemShowSequence.cs',
            'HonorTitleItemProvider': 'TeamUI/HonorTitleItemProvider.cs',
            'HonorTitleItem': 'TeamUI/HonorTitleItem.cs',
            'UIToggleObject': 'SkillsUI/UIToggleObject.cs',
            'MultiFontTextMaterial': 'ActivityBattleUI/MultiFontTextMaterial.cs',
            'NpcFriendshipLevelShowGroup': 'PartnersUI/Roster/NpcFriendshipLevelShowGroup.cs',
            'PlayerCostMoneyContent': 'HomeCurrencyWindowsUI/PlayerCostMoneyContent.cs',
            'ItemProgress': 'WorldUI/WorldItemProgress.cs',
            'UnityEngine.UI.LoopVerticalScrollRectMulti': 'WorldUI/LoopScroll/LoopVerticalScrollRectMulti.cs',
            'UnityEngine.UI.DelegateTaskScrollRect': 'HomeTaskUI/DelegateTaskScrollRect.cs',
            'UnityEngine.UI.Ext.TabAnimatorTransition': 'WorldUI/WorldTabAnimatorTransition.cs',
        }
        for name, path in paths.items():
            register_script(self, name, runtime / path)

    def checked_prefab(self, relative):
        path = self.native / relative
        for item in (path, Path(str(path) + '.meta')):
            key = item.relative_to(self.cache / self.recovery.export_name).as_posix()
            raw = item.read_bytes()
            if sha(raw) != self.checked[key]:
                raise ValueError('Selected original task prefab export differs: ' + str(item))
            self.inputs[item.relative_to(ROOT).as_posix()] = sha(raw)

    def controller(self, source_guid, obj):
        # Use the shared controller verifier against the active checkpoint;
        # older home imports used the retired native-export-all cache path.
        result = load_controller(self, source_guid, obj)
        self.script_guids.add(result['guid'])
        return result

    def tip_address(self, obj, original_type):
        result = super().tip_address(obj, original_type)
        key = identity(obj)
        token = hashlib.md5((SCOPE + ':tip-address:' + key).encode()).hexdigest()
        if result['guid'] == token:
            return result
        old = result['guid']
        result['guid'] = token
        payload = hashlib.md5((SCOPE + ':tip-source-objects').encode()).hexdigest()
        self.script_guids.update((token, payload))
        for index, (path, asset_guid, data) in enumerate(self.queue):
            if asset_guid == old:
                for doc in data.values():
                    doc['MonoBehaviour']['sourceGraphData']['guid'] = payload
                self.queue[index] = (path, token, data)
        self.proof[key]['guid'] = token
        return result

    def replace(self, value):
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'}:
            resolved = {
                ('WorldStateGameObjectConfig', 'Zjcs.Official.WorldUI', 'Zjcs.Official.WorldUI'),
                ('WorldStateUIColorConfig', 'Zjcs.Official.WorldUI', 'Zjcs.Official.WorldUI'),
                ('StateAnimatorConfig', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.PartnersUI'),
                ('StateMultiLanguageConfig', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.PartnerDetailUI'),
                ('StateSpriteAssetProxyConfig', 'Zjcs.Official.HomeHudUI', 'Zjcs.Official.HomeHudUI'),
            }
            if (value['class'], value['ns'], value['asm']) in resolved:
                return value
        if value == {'class': 'StateMultiLanguageConfig', 'ns': '', 'asm': 'Framework'}:
            return dict(value, ns='Zjcs.Official.PartnersUI', asm='Zjcs.Official.PartnerDetailUI')
        return super().replace(value)

    @staticmethod
    def prepare_component(binding, script, fields):
        owner = binding.original(script['original'])
        original = binding.recovery.fields(owner)
        restored = restore_original_empty_values(original, fields)
        if restored:
            binding.empty_values.append(dict(original=script['original'], fields=restored))
        if script['type'] == 'PopupWindowSound':
            for field in ('ShowSound', 'HideSound'):
                fields[field] = binding.sound(original[field], owner)
        elif script['type'] == 'ButtonSound':
            fields['ClickEvent'] = binding.sound(original['ClickEvent'], owner)
        elif script['type'] == 'UIClickSound':
            binding.sound(original['AkEvent'], owner)
        if script['type'] == 'ActivityPiggyBankStarEffectContent':
            binding.bind_dynamic_prefab(original['mStarEffectPrefab']['mAssetGuid'])
        if script['type'] == 'MultiFontTextMaterial':
            binding.material_classes.add(original['MaterialClassName'])

    def asset_object(self, row, kind):
        obj, = [pointer.deref() for path, pointer in self.recovery.apk.container(row['bundle'])
            if path.casefold() == row['path'].casefold() and pointer.deref().type.name == kind]
        return obj

    def bind_delegate_currency(self):
        source = self.recovery.apk.source
        code = source.prepared_path / 'official-code'
        constructors = Constructors(code)
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
            re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables, proofs = {}, {}
        for obj in self.recovery.apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset': continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in ('game_settings', 'item'): continue
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            proofs[name] = dict(source=self.recovery.apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=mapping[name])
        item_id = tables['game_settings']['TaskSettings']['DelegateTaskAddCountItemId']
        item, = [row for row in tables['item'] if row['ClassId'] == item_id]
        path = 'Assets/Image/' + item['RawIcon']
        asset, = [row for row in self.manifest_assets if row.get('address', '').casefold() == path.casefold()
            or row['path'].casefold() == (path + '.png').casefold()]
        self.bind_dynamic_sprite(asset['guid'])
        consumed = [code / 'client-source' / name for name in
            ('PlayerItemUIGetItemIdFactory.cs', 'PlayerItemUIHandlerFactory.cs')]
        consumed.append(code / 'common-source/Common/PlayerItemType.cs')
        for name in constructors.sources:
            candidate = code / 'common-source/Common' / (name + '.cs')
            if not candidate.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'):
                candidate = code / 'common-source/Common.LubanGen' / (name + '.cs')
            if candidate.read_text('utf-8-sig') != constructors.sources[name]:
                raise ValueError('Record the exact constructor consumed by the table decoder: ' + name)
            consumed.append(candidate)
        self.inputs.update(source.verify_code_files(consumed))
        for path in (code / 'global-metadata.dat', ROOT / 'scripts/official_tables.py'):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        return dict(type=38, item=item, tables=proofs, **self.dynamic_sprites_by_guid[asset['guid']])

    def bind_runtime_resources(self):
        keys, font_names = set(), set()
        delegate_currency = self.bind_delegate_currency()
        keys.add('item_' + str(delegate_currency['item']['ClassId']) + '_name')
        def collect(value):
            if isinstance(value, dict):
                if value.get('myKey'):
                    keys.add(value['myKey'])
                if 'm_AtlasTextures' in value:
                    font_names.add(value['m_Name'])
                for child in value.values():
                    collect(child)
            elif isinstance(value, list):
                for child in value:
                    collect(child)
        for _, _, data in self.queue:
            if isinstance(data, dict):
                collect(data)
        configs = {}
        for suffix in ('Assets/Fonts & Materials/MultiLanguageFontConfig.json', 'RawFonts/FontAssetFontConfig.json'):
            row, = [row for row in self.manifest_assets if row['path'] == 'Assets/TextMesh Pro/' + suffix]
            obj = self.asset_object(row, 'TextAsset')
            configs[Path(suffix).name] = json.loads(obj.read().m_Script)
            self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj), type='TextAsset',
                original_sha256=sha(obj.get_raw_data()), usage='Original runtime font/material address configuration')
        regional = configs['MultiLanguageFontConfig.json']
        region = regional['RegionFontAssetDict']['CN']
        font_names.update([region['Default'], *region['Fallbacks'], regional['FontAssetDict']['zh_CN']])
        definitions = configs['FontAssetFontConfig.json']['FontAssetInfoDict']
        materials = []
        for font in sorted(font_names):
            source_name = Path(definitions[font]['FontPath']).stem
            for style in sorted(self.material_classes):
                address = source_name + ' - ' + style + '.g'
                row, = [row for row in self.manifest_assets if row['address'] == address]
                obj = self.asset_object(row, 'Material')
                native = self.native / row['path'].removeprefix('Assets/')
                source_guid = guid(Path(str(native) + '.meta'))
                self.objects[source_guid] = obj
                self.assets[source_guid] = native
                materials.append(dict(asset=row, pointer=self.load(source_guid)))
        texts, text_sources = language(keys, self.recovery.apk.source)
        missing = keys - texts.keys()
        if missing - {'{0}', '{0}/{1}'}:
            raise ValueError('Original task window language keys are absent: ' + repr(missing))
        self.inputs.update(text_sources)
        self.queue.append((Path('home-task-window-texts.json'), hashlib.md5((SCOPE + ':texts').encode()).hexdigest(),
            (json.dumps(dict(manifest=self.recovery.apk.version, texts=[dict(key=key, text=value)
                for key, value in sorted(texts.items())]), ensure_ascii=False, indent=2) + '\n').encode('utf8')))
        return dict(materials=materials, sprites=getattr(self, 'dynamic_sprites_by_guid', {}), delegate_currency=delegate_currency,
            prefabs=self.dynamic_prefabs, language_keys=sorted(keys), literal_format_keys=sorted(missing),
            font_material_source_names=sorted(font_names))

    def bind_dynamic_prefab(self, asset_guid):
        if asset_guid in self.dynamic_prefabs:
            return
        row = self.by_asset_guid[asset_guid]
        if not row['path'].endswith('.prefab'):
            raise ValueError('Task dynamic prefab address has a different original type')
        self.dynamic_prefabs[asset_guid] = None
        result = self.bind_root(row['bundle'], row['path'].removeprefix('Assets/'), 'TaskDynamic_' + asset_guid)
        self.dynamic_prefabs[asset_guid] = dict(asset=row, pointer=result)

    def bind_root(self, bundle, relative, name):
        self.checked_prefab(relative)
        _, _, result, proof = bind_prefab(self, bundle, relative, name, SCOPE,
            prepare_component=self.prepare_component, register_root=True)
        self.bound_prefabs[identity(self.original(proof['root']))] = dict(name=name, pointer=result, hierarchy=proof)
        return result

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        candidates = list(self.original_objects_by_guid.get(source_guid, {}).values())
        if obj is not None:
            candidates.append(obj)
        roots = {}
        for candidate in candidates:
            if candidate.type.name != 'GameObject':
                continue
            current = candidate
            while True:
                transform = current.read(check_read=False).m_Component[0].component.deref().read(check_read=False)
                if not transform.m_Father.path_id:
                    break
                current = transform.m_Father.deref().read(check_read=False).m_GameObject.deref()
            roots[identity(current)] = current
        if roots:
            if len(roots) != 1:
                raise ValueError('One native task prefab file resolves to multiple original roots')
            root, = roots.values()
            native = self.native_path(source_guid, root)
            return self.bind_root(self.recovery.apk.provenance(root)['bundle'],
                native.relative_to(self.native).as_posix(), 'TaskDependency_' + sha(identity(root).encode())[:16])
        if obj is not None and obj.type.name == 'Mesh':
            result = load_mesh(self, source_guid, obj)
            self.script_guids.add(result['guid'])
            return result
        if obj is None:
            queued = [(str(path), token) for path, token, _ in self.queue if token == source_guid]
            redirected = [key for key, value in self.redirects.items() if value.get('guid') == source_guid]
            raise ValueError('Unresolved task dependency: ' + repr(dict(guid=source_guid,
                queued=queued, redirected_from=redirected)))
        result = super().load(source_guid)
        if obj.type.name == 'AnimationClip':
            # These clips include verified root-curve/script serialization
            # repairs. Keep older windows' independent conversions intact.
            result = namespace_loaded(self, result, SCOPE + ':animation')
        # The closure is revisited when another prefab adds dependencies. Its
        # converted pointers are terminal, not original native asset addresses.
        self.script_guids.add(result['guid'])
        return result

    def build(self):
        root = self.bind_root(BUNDLE, 'Prefabs/UI/Task/TaskPanel.prefab', 'TaskPanel')
        runtime_resources = self.bind_runtime_resources()
        index = 0
        while index < len(self.queue):
            _, _, value = self.queue[index]
            if isinstance(value, dict):
                converted = self.replace(value)
                value.clear(); value.update(converted)
            index += 1
        graph_guid = hashlib.md5((SCOPE + ':tip-source-objects').encode()).hexdigest()
        graph = dict(manifest=self.recovery.apk.version, objects=self.tip_source_objects)
        self.queue.append((Path('home-task-tip-source-objects.json'), graph_guid,
            (json.dumps(graph, ensure_ascii=False, indent=2) + '\n').encode('utf8')))
        outputs = write_staged_assets(self.queue, self.work / 'assets')
        closure = verify_staged_asset_references(self.work / 'assets', outputs, self.script_sources)
        for record in self.recovery.proof['prefabs']:
            for name in (record['nativeSource'], record['nativeSource'] + '.meta'):
                self.inputs[name] = sha((ROOT / name).read_bytes())
        self.inputs[self.recovery.proof['component_cache']['path']] = self.recovery.proof['component_cache']['sha256']
        for path in (Path(__file__), ROOT / 'scripts/home_native_prefab.py', ROOT / 'scripts/home_native_assets.py'):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=self.recovery.apk.version, root=root, prefabs=self.bound_prefabs,
            native_recovery=self.recovery.proof, objects=self.proof, inputs=self.inputs,
            outputs=outputs, script_bindings=self.script_sources, audio=self.audio_proof,
            dynamic_prefabs=self.dynamic_prefabs, original_empty_value_restorations=self.empty_values,
            runtime_resources=runtime_resources, reference_closure=closure,
            scope='Complete original TaskPanel hierarchy and referenced prefab/resource closure. Runtime host binding and actual source-navigation acceptance remain required.')
        target = self.work / 'home-task-window-native-source-manifest.json'
        target.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
        print('HOME_TASK_WINDOW_NATIVE_BOUND', len(outputs), 'files;', len(self.bound_prefabs), 'prefabs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    HomeTaskWindowBinding(args.work.resolve()).build()
