"""Bind the original Home NPC prefab to shared native Spine services."""
import argparse
import hashlib
import json
from pathlib import Path

from UnityPy.classes.PPtr import PPtr
from home_native_assets import install_staged_assets, write_staged_assets
from home_native_prefab import load_controller
from native_spine_assets import NativeSpineBinding, guid, script_id, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, identity

DEST = ROOT / 'unity/Assets/Official/Home/NpcModels'
RECEIPT = ROOT / 'assets/reference/home-npc-models-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime'


class HomeNpcBinding(NativeSpineBinding):
    def register_scripts(self):
        super().register_scripts()
        paths = {
            'HomeNpcModel': RUNTIME / 'Official/HomeFurniture/HomeNpcModel.cs',
            'AttachAgent': RUNTIME / 'Official/StoryAttachment/AttachAgent.cs',
            'AnimationController': RUNTIME / 'Official/StoryAnimation/AnimationController.cs',
            'MaintainGlobalScale': RUNTIME / 'Official/WorldUI/WorldMaintainGlobalScale.cs',
            'SpineAnimationSplitBinarySO': RUNTIME / 'Official/ProfessionUI/SpineAnimationSplitBinarySO.cs',
        }
        for name, path in paths.items():
            pointer = dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3)
            self.scripts[name] = pointer
            self.class_ids[script_id('', name)] = pointer
            self.script_guids.add(pointer['guid'])
            self.script_sources[name] = dict(path=path.relative_to(ROOT).as_posix(), pointer=pointer,
                sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects[source_guid]
        if identity(obj) == self.packed_source:
            # Reuse the complete formal NPC timeline payload, keeping this
            # prefab's original native atlas, materials and appearance loader.
            pointer = dict(fileID=4900000, guid=guid(Path(str(self.packed_path) + '.meta')), type=3)
            self.redirects[source_guid] = pointer
            self.script_guids.add(pointer['guid'])
            self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj),
                original_sha256=sha(obj.get_raw_data()), reused_packed=self.packed_path.relative_to(ROOT).as_posix(),
                payload_sha256=sha(self.packed_path.read_bytes()), guid=pointer['guid'])
            return pointer
        if obj.type.name == 'AnimatorController':
            result = load_controller(self, source_guid, obj)
            self.script_guids.add(result['guid'])
            return result
        return super().load(source_guid)


def prepare(work):
    work = work.resolve()
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_prefabs_appearance_npc_8402.bundle')
    binding = HomeNpcBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    manifest = apk.source.manifest_bytes('DefaultPackage', apk.archive)
    records = read_asset_manifest(manifest)
    row, = [row for row in records if row['path'] == 'Assets/Prefabs/Appearance/Npc/8402/HomeNpcModel_8402.prefab']
    objects = apk.objects(row['bundle'])
    source_path = ROOT / 'unity/Assets/Official/Home/Source/HomeNpcModel_8402-source.json'
    source = json.loads(source_path.read_bytes())
    components = {component['type']: component for node in source['nodes'] for component in node['components']}
    binding.inputs[source_path.relative_to(ROOT).as_posix()] = sha(source_path.read_bytes())
    mecanim, = [obj for obj in objects if obj.type.name == 'MonoBehaviour'
        and str(obj.path_id) == components['Spine.Unity.SkeletonMecanim']['source']['path_id']]
    data = PPtr(**recovery.fields(mecanim)['skeletonDataAsset'], assetsfile=mecanim.assets_file).deref()
    binary = PPtr(**recovery.fields(data)['skeletonJSON'], assetsfile=data.assets_file).deref()
    native_proof = ROOT / 'assets/reference/battle-animation/npc-mecanim-source-manifest.json'
    prior = json.loads(native_proof.read_bytes())
    prior_sources = {key.lower(): value for key, value in prior['sources'].items()}
    if prior['manifest'] != apk.version or prior_sources[identity(binary)]['sha256'] != sha(binary.get_raw_data()):
        raise ValueError('Home and formal NPC skeleton input identities differ')
    binding.packed_source = identity(binary)
    binding.packed_path = ROOT / 'unity/Assets/Official/Combat/NpcMecanim/Resources/Combat/NpcMecanim/8402.skel.bytes'
    for path in (binding.packed_path, Path(str(binding.packed_path) + '.meta')):
        output, = [value for value in prior['outputs'] if value['path'] == path.relative_to(ROOT).as_posix()]
        if output['sha256'] != sha(path.read_bytes()):
            raise ValueError('The shared complete NPC timeline payload differs')
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    combine, = [obj for obj in objects if obj.type.name == 'MonoBehaviour'
        and str(obj.path_id) == components['AppearanceCombineSkin']['source']['path_id']]
    fighter_path = ROOT / 'unity/Assets/Official/Combat/NpcFighters/fighters.json'
    fighter, = [value for value in json.loads(fighter_path.read_bytes())['fighters'] if value['classId'] == 8402]
    if not set(recovery.fields(combine)['CombineSkins']).issubset(fighter['skins']):
        raise ValueError('The formal packed NPC skin selection differs from Home')
    for path in (native_proof, fighter_path):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    selected = [binding.bind_prefab(row)]

    def original_asset(row, kind):
        obj, = [pointer.deref() for path, pointer in apk.container(row['bundle'])
            if path.casefold() == row['path'].casefold() and pointer.deref().type.name == kind]
        return obj

    config_row, = [row for row in records if row['path'].endswith('/AppearanceConfig.asset')]
    config_obj = original_asset(config_row, 'MonoBehaviour')
    config = binding.original_asset(config_obj)
    skeleton_path = next(value['native_path'] for value in binding.proof.values()
        if (value.get('native_path') or '').endswith('_SkeletonData.asset'))
    skeleton_relative = Path(skeleton_path).relative_to(recovery.native.relative_to(ROOT)).as_posix()
    resolution = {1: 'Low', 2: 'High'}[components['AppearanceSystem.AppearanceRendererLite']['fields']['LevelOfResolution']]
    loader_path = 'Assets/' + skeleton_relative.removesuffix('_SkeletonData.asset') + '_TextureLoader_' + resolution + '.asset'
    loader_row, = [row for row in records if row['path'] == loader_path]
    loader_obj = original_asset(loader_row, 'MonoBehaviour')
    loader_native = recovery.native / loader_path.removeprefix('Assets/')
    loader_guid = guid(Path(str(loader_native) + '.meta'))
    binding.objects[loader_guid] = loader_obj
    loader = binding.load(loader_guid)
    binding.resolve_all()
    fields = recovery.fields(loader_obj)
    atlas = PPtr(**fields['atlasAsset'], assetsfile=loader_obj.assets_file).deref()
    atlas_guid = binding.proof[identity(atlas)]['guid']
    requested = {reference['AssetReference']['mAssetGuid']
        for mapping in fields['placeholderMap']
        for reference in (mapping['targetTextureReference'], mapping['dyeTextureReference'])
        if reference.get('AssetReference') and reference['AssetReference'].get('mAssetGuid')}
    textures = []
    for texture_guid in sorted(requested):
        texture_row, = [row for row in records if row['guid'] == texture_guid]
        obj = original_asset(texture_row, 'Texture2D')
        binding.objects[texture_guid] = obj
        pointer = binding.load(texture_guid)
        index, = [index for index, (_, token, _) in enumerate(binding.queue) if token == pointer['guid']]
        old, token, payload = binding.queue[index]
        target = Path('Resources/Home/NpcTextures') / old.name
        binding.queue[index] = target, token, payload
        binding.proof[identity(obj)]['output'] = target.as_posix()
        textures.append(dict(Guid=texture_guid, Resource='Home/NpcTextures/' + target.stem))
    binding.resolve_all()
    binding.bind_renderer_names(selected, config_obj)
    catalog_script = RUNTIME / 'Offline/NativeSpine/NativeSpineAppearanceCatalog.cs'
    for path in (catalog_script, Path(str(catalog_script) + '.meta')):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    catalog = dict(fileID=11400000, guid=hashlib.md5(b'zjcs:home-npc-appearance-catalog').hexdigest(), type=2)
    catalog_fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
        m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0),
        m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(catalog_script) + '.meta')), type=3),
        m_Name='HomeNpcAppearanceCatalog', m_EditorClassIdentifier='', Config=config,
        Assets=[dict(Path=loader_path, Asset=loader)], Textures=textures,
        Atlases=[dict(fileID=11400000, guid=atlas_guid, type=2)])
    binding.queue.append((Path('HomeNpcAppearanceCatalog.asset'), catalog['guid'], {11400000: dict(MonoBehaviour=catalog_fields)}))
    # Historical native modules can have the same CAB/PathID with different
    # payloads. Scope this complete closure instead of replacing their assets.
    remap = {token: hashlib.md5(('zjcs:home-npc:' + apk.version + ':' + token).encode()).hexdigest()
             for _, token, _ in binding.queue}
    def rewrite(value):
        if isinstance(value, dict):
            return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str)
                    else rewrite(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        return value
    binding.queue = [(path, remap[token], rewrite(payload)) for path, token, payload in binding.queue]
    binding.proof = rewrite(binding.proof)
    selected = rewrite(selected)
    catalog = rewrite(catalog)
    staged = work / 'home-npc-assets'
    outputs = write_staged_assets(binding.queue, staged)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    installed = install_staged_assets(work, staged, outputs, DEST, 'home-npc-native', previous_outputs=previous)
    for relative in previous.keys() - installed.keys():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(DEST.resolve()) or sha(path.read_bytes()) != previous[relative]:
            raise ValueError('Preserve independently changed retired NPC resource: ' + relative)
        path.unlink()
    for filename in ('prepare_home_npc_native.py', 'native_spine_assets.py', 'home_native_prefab.py', 'partner_gift_animator_binding.py'):
        path = ROOT / 'scripts' / filename
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    original = ROOT / '.tools/source-packages/current' / apk.version / 'official-code/client-source'
    for filename in ('SpineLazyAnimLoad.cs', 'AppearanceSystem.Runtime/AppearanceAnimUtils.cs',
                     'AppearanceSystem.SpineExt/LoadAllAnimationsSkeletonDataModifier.cs', 'HomeNpcModel.cs'):
        path = original / filename
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    payload = dict(manifest=apk.version, inputs=binding.inputs, selections=selected,
        native_scripts=binding.script_sources, recovery=recovery.proof, resources=binding.proof,
        catalog=catalog, outputs=installed,
        scope='Original Home NPC 8402 hierarchy, controller and appearance dependencies. Complete native timelines are reused from the formal NPC module. Actor behaviour and story progression require runtime validation.')
    RECEIPT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    apk.close()
    print('Bound native Home NPC 8402:', len(installed), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
