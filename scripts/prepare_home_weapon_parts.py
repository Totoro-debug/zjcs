"""Recover selected complete Home weapon prefabs and their native Spine closure."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid
from UnityPy.classes.PPtr import PPtr

from home_native_assets import install_staged_assets, write_staged_assets
from native_spine_assets import NativeSpineBinding
from official_apk import Apk, ROOT
from current_native_apk import CurrentNativeApk
from current_home_furniture_install import prepare_replacement, remap
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import PartnerNativeRecovery, identity
from prepare_partner_card_native import guid, sha


DEST = ROOT / 'unity/Assets/Official/Home/WeaponParts'
RECEIPT = ROOT / 'assets/reference/home-weapon-parts-source-manifest.json'


def prepare(names=None, *, work=None, stage_only=False):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    with Apk.current() as apk:
        manifest = source.manifest_bytes('DefaultPackage', apk.archive)
    records = read_asset_manifest(manifest)
    available = [row for row in records if row['path'].startswith('Assets/Prefabs/Appearance/PlayerPart/')
                 and row['path'].endswith('_Home.prefab')]
    # The previous full weapon-part selection excludes the six bare base roots.
    # Keep every installed part; new named parts must have the actual SDK renderer.
    native = cache / 'native-export/ExportedProject/Assets'
    base_names = {'pWeapon_100_Home', 'pWeapon_200_Home', 'sWeapon_11_Home',
                  'sWeapon_12_Home', 'sWeapon_21_Home', 'sWeapon_22_Home'}
    excluded = []
    for row in available:
        path = native / row['path'].removeprefix('Assets/')
        if not re.search(r'(?m)^  m_Script: \{fileID: (354902358|1791324088),', path.read_text('utf-8-sig')):
            assert Path(row['path']).stem in base_names, ('Review current weapon renderer', row['path'])
            excluded.append(row)
    available = [row for row in available if row not in excluded]
    previous_paths = {row['asset']['path'] for row in json.loads(RECEIPT.read_bytes())['selections']}
    assert previous_paths <= {row['path'] for row in available}, 'An installed weapon part lost its current renderer'
    rows = [row for row in available if names is None or Path(row['path']).stem in names]
    if names is not None and len(rows) != len(set(names)):
        raise ValueError('Select exact current Home weapon prefab names')
    if work is None:
        work = ROOT / 'output/validation' / ('home-weapon-parts-' + uuid.uuid4().hex)
        work.mkdir(parents=True)
        (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_symlink() and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    previous_raw = RECEIPT.read_bytes()
    previous = json.loads(previous_raw)
    snapshot = work / 'previous-home-weapon-source-manifest.json'
    if snapshot.exists():
        assert snapshot.read_bytes() == previous_raw, 'Installed Home weapon receipt changed'
    else:
        snapshot.write_bytes(previous_raw)
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=rows[0]['bundle'])
    recovery.apk.close()
    recovery.apk = CurrentNativeApk(cache, source.version)
    recovery.objects = recovery.apk.objects(rows[0]['bundle'])
    binding = NativeSpineBinding(work, recovery=recovery, allow_checkpoint=True)
    for path in (cache / 'source-manifest.json', ROOT / 'scripts/current_native_apk.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    selected = []
    for index, row in enumerate(rows, 1):
        selected.append(binding.bind_prefab(row))
        if index % 32 == 0:
            print('Bound current Home weapon prefabs:', index, '/', len(rows), flush=True)
    binding.resolve_all()
    skin_obj = recovery.apk.asset('config_luban', '/spine_skin.g.bytes')
    skin_payload = skin_obj.read().m_Script
    if isinstance(skin_payload, str):
        skin_payload = skin_payload.encode('utf8', 'surrogateescape')
    constructors = Constructors(ROOT / '.tools/source-packages/current' / source.version / 'official-code')
    skin_rows = constructors.table(skin_payload, 'TbSpineSkinInfo')
    for entry in selected:
        skin_name = Path(entry['asset']['path']).stem.removesuffix('_Home')
        entry['spine_skin_ids'] = [row['Id'] for row in skin_rows if row['SkinName'] == skin_name]
    skin_table = dict(source=recovery.apk.provenance(skin_obj),
        object_sha256=sha(skin_obj.get_raw_data()), payload_sha256=sha(skin_payload),
        rows=len(skin_rows), parser='TbSpineSkinInfo')
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        if path.exists():
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    table_decoder = ROOT / 'scripts/official_tables.py'
    binding.inputs[table_decoder.relative_to(ROOT).as_posix()] = sha(table_decoder.read_bytes())
    loaders, textures = [], {}

    def original_asset(row, kind):
        obj, = [pointer.deref() for path, pointer in recovery.apk.container(row['bundle'])
                if path.casefold() == row['path'].casefold() and pointer.deref().type.name == kind]
        return obj

    config_row, = [row for row in records if row['path'].endswith('/AppearanceConfig.asset')]
    config_obj = original_asset(config_row, 'MonoBehaviour')
    config = dict(asset=config_row, original=identity(config_obj), pointer=binding.original_asset(config_obj))

    skeletons = [proof for proof in binding.proof.values() if (proof.get('native_path') or '').endswith('_SkeletonData.asset')]
    loader_paths = set()
    for skeleton in skeletons:
        path = Path(skeleton['native_path']).relative_to(recovery.native.relative_to(ROOT)).as_posix()
        loader_paths.add('Assets/' + path.removesuffix('_SkeletonData.asset') + '_TextureLoader_High.asset')
    # Explicit preview loaders are serialized dependencies and can select Low
    # independently of the normal AppearanceRendererLite High path.
    for proof in binding.proof.values():
        path = proof.get('native_path') or ''
        if '_TextureLoader_' in path and path.endswith('.asset'):
            loader_paths.add('Assets/' + Path(path).relative_to(recovery.native.relative_to(ROOT)).as_posix())
    requested_guids = set()
    loader_fields = []
    for loader_path in sorted(loader_paths):
        row, = [row for row in records if row['path'] == loader_path]
        obj = original_asset(row, 'MonoBehaviour')
        native = recovery.native / row['path'].removeprefix('Assets/')
        source_guid = guid(Path(str(native) + '.meta'))
        binding.objects[source_guid] = obj
        pointer = binding.load(source_guid)
        fields = recovery.fields(obj)
        atlas = PPtr(**fields['atlasAsset'], assetsfile=obj.assets_file).deref()
        atlas_proof = binding.proof[identity(atlas)]
        loaders.append(dict(path=loader_path, asset=row, original=identity(obj), pointer=pointer,
            atlas=dict(fileID=11400000, guid=atlas_proof['guid'], type=2)))
        loader_fields.append(fields)
        requested_guids.update({reference['AssetReference']['mAssetGuid']
            for mapping in fields['placeholderMap'] for reference in (mapping['targetTextureReference'], mapping['dyeTextureReference'])
            if reference.get('AssetReference') and reference['AssetReference'].get('mAssetGuid')})
    binding.add_texture_cache(cache)
    for fields in loader_fields:
        for mapping in fields['placeholderMap']:
            for name in ('targetTextureReference', 'dyeTextureReference'):
                reference = mapping[name].get('AssetReference')
                texture_guid = reference.get('mAssetGuid') if reference else None
                if not texture_guid or texture_guid in textures:
                    continue
                texture_row, = [record for record in records if record['guid'] == texture_guid]
                texture_obj = original_asset(texture_row, 'Texture2D')
                binding.objects[texture_guid] = texture_obj
                pointer = binding.load(texture_guid)
                textures[texture_guid] = dict(asset=texture_row, original=identity(texture_obj), pointer=pointer)
    binding.resolve_all()
    binding.bind_renderer_names(selected, config_obj)
    # Resource paths retain lazy on-demand ownership. Merely loading a native
    # prefab does not make every atlas page's high-resolution texture resident.
    texture_bindings = []
    for texture_guid, entry in sorted(textures.items()):
        pointer = entry['pointer']
        index, = [i for i, (_, token, _) in enumerate(binding.queue) if token == pointer['guid']]
        old, token, data = binding.queue[index]
        target = Path('Resources/Home/WeaponTextures') / old.name
        binding.queue[index] = target, token, data
        binding.proof[entry['original']]['output'] = target.as_posix()
        texture_bindings.append(dict(guid=texture_guid, resource='Home/WeaponTextures/' + target.stem, **entry))
    catalog_script = ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineAppearanceCatalog.cs'
    for path in (catalog_script, Path(str(catalog_script) + '.meta')):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    catalog = dict(fileID=11400000, guid=hashlib.md5(b'zjcs:native-spine:home-weapon-catalog').hexdigest(), type=2)
    catalog_data = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
        m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0),
        m_Enabled=1, m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=guid(Path(str(catalog_script) + '.meta')), type=3),
        m_Name='HomeWeaponAppearanceCatalog', m_EditorClassIdentifier='', Config=config['pointer'],
        Assets=[dict(Path=entry['path'], Asset=entry['pointer']) for entry in loaders],
        Textures=[dict(Guid=entry['guid'], Resource=entry['resource']) for entry in texture_bindings],
        Atlases=[entry['atlas'] for entry in loaders])
    binding.queue.append((Path('HomeWeaponAppearanceCatalog.asset'), catalog['guid'], {11400000: dict(MonoBehaviour=catalog_data)}))
    staged = work / 'assets'
    outputs = write_staged_assets(binding.queue, staged)
    for filename in ('native_spine_assets.py', 'prepare_home_weapon_parts.py', 'home_native_assets.py', 'prepare_partner_card_native.py'):
        path = ROOT / 'scripts' / filename
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, asset_manifest_sha256=sha(manifest),
        previous_receipt=dict(path=RECEIPT.relative_to(ROOT).as_posix(), sha256=sha(previous_raw)),
        excluded_uninstalled_base_roots=excluded,
        staged_folder=staged.relative_to(ROOT).as_posix(),
        inputs=binding.inputs, selections=selected, recovery=recovery.proof, native_scripts=binding.script_sources,
        resources=binding.proof, config=config, loaders=loaders, textures=texture_bindings, catalog=catalog, outputs=outputs,
        spine_skin_table=skin_table,
        scope='Exact native Home weapon prefabs and current official skin-table references, with real Spine SDK skeletons, animation, atlas, materials and local texture requests.')
    receipt_stage = work / 'bound-source-manifest.json'
    receipt_stage.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    recovery.apk.close()
    if not stage_only:
        install(work)
    print('Prepared current native Home weapons:', len(selected), 'prefabs,', len(texture_bindings),
          'texture identities,', len(outputs), 'staged files; work', work, flush=True)
    return work


def install(work):
    plan = prepare_replacement(work, destination=DEST, receipt=RECEIPT,
                               stage_name='bound-source-manifest.json', label='HomeWeapons')
    installed = install_staged_assets(work, plan['mapped'], plan['outputs'], DEST,
        'native-spine-home-weapons', previous_outputs=plan['previous']['outputs'])
    result = remap(plan['staged'], plan['mapping'])
    result.pop('staged_folder')
    result['outputs'] = installed
    result['replacement'] = dict(previous_receipt=result.pop('previous_receipt'),
        guid_rewrites=plan['mapping'], generator_sha256=sha(Path(__file__).read_bytes()))
    result['retained_previous_outputs'] = {path: digest for path, digest in plan['previous']['outputs'].items()
                                           if path not in installed}
    stage = work / 'installed-home-weapon-source-manifest.json'
    stage.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    assert RECEIPT.read_bytes() == plan['previous_raw'], 'Installed Home weapon receipt changed during replacement'
    stage.replace(RECEIPT)
    print('Installed current native Home weapons:', len(installed), 'files', flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--parts', nargs='+')
    selection.add_argument('--all', action='store_true', help='Bind every selected official Home weapon prefab')
    parser.add_argument('--work', type=Path)
    parser.add_argument('--stage-only', action='store_true')
    args = parser.parse_args()
    prepare(args.parts, work=args.work, stage_only=args.stage_only)
