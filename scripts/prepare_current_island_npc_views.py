"""Recover the current original first-battle NPC root and complete native view."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from UnityPy.classes.PPtr import PPtr

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from native_spine_assets import guid, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_partner_native import documents, identity
from prepare_current_island_npc_playables import IslandNpcPlayableBinding

DEST = ROOT / 'unity/Assets/Official/World/Map/10/NativeNpcViewsCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-npc-views-source-manifest.json'

MONO = {
    'MyEntity': 'EntityLifecycle', 'MyGridTransform': 'EntityLifecycle', 'MyTransform': 'EntityLifecycle',
    'MyEntityLock': 'EntityMapViews', 'MyWorldNpc': 'EntityMapViews', 'MyEntityExtraData': 'EntityMapViews',
    'MyEntityFoucsController': 'EntityMapViews', 'MyWorldStage': 'LegacyWorldStages',
    'MyStageBehTouch': 'EntityClientComponents', 'MyVisibilityGrid': 'EntityRootVisibility',
    'WorldStageInput': 'EntityWorldInput', 'MyWorldEntityLevel': 'EntityClientComponents',
    'MyEntityPlayerInteraction': 'EntityWorldInput', 'MyEntitySource': 'EntityClientComponents',
    'AttachAgent': 'StoryAttachment', 'MoveAgent': 'EntityClientComponents', 'MapEntityTag': 'EntityClientComponents',
    'AnimationController': 'StoryAnimation', 'MyMapDisplay': 'MapDisplays', 'ECViewDriver': 'EntityViews',
    'BubbleTipUI': 'EntityBubbleTips', 'TMP_TypeWriterEffect': 'StoryBubbles',
    'MapEntityTipDotNodeLinker': 'EntityTipDotViews',
    'SpineAnimationSplitBinarySO': 'ProfessionUI',
}
MANAGED = {
    'ECTipdotLinkerView': ('EntityTipDotViews', None),
    'ECTransformView': ('EntityTransformViews', None), 'ECGridTransformView': ('EntityTransformViews', None),
    'ECAttachAgentView': ('EntityTransformViews', None), 'ECAnimatorView': ('EntityTransformViews', None),
    'ECTransformLockerView': ('EntityMapViews', None), 'ECSpineShallowEffectStaticView': ('EntityMapViews', None),
    'ECEntityOverrideGroundTypeByVisibility': ('EntityMapViews', None),
    'ECWorldStageView': ('EntityWorldStages', None), 'ECPlayableWorldStageHandler': ('EntityWorldStages', None),
    'ECWorldStageCfgConditionProvider': ('EntityStoryOperations', None),
    'ECWorldStageInteractionOperationOnlyStory': ('EntityStoryOperations', None),
    'ECClientVisibilityView': ('World.Map13EntityVisibilityViews', None),
    'ECPlayableSupporterView': ('EntityViewPlayables', None),
    'StateGameObjectConfig': ('WorldUI', 'WorldStateGameObjectConfig'),
}


class IslandNpcRecovery(PartnerNativeRecovery):
    def __init__(self, **kwargs):
        super().__init__(**kwargs); self.prefab_bindings = {}

    def recover(self, *args, **kwargs):
        super().recover(*args, **kwargs)
        _, _, panel, record = self.outputs[-1]
        resolved = {}
        def replace(value):
            if isinstance(value, dict):
                if set(value) == {'originalCAB', 'originalPathID'}:
                    key = value['originalCAB'].lower() + ':' + str(value['originalPathID'])
                    if key in self.prefab_bindings:
                        resolved[key] = self.prefab_bindings[key]; return dict(resolved[key])
                return {key: replace(item) for key, item in value.items()}
            if isinstance(value, list): return [replace(item) for item in value]
            return value
        panel['documents'] = replace(panel['documents'])
        for key, pointer in resolved.items():
            panel['unresolved'].pop(key); panel['external'][key] = pointer
        record['unresolved'] = len(panel['unresolved'])


class IslandNpcViewBinding(IslandNpcPlayableBinding):
    def load(self, source_guid):
        if source_guid not in self.redirects:
            obj = self.objects.get(source_guid)
            if obj is not None and identity(obj) == getattr(self, 'packed_source', None):
                result = dict(fileID=4900000, guid=guid(Path(str(self.packed_path) + '.meta')), type=3)
                self.redirects[source_guid] = result; self.script_guids.add(result['guid'])
                self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                    reused_packed=self.packed_path.relative_to(ROOT).as_posix(), payload_sha256=sha(self.packed_path.read_bytes()), guid=result['guid'])
                return result
            if obj is None:
                print('Unknown original NPC dependency', source_guid, 'native', str(self.assets.get(source_guid)),
                    'owners', [str(path) for path, _, data in self.queue if source_guid in str(data)], flush=True)
            if obj is not None and obj.type.name == 'AnimatorController':
                from home_native_prefab import load_controller
                result = load_controller(self, source_guid, obj)
                self.script_guids.add(result['guid'])
                return result
        return super().load(source_guid)

    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, folder in MONO.items(): register_script(self, name, official / folder / (name + '.cs'))
        register_script(self, 'Spine.Unity.BoneFollower', ROOT / 'unity/Assets/Spine/Runtime/spine-unity/Components/Following/BoneFollower.cs')
        register_script(self, 'MaintainGlobalScale', official / 'World/Map13MiniMapWindows/MaintainGlobalScale.cs')
        register_script(self, 'Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding',
            ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14EntityLifecycle/NativeMyEntityBinding.cs')
        self.managed_types = {}
        for name, (folder, renamed) in MANAGED.items():
            target_name = renamed or name
            candidates = list((official / folder.replace('.', '/')).glob(target_name + '.cs'))
            if name == 'StateGameObjectConfig': candidates = [official / 'WorldUI/WorldStateSwitcher.cs']
            path, = candidates
            assembly, = path.parent.glob('*.asmdef')
            definition = json.loads(assembly.read_bytes())
            namespace = 'Zjcs.Official.' + folder
            self.managed_types[name] = dict(target=dict(**{'class': target_name}, ns=namespace, asm=definition['name']), source=path)
            for file in (path, assembly): self.inputs[file.relative_to(ROOT).as_posix()] = sha(file.read_bytes())
        self.managed_bindings = []

    def replace(self, value):
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class']:
            if any(value == item['target'] for item in self.managed_types.values()):
                return dict(value)
            if value['asm'] not in ('Assembly-CSharp', 'Framework') or value['ns']:
                raise ValueError('Review original NPC managed-reference namespace: ' + repr(value))
            binding = self.managed_types[value['class']]
            record = dict(original=dict(value), target=dict(binding['target']), source=binding['source'].relative_to(ROOT).as_posix())
            if record not in self.managed_bindings: self.managed_bindings.append(record)
            return dict(binding['target'])
        return super().replace(value)


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_mapworld_worldnpc_commonnpc.bundle')
    binding = IslandNpcViewBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    stories = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
    actor_class = json.loads(stories.read_bytes())['graphs']['FirstBattle']['nodes']['59']['EntityClassId']
    if actor_class != 8402: raise ValueError('Review changed original first-battle actor')
    index = apk.asset('config_ec', '/index.g.txt'); directories = json.loads(index.read().m_Script)
    directory, = [directory for directory, classes in directories.items() if actor_class in classes]
    root_path = 'Assets/Prefabs/EcEntity/' + directory + '/' + str(actor_class) + '.prefab'
    rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    root_row, = [row for row in rows if row['path'] == root_path]
    # Resolve the actual current display table rather than an asset with a matching name.
    from official_tables import Constructors
    import re
    constructors = Constructors(apk.source.prepared_path / 'official-code')
    mapping = {m[2]: m[1] for m in re.finditer(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    table = apk.asset('config_luban_map', '/Map/entity_map_display.g.bytes')
    raw = table.read().m_Script.encode('utf8', 'surrogateescape')
    displays = constructors.table(raw, mapping['Map/entity_map_display'])
    selector, = [row for row in displays if row['EntityClassId'] == actor_class and row['GroupId'] in (0, 10) and row['MapClassId'] in (0, 10)]
    display_path = 'Assets/Prefabs/' + selector['DisplayPath'] + '.prefab'
    display_row, = [row for row in rows if row['path'] == display_path]
    display_root = apk.asset(display_row['bundle'], '/' + Path(display_path).name)
    native_path = display_path.removeprefix('Assets/')
    native_docs = documents((recovery.native / native_path).read_text('utf8'))
    native_root, = [key for key, doc in native_docs.items() if doc.get('GameObject', {}).get('m_Name') == display_root.read().m_Name]
    recovery.recover(display_root.read().m_Name, work / 'recovered', bundle=display_row['bundle'],
        native_relative=native_path, source_root=display_root, native_root_id=native_root)
    preflight = recovery.outputs.pop()[2]; pending = dict(preflight['unresolved']); recovery.proof['prefabs'].pop()
    mecanim_row, = [item for item in preflight['scripts'] if item['type'] == 'SkeletonMecanim']
    mecanim = binding.original(mecanim_row['original'])
    skeleton = PPtr(**recovery.fields(mecanim)['skeletonDataAsset'], assetsfile=mecanim.assets_file).deref()
    binary = PPtr(**recovery.fields(skeleton)['skeletonJSON'], assetsfile=skeleton.assets_file).deref()
    packed_proof_path = ROOT / 'assets/reference/battle-animation/npc-mecanim-source-manifest.json'
    packed_proof = json.loads(packed_proof_path.read_bytes())
    original_sources = {key.lower(): value for key, value in packed_proof['sources'].items()}
    if packed_proof['manifest'] != apk.version or original_sources[identity(binary)]['sha256'] != sha(binary.get_raw_data()):
        raise ValueError('The formal NPC and current story NPC skeleton identities differ')
    binding.packed_source = identity(binary)
    binding.packed_path = ROOT / 'unity/Assets/Official/Combat/NpcMecanim/Resources/Combat/NpcMecanim/8402.skel.bytes'
    for path in (binding.packed_path, Path(str(binding.packed_path) + '.meta')):
        expected, = [item for item in packed_proof['outputs'] if item['path'] == path.relative_to(ROOT).as_posix()]
        if sha(path.read_bytes()) != expected['sha256']: raise ValueError('Formal NPC timeline payload differs')
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    binding.inputs[packed_proof_path.relative_to(ROOT).as_posix()] = sha(packed_proof_path.read_bytes())
    dependencies = []
    for key, item in pending.items():
        if item['type'] != 'GameObject': raise ValueError('Recover additional original NPC reference: ' + repr(item))
        matches = []
        for row in rows:
            if row['path'].endswith('/' + item['name'] + '.prefab'):
                obj = apk.asset(row['bundle'], '/' + item['name'] + '.prefab')
                if identity(obj) == key: matches.append(row)
        row, = matches
        dependencies.append((item['name'], row))
    selected = []
    for kind, row in (*dependencies, ('root', root_row), ('view', display_row)):
        try:
            result = binding.bind_prefab(row)
        except ValueError:
            if recovery.outputs:
                pending = recovery.outputs[-1][2]['unresolved']
                print('Original controllers:', sorted({s['type'] for s in recovery.outputs[-1][2]['scripts']}), flush=True)
                (work / 'island-npc-view-unresolved.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
                print('Unresolved current native NPC references:', json.dumps(pending, ensure_ascii=False), flush=True)
            raise
        i, = [i for i, (_, token, _) in enumerate(binding.queue) if token == result['pointer']['guid']]
        _, token, data = binding.queue[i]
        if kind == 'root':
            source, = [file_id for file_id, document in data.items()
                if document.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyEntity']]
            bridge_id = max(map(int, data)) + 1
            native = data[source]['MonoBehaviour']
            fields = {key: native[key] for key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier')}
            fields.update(m_Script=binding.scripts['Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding'], owner=dict(fileID=source))
            data[bridge_id] = dict(MonoBehaviour=fields)
            data[native['m_GameObject']['fileID']]['GameObject']['m_Component'].append(dict(component=dict(fileID=bridge_id)))
            display, = [document['MonoBehaviour'] for document in data.values()
                if document.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyMapDisplay']]
            if display['mMyEntity'] != dict(fileID=source): raise ValueError('Original NPC map-display owner identity differs')
            display['mMyEntity'] = dict(fileID=bridge_id)
            result['lifecycle_bridge'] = dict(source=source, adapter=bridge_id,
                rewritten_fields=['MyMapDisplay.mMyEntity'])
        relative = Path('Resources/Map10/Native/Npcs') / (str(actor_class) + '-' + kind + '.prefab')
        binding.queue[i] = relative, token, data
        result.update(kind=kind, resource=relative.with_suffix('').relative_to('Resources').as_posix())
        selected.append(result)
        recovery.prefab_bindings[result['original']] = result['pointer']
        print('Bound complete current NPC', kind, len(result['objects']), 'objects', flush=True)
    binding.resolve_all()
    catalog = appearance_catalog(binding, rows, [item for item in selected if item['kind'] == 'view'], preflight)
    # Keep this original closure separate from historical native exports.
    remap = {token: hashlib.md5(('zjcs:island-npc-view:' + apk.version + ':' + token).encode()).hexdigest()
        for _, token, _ in binding.queue}
    def rewrite(value):
        if isinstance(value, dict):
            return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str) else rewrite(item) for key, item in value.items()}
        if isinstance(value, list): return [rewrite(item) for item in value]
        return value
    binding.queue = [(path, remap[token], rewrite(data)) for path, token, data in binding.queue]
    selected, binding.proof, catalog = rewrite(selected), rewrite(binding.proof), rewrite(catalog)
    area_table = apk.asset('config_luban_map', '/Map/map_area.g.bytes')
    area_raw = area_table.read().m_Script.encode('utf8', 'surrogateescape')
    binding.queue.append((Path('Resources/Map10/Native/Npcs/map_area.g.bytes'),
        hashlib.md5(b'zjcs:island-native-npc-map-area').hexdigest(), area_raw))
    binding.queue.append((Path('Resources/Map10/Native/Npcs/index.g.txt'),
        hashlib.md5(b'zjcs:island-native-npc-entity-index').hexdigest(), index.read().m_Script.encode('utf8', 'surrogateescape')))
    registry = dict(Manifest=apk.version, DisplaySelectors=[selector], IndexResource='Map10/Native/Npcs/index.g',
        AreaTable=dict(Resource='Map10/Native/Npcs/map_area.g', OriginalPath='Config/Luban/Map/map_area.g.bytes', Sha256=sha(area_raw)),
        Entries=[dict(ClassId=actor_class,
        Kind=item['kind'], OriginalPath=item['asset']['path'], OriginalGuid=item['asset']['guid'], Resource=item['resource'])
        for item in selected])
    binding.queue.append((Path('Resources/Map10/Native/Npcs/registry.json'),
        hashlib.md5(b'zjcs:island-native-npc-registry').hexdigest(), (json.dumps(registry, indent=2) + '\n').encode()))
    staged = work / 'island-npc-view-assets'; outputs = write_staged_assets(binding.queue, staged)
    check = work / 'island-npc-view-reference-closure'
    check.mkdir(exist_ok=True); combined = dict(outputs)
    for relative in outputs:
        target = check / relative; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged / relative, target)
    for source in (binding.packed_path, Path(str(binding.packed_path) + '.meta')):
        relative = 'SharedFormalNpc/' + source.name
        target = check / relative; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target); combined[relative] = sha(source.read_bytes())
    references = verify_staged_asset_references(check, combined, binding.script_sources)
    binding.inputs[stories.relative_to(ROOT).as_posix()] = sha(stories.read_bytes())
    for p in (Path(__file__), *(ROOT / 'scripts' / name for name in (
            'native_spine_assets.py', 'home_native_prefab.py', 'partner_gift_animator_binding.py',
            'prepare_current_island_npc_playables.py', 'prepare_home_npc_playables.py', 'home_native_assets.py'))):
        binding.inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
    proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
        selections=selected, managed_bindings=binding.managed_bindings, resources=binding.proof, catalog=catalog,
        recovery=recovery.proof, references=references, staged_outputs=outputs,
        index=dict(source=apk.provenance(index), object_sha256=sha(index.get_raw_data())),
        area_table=dict(source=apk.provenance(area_table), payload_sha256=sha(area_raw)),
        display=dict(source=apk.provenance(table), bytes_sha256=sha(raw), selector=selector),
        scope='Complete current first-battle NPC root/view hierarchies, original serialized fields and dependencies. '
              'Map service injection, original container/loading lifecycle and formal story/playthrough validation remain required.')
    (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    apk.close(); print('Staged original native NPC closure:', len(outputs), 'files', flush=True)


def appearance_catalog(binding, rows, selected, preflight, *,
        catalog_name='IslandNpcAppearanceCatalog', resource_folder='Map10/Native/NpcTextures',
        seed='zjcs:island-npc-appearance-catalog'):
    from home_native_prefab import register_script
    apk, recovery = binding.recovery.apk, binding.recovery
    def original(row, kind):
        obj, = [ptr.deref() for path, ptr in apk.container(row['bundle']) if path == row['path'] and ptr.deref().type.name == kind]
        return obj
    config_row, = [row for row in rows if row['path'].endswith('/AppearanceConfig.asset')]
    config_obj = original(config_row, 'MonoBehaviour'); config = binding.original_asset(config_obj)
    renderer_row, = [row for row in preflight['scripts'] if row['type'] == 'AppearanceRendererLite']
    resolution = {1: 'Low', 2: 'High'}[recovery.fields(binding.original(renderer_row['original']))['LevelOfResolution']]
    skeleton_path, = [value['native_path'] for value in binding.proof.values()
        if (value.get('native_path') or '').endswith('_SkeletonData.asset')]
    relative = Path(skeleton_path).relative_to(recovery.native.relative_to(ROOT)).as_posix()
    loader_path = 'Assets/' + relative.removesuffix('_SkeletonData.asset') + '_TextureLoader_' + resolution + '.asset'
    loader_row, = [row for row in rows if row['path'] == loader_path]
    loader_obj = original(loader_row, 'MonoBehaviour')
    loader_guid = guid(Path(str(recovery.native / loader_path.removeprefix('Assets/')) + '.meta'))
    binding.objects[loader_guid] = loader_obj; loader = binding.load(loader_guid)
    binding.resolve_all(); fields = recovery.fields(loader_obj)
    atlas = PPtr(**fields['atlasAsset'], assetsfile=loader_obj.assets_file).deref()
    atlas_guid = binding.proof[identity(atlas)]['guid']
    requested = {item['AssetReference']['mAssetGuid'] for mapping in fields['placeholderMap']
        for item in (mapping['targetTextureReference'], mapping['dyeTextureReference'])
        if item.get('AssetReference') and item['AssetReference'].get('mAssetGuid')}
    textures = []
    for source_guid in sorted(requested):
        row, = [row for row in rows if row['guid'] == source_guid]
        obj = original(row, 'Texture2D'); binding.objects[source_guid] = obj; pointer = binding.load(source_guid)
        index, = [index for index, (_, token, _) in enumerate(binding.queue) if token == pointer['guid']]
        old, token, data = binding.queue[index]
        target = Path('Resources') / resource_folder / old.name; binding.queue[index] = target, token, data
        binding.proof[identity(obj)]['output'] = target.as_posix()
        textures.append(dict(Guid=source_guid, Resource=resource_folder + '/' + target.stem))
    binding.resolve_all(); binding.bind_renderer_names(selected, config_obj)
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineAppearanceCatalog.cs'
    register_script(binding, 'Zjcs.Offline.NativeSpine.NativeSpineAppearanceCatalog', script)
    token = hashlib.md5(seed.encode()).hexdigest()
    fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=binding.scripts['Zjcs.Offline.NativeSpine.NativeSpineAppearanceCatalog'],
        m_Name=catalog_name, m_EditorClassIdentifier='', Config=config,
        Assets=[dict(Path=loader_path, Asset=loader)], Textures=textures, Atlases=[dict(fileID=11400000, guid=atlas_guid, type=2)])
    binding.queue.append((Path(catalog_name + '.asset'), token, {11400000: dict(MonoBehaviour=fields)}))
    return dict(fileID=11400000, guid=token, type=2)


def install(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    proof = json.loads((work / RECEIPT.name).read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version: raise ValueError('Selected NPC source changed')
    for path, digest in proof['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest: raise ValueError('Native NPC binding input changed: ' + path)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    proof['outputs'] = install_staged_assets(work, work / 'island-npc-view-assets', proof.pop('staged_outputs'),
        DEST, 'island-native-npc-views', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True); parser.add_argument('--install', action='store_true')
    args = parser.parse_args(); (install if args.install else prepare)(args.workspace)
