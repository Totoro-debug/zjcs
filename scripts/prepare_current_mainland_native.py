"""Recover and convert the fixed-source native mainland selection hierarchy."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, documents
from prepare_current_equipment_detail_native import EquipmentDetailResources, prepare_component
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_window import native_bytes
from prepare_partner_card_native import guid
from home_native_prefab import register_script, restore_original_empty_values
from UnityPy.classes.PPtr import PPtr

NAMES = ('MainlandPanel', 'MapSelectPanelItem', 'WorldMapIsland')


def token(name):
    return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-mainland-native:' + name).hex


class MainlandResources(EquipmentDetailResources):
    def asset_guid(self, source_guid):
        return token(source_guid)

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is not None and obj.type.name == 'Mesh':
            from prepare_unity_map12_matching_meshes import native_mesh, MESH_TEMPLATE
            raw = native_mesh(obj.read_typetree(), preserve_compressed=True)
            asset_guid = token('mesh:' + source_guid)
            relative = Path('Meshes') / (hashlib.sha256((obj.assets_file.name + ':' + str(obj.path_id)).encode()).hexdigest()[:20] + '.asset')
            pointer = dict(fileID=4300000, guid=asset_guid, type=2)
            self.redirects[source_guid] = pointer
            self.script_guids.add(asset_guid)
            self.queue.append((relative, asset_guid, raw))
            for path in (ROOT / 'scripts/prepare_unity_map12_matching_meshes.py', MESH_TEMPLATE):
                self.inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
            self.proof[obj.assets_file.name.lower() + ':' + str(obj.path_id)] = dict(
                source=self.recovery.apk.provenance(obj), type='Mesh',
                original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
                guid=asset_guid, output=relative.as_posix(),
                conversion='All original mesh fields, channels, buffers and external pointers checked by the shared native_mesh converter.')
            return pointer
        return super().load(source_guid)

    def replace(self, value):
        if (isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'}
                and value['class'] in getattr(self, 'mainland_managed_types', ())):
            if value['asm'] not in ('Assembly-CSharp', 'Zjcs.Official.MainlandUI'):
                raise ValueError('Review the original mainland condition assembly')
            return dict(value, ns='Zjcs.Official.MainlandUI', asm='Zjcs.Official.MainlandUI')
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class'] in (
                'TipDotTeamChallengeHasTipConditionNode', 'TipDotTeamChallengeHasSkillTipConditionNode',
                'TipDotMapItemTipCondtionNode', 'TipDotLinkMapItemNode'):
            if value['asm'] not in ('Assembly-CSharp', 'Zjcs.Official.MainlandUI'):
                raise ValueError('Review the original team challenge tip node assembly')
            return dict(value, ns='Zjcs.Official.MainlandUI', asm='Zjcs.Official.MainlandUI')
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class'] == 'TipDotAchievementConditionNode':
            if value['asm'] not in ('Assembly-CSharp', 'Zjcs.Official.ProfessionUI'):
                raise ValueError('Review the original achievement tip node assembly')
            return dict(value, ns='Zjcs.Official.ProfessionUI', asm='Zjcs.Official.ProfessionUI')
        if value == {'class': 'TipDotFunctionTypeHasNewConditionNode', 'ns': '', 'asm': 'Assembly-CSharp'}:
            return dict(value, ns='Zjcs.Official.HomeTipDots', asm='Zjcs.Official.HomeTipDots')
        if value == {'class': 'TipDotFunctionTypeHasNewConditionNode', 'ns': 'Zjcs.Official.HomeTipDots', 'asm': 'Zjcs.Official.HomeTipDots'}:
            return dict(value)
        if value == {'class': 'StateAnimatorConfig', 'ns': '', 'asm': 'Framework'}:
            return {'class': 'StateAnimatorConfig', 'ns': 'Zjcs.Official.PartnersUI', 'asm': 'Zjcs.Official.PartnersUI'}
        if value == {'class': 'StateAnimatorConfig', 'ns': 'Zjcs.Official.PartnersUI', 'asm': 'Zjcs.Official.PartnersUI'}:
            return dict(value)
        if getattr(self, 'scan_managed', False) and isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'}:
            try:
                return super().replace(value)
            except ValueError as error:
                if not str(error).startswith('Map original managed reference type explicitly:'): raise
                key = (value['class'], value['ns'], value['asm'])
                if key not in self.unported_managed:
                    self.unported_managed.add(key)
                    print('UNPORTED_MANAGED', json.dumps(value), flush=True)
                return dict(value)
        return super().replace(value)

    def learn(self, source, native, owner):
        try:
            return super().learn(source, native, owner)
        except ValueError as error:
            if not str(error).startswith('One native GUID maps to two original objects:'):
                raise
            obj = PPtr(**source, assetsfile=owner.assets_file).deref()
            previous = self.objects[native['guid']]
            pairs = set()
            def compare(a, b):
                key = (a.assets_file.name, a.path_id, b.assets_file.name, b.path_id)
                if key in pairs: return
                if a.type != b.type: raise ValueError('Duplicated native GUID has different original types')
                pairs.add(key)
                def walk(left, right):
                    if isinstance(left, dict) and set(left) == {'m_FileID', 'm_PathID'}:
                        if not isinstance(right, dict) or set(right) != set(left):
                            raise ValueError('Duplicated original pointer shape differs')
                        if bool(left['m_PathID']) != bool(right['m_PathID']):
                            raise ValueError('Duplicated original pointer presence differs')
                        if left['m_PathID']:
                            compare(PPtr(**left, assetsfile=a.assets_file).deref(), PPtr(**right, assetsfile=b.assets_file).deref())
                    elif isinstance(left, dict):
                        if not isinstance(right, dict) or left.keys() != right.keys():
                            raise ValueError('Duplicated original asset fields differ')
                        for name in left: walk(left[name], right[name])
                    elif isinstance(left, (tuple, list)):
                        if not isinstance(right, (tuple, list)) or len(left) != len(right):
                            raise ValueError('Duplicated original asset arrays differ')
                        for x, y in zip(left, right): walk(x, y)
                    elif left != right:
                        raise ValueError('Duplicated original asset values differ: ' + repr(left)[:100] + ' / ' + repr(right)[:100])
                walk(self.recovery.fields(a), self.recovery.fields(b))
            print('Verifying duplicated original asset:', obj.type.name, self.recovery.fields(obj).get('m_Name'), flush=True)
            compare(previous, obj)
            if not hasattr(self, 'duplicate_assets'): self.duplicate_assets = []
            self.duplicate_assets.append(dict(native_guid=native['guid'], resolved_object_pairs=sorted(pairs)))
            # Keep the first canonical original; the complete resolved object
            # graph above, including external references, is proven equal.

    def register_scripts(self):
        super().register_scripts()
        base = ROOT / 'unity/Assets/Game/Runtime/Official'
        condition_source = base / 'MainlandUI/MainlandTipConditions.cs'
        self.mainland_managed_types = set(re.findall(r'public (?:sealed |abstract )?class (TipDot\w+)', condition_source.read_text('utf8')))
        for path in (base / 'MainlandUI').glob('*.cs'):
            register_script(self, path.stem, path)
        for name, path in {
            'FancyScrollView.Scroller': 'MainlandUI/Scroller.cs',
            'GMFunction.GmGameobjectVisibilitySwitcherByKeySupport': 'MainlandUI/GmGameobjectVisibilitySwitcherByKeySupport.cs',
            'UnityEngine.UI.Ext.TabGroup': 'WorldUI/WorldTabGroup.cs',
            'PreviewTool': 'ProfessionUI/PreviewTool.cs',
            'TMPro.TMPEffect': 'World/NativeText/TMPEffect.cs',
            'UIBloomSwitch': 'HomeCamera/UIBloomSwitch.cs',
            'BloomIntensityVolumeRefreshTrigger': 'HomeCamera/BloomIntensityVolumeRefreshTrigger.cs',
        }.items():
            register_script(self, name, base / path)
        packages = ROOT / 'unity/Library/PackageCache'
        for name, pattern in {
            'UnityEngine.Rendering.Universal.UniversalAdditionalCameraData': 'com.unity.render-pipelines.universal@*/Runtime/UniversalAdditionalCameraData.cs',
            'UnityEngine.Rendering.Volume': 'com.unity.render-pipelines.core@*/Runtime/Volume/Volume.cs',
            'UnityEngine.Rendering.VolumeProfile': 'com.unity.render-pipelines.core@*/Runtime/Volume/VolumeProfile.cs',
            'UnityEngine.Rendering.Universal.Bloom': 'com.unity.render-pipelines.universal@*/Runtime/Overrides/Bloom.cs',
        }.items():
            candidates = list(packages.glob(pattern))
            if not candidates:
                package, relative = pattern.split('/', 1)
                embedded = ROOT / 'unity/Packages' / package.split('@', 1)[0] / relative
                if embedded.is_file(): candidates = [embedded]
            if len(candidates) != 1:
                raise ValueError('Resolve the actual installed Unity camera component source: ' + name)
            path, = candidates
            register_script(self, name, path)
        # Managed graph nodes are ordinary serializable classes, but their
        # exact shared source and metadata still belong to the binding proof.
        register_script(self, 'TipDotFunctionTypeHasNewConditionNode', base / 'HomeTipDots/TipDotFunctionTypeHasNewConditionNode.cs')
        for path in (base / 'HomeCamera/UIBloomManager.cs', base / 'HomeCamera/UIBloomManager.cs.meta'):
            self.inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']


def stage(work, scan_managed=False):
    work = work_directory(work)
    for path in (ROOT / 'unity/Assets/Game/Runtime/Official/MainlandUI').glob('*.cs'):
        if not Path(str(path) + '.meta').is_file():
            raise ValueError('Bind the mainland runtime script metadata before recovery: ' + str(path))
    recovery = PartnerNativeRecovery()
    apk = recovery.apk
    from current_mainland_selection_data import decode
    selection_data, selection_proof = decode(apk)
    assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    recovered = work / 'current-mainland-native'
    for name in NAMES:
        asset, = [row for row in assets if row['path'].endswith('/' + name + '.prefab')]
        recovery.recover(name, recovered, bundle=asset['bundle'], native_relative=asset['path'].removeprefix('Assets/'))
    scene, = [row for row in assets if row['path'] == 'Assets/Scenes/Main.unity']
    loaded = apk.load(scene['bundle'])
    cameras = [obj for serialized in loaded.files.values() if hasattr(serialized, 'objects')
        for obj in serialized.objects.values() if obj.type.name == 'GameObject' and obj.read().m_Name == 'UICamera']
    original_camera, = cameras
    scene_path = recovery.cache / recovery.export_name / 'ExportedProject/Assets/Scenes/Main.unity'
    scene_documents = documents(scene_path.read_text('utf8'))
    native_camera, = [key for key, row in scene_documents.items() if row.get('GameObject', {}).get('m_Name') == 'UICamera']
    recovery.recover('MainlandUICamera', recovered, bundle=scene['bundle'], native_relative='Scenes/Main.unity',
        source_root=original_camera, native_root_id=native_camera)
    recovery.finalize()
    roots = tuple(recovery.outputs)
    binding = MainlandResources(work, recovery=recovery, allow_checkpoint=True)
    binding.scan_managed = scan_managed
    binding.unported_managed = set()
    missing = sorted({'.'.join(filter(None, (row['namespace'], row['type'])))
        for _, _, data, _ in roots for row in data['scripts']} - binding.scripts.keys())
    if missing:
        raise ValueError('Port original mainland components: ' + ', '.join(missing))
    for source, _, data, record in roots:
        source_guid = guid(Path(str(source) + '.meta'))
        pointer = dict(fileID=data['root'], guid=token(record['name']), type=3)
        binding.redirects[source_guid] = pointer
        binding.script_guids.add(pointer['guid'])
    font = ROOT / 'unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    font_guid = guid(Path(str(font) + '.meta'))
    font_data, = [r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
    binding.script_guids.add(font_guid)
    for path in (font, Path(str(font) + '.meta')):
        binding.inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
    converted = {}
    for _, _, data, record in roots:
        docs = data['documents']
        text_materials = {docs[row['nativeFileID']]['MonoBehaviour']['m_sharedMaterial'].get('guid')
            for row in data['scripts'] if row['type'] == 'TextMeshProUGUI'}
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
        for row in data['scripts']:
            fields = docs[row['nativeFileID']]['MonoBehaviour']
            restore_original_empty_values(recovery.fields(binding.original(row['original'])), fields)
            fields['m_Script'] = binding.scripts['.'.join(filter(None, (row['namespace'], row['type'])))]
            prepare_component(binding, row, fields)
        converted[record['name']] = binding.replace(docs)
    binding.bind_dynamic_sprite(selection_data['FoodAssetGuid'])
    cursor = 0
    while cursor < len(binding.queue):
        item = binding.queue[cursor][2]; cursor += 1
        if isinstance(item, dict): binding.replace(item)
    if scan_managed:
        raise ValueError('Managed-reference scan finished; no assets may be emitted from scan mode: ' + repr(sorted(binding.unported_managed)))
    # Shared conversion helpers scope some dependent GUIDs to their original
    # owning module. Give every newly emitted mainland asset its own identity.
    for relative, (asset_guid, raw) in binding.audio_outputs.items():
        if asset_guid not in {item[1] for item in binding.queue}:
            binding.queue.append((relative, asset_guid, raw))
    remap = {asset_guid: token('dependency:' + asset_guid) for _, asset_guid, _ in binding.queue}
    def scoped(raw):
        for before, after in remap.items():
            raw = raw.replace(('guid: ' + before).encode(), ('guid: ' + after).encode())
        return raw
    folder = work / 'current-mainland'
    outputs = []
    def write(path, raw):
        staged = folder / 'staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True); staged.write_bytes(raw)
        target = ROOT / path
        outputs.append(dict(path=path, staged=identity(staged), previous=identity(target) if target.is_file() else None))
    def text_asset(path, data, name):
        write(path, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
        write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + token(name) + '\nTextScriptImporter:\n  externalObjects: {}\n').encode())
    for name, docs in converted.items():
        path = 'unity/Assets/Game/Resources/Mainland/UI/' + name + '.prefab'
        write(path, scoped(native_bytes(binding.replace(docs))))
        write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + token(name) + '\nPrefabImporter:\n  externalObjects: {}\n').encode())
    catalog_script = ROOT / 'unity/Assets/Game/Runtime/Official/MainlandUI/MainlandNativeAssets.cs'
    catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(catalog_script) + '.meta')), type=3),
        m_Name='Original mainland native bindings', m_EditorClassIdentifier='', Manifest=apk.version,
        MainlandPanel=dict(fileID=next(data['root'] for _, _, data, record in roots if record['name'] == 'MainlandPanel'), guid=token('MainlandPanel'), type=3),
        UICamera=dict(fileID=next(data['root'] for _, _, data, record in roots if record['name'] == 'MainlandUICamera'), guid=token('MainlandUICamera'), type=3),
        Prefabs=[dict(AssetGuid=next(row['guid'] for row in assets if row['path'].endswith('/' + record['name'] + '.prefab')),
            Prefab=dict(fileID=data['root'], guid=token(record['name']), type=3)) for _, _, data, record in roots if record['name'] in NAMES])
    tip_graphs = [dict(fileID=file_id, guid=remap[asset_guid], type=2)
        for _, asset_guid, item in binding.queue if isinstance(item, dict)
        for file_id, document in item.items()
        if isinstance(document, dict) and isinstance(document.get('MonoBehaviour'), dict)
        and 'nodes' in document['MonoBehaviour'] and 'Type' in document['MonoBehaviour'] and 'Scope' in document['MonoBehaviour']]
    path = 'unity/Assets/Game/Resources/Mainland/MainlandNativeAssets.asset'
    write(path, native_bytes({11400000: dict(MonoBehaviour=catalog)}))
    write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + token('catalog') + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    tip_script = ROOT / 'unity/Assets/Game/Runtime/Offline/MainlandUI/OfflineMainlandTipAssets.cs'
    for consumed in (tip_script, Path(str(tip_script) + '.meta')):
        binding.inputs[consumed.relative_to(ROOT).as_posix()] = identity(consumed)['sha256']
    tip_catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(tip_script) + '.meta')), type=3),
        m_Name='Original mainland tip graphs', m_EditorClassIdentifier='', Manifest=apk.version, Graphs=tip_graphs)
    path = 'unity/Assets/Game/Resources/Mainland/TipDots.asset'
    write(path, native_bytes({11400000: dict(MonoBehaviour=tip_catalog)}))
    write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + token('tip-graphs') + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    image_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
    dynamic = getattr(binding, 'dynamic_sprites_by_guid', {})
    image_catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(image_script) + '.meta')), type=3),
        m_Name='Original mainland dynamic sprites', m_EditorClassIdentifier='',
        Entries=[dict(Path=row['manifest_asset']['path'], AssetGuid=key, Asset=row['pointer']) for key, row in dynamic.items()])
    path = 'unity/Assets/Game/Resources/Mainland/Images.asset'
    write(path, scoped(native_bytes({11400000: dict(MonoBehaviour=image_catalog)})))
    write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + token('images') + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    for relative, asset_guid, item in binding.queue:
        path = 'unity/Assets/Official/Mainland/Native/' + relative.as_posix()
        write(path, scoped(native_bytes(binding.replace(item)) if isinstance(item, dict) else item))
        importer = {'.prefab': 'PrefabImporter', '.shader': 'ShaderImporter', '.wav': 'AudioImporter', '.ttf': 'TrueTypeFontImporter'}.get(relative.suffix, 'NativeFormatImporter')
        settings = '' if importer != 'AudioImporter' else ('  serializedVersion: 7\n  defaultSettings:\n'
            '    loadType: 0\n    sampleRateSetting: 0\n    compressionFormat: 0\n    quality: 1\n'
            '  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n')
        write(path + '.meta', ('fileFormatVersion: 2\nguid: ' + remap[asset_guid] + '\n' + importer + ':\n  externalObjects: {}\n' + settings).encode())
    text_asset('unity/Assets/Game/Resources/Mainland/selection-data.json', selection_data, 'selection-data')
    from prepare_map16_story_source import decode_localization
    keys = {'Mainland_' + str(data['documents'][row['nativeFileID']]['MonoBehaviour']['<MapClassId>k__BackingField'])
        for _, _, data, _ in roots for row in data['scripts'] if row['type'] == 'MapSelectPanelItem'}
    keys.update(('MainlandPanel.MapUnLockLimit', 'ui_no_lock_text', 'DateTimeFormat_mmss'))
    for docs in list(converted.values()) + [item for _, _, item in binding.queue if isinstance(item, dict)]:
        keys.update(fields['myKey'] for row in docs.values() if isinstance(row, dict) and (fields := row.get('MonoBehaviour', {})).get('myKey'))
    literal_keys = {key for key in keys if not re.sub(r'<[^>]+>|\{\d+\}', '', key).strip('+-0123456789.,%[](): /')}
    texts, language = decode_localization(apk, keys, keys - literal_keys)
    texts.update({key: key for key in literal_keys - texts.keys()})
    text_asset('unity/Assets/Game/Resources/Mainland/texts.json', dict(texts=[dict(key=k, text=v) for k, v in texts.items()]), 'texts')
    code = apk.source.prepared_path / 'official-code'
    original_paths = []
    for path in (ROOT / 'unity/Assets/Game/Runtime/Official/MainlandUI').glob('*.cs'):
        for family in ('client-source', 'framework-source/FancyScrollView', 'launch-source'):
            original = code / family / path.name
            if original.is_file(): original_paths.append(original); break
    original_paths.extend(code / 'common-source/Common' / (name + '.cs') for name in ('BattlePlanType', 'TeamChallengeSeasonStatus', 'FunctionType', 'LanguageUtils'))
    original_paths.extend(code / 'client-source' / (name + '.cs') for name in binding.mainland_managed_types)
    original_paths.extend(code / 'client-source' / (name + '.cs') for name in ('MapGalaxyNodeInstanceInfo', 'AloneMapEntryIdNodeInstanceInfo', 'AstologicalDestinyNodeInstanceInfo'))
    original_paths.extend([code / 'client-source/UIBloomSwitch.cs', code / 'client-source/UIBloomManager.cs',
        code / 'client-source/UIUtils.cs'])
    original_sources = apk.source.verify_code_files(original_paths)
    original_sources.update(selection_proof['original_sources'])
    for path in (Path(__file__).resolve(), ROOT / 'scripts/current_mainland_selection_data.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
    proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
        generator=identity(Path(__file__).resolve()), prefabs=recovery.proof,
        original_sources=original_sources, selection=selection_proof, language=language,
        inputs=binding.inputs, runtime_scripts=binding.script_sources, dependencies=binding.proof,
        dynamic_sprites=getattr(binding, 'dynamic_sprites_by_guid', {}), dependency_guid_remap=remap,
        duplicated_original_graphs=getattr(binding, 'duplicate_assets', []), outputs=outputs)
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged official mainland:', len(converted), 'prefabs,', len(binding.queue), 'dependencies', flush=True)


def install(work):
    work = work_directory(work)
    proof = json.loads((work / 'current-mainland/source-manifest.json').read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version or proof['generator'] != identity(Path(__file__).resolve()):
        raise ValueError('Review changed mainland generator/source before installing')
    for path, expected in {**proof['inputs'], **proof['original_sources']}.items():
        if identity(ROOT / path)['sha256'] != expected:
            raise ValueError('Review changed original mainland input: ' + path)
    for row in proof['runtime_scripts'].values():
        for suffix, key in (('', 'sha256'), ('.meta', 'meta_sha256')):
            if identity(ROOT / (row['path'] + suffix))['sha256'] != row[key]:
                raise ValueError('Review changed mainland runtime binding: ' + row['path'])
    plan = []
    for row in proof['outputs']:
        staged, target = ROOT / row['staged']['path'], ROOT / row['path']
        if identity(staged) != row['staged']:
            raise ValueError('Mainland staging changed: ' + row['path'])
        if target.is_file() and target.read_bytes() != staged.read_bytes() and identity(target) != row['previous']:
            raise ValueError('Preserve changed mainland output: ' + row['path'])
        plan.append((staged, target))
    for staged, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or staged.read_bytes() != target.read_bytes(): target.write_bytes(staged.read_bytes())
        for parent in target.parents:
            if parent == ROOT / 'unity/Assets': break
            if parent.is_relative_to(ROOT / 'unity/Assets') and not Path(str(parent) + '.meta').is_file():
                Path(str(parent) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + token('folder:' + parent.relative_to(ROOT).as_posix())
                    + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
    proof['installed_outputs'] = [identity(target) for _, target in plan]
    receipt = ROOT / 'assets/reference/mainland-ui/native-selection-source-manifest.json'
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed native mainland selection for runtime validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--scan-managed', action='store_true')
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    if args.install and args.scan_managed: parser.error('Scan output cannot be installed')
    install(args.workspace) if args.install else stage(args.workspace, args.scan_managed)
