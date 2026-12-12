"""Recover a current MonsterInfo-selected original map model and appearance closure."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_island_npc_views import IslandNpcViewBinding, appearance_catalog
from home_native_prefab import register_script
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets


def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return json.dumps(value, ensure_ascii=False, indent=2) + '\n'
def receipt(monster): return ROOT / f'assets/reference/official-map/current-world-monster-{monster}-source-manifest.json'
def destination(monster): return ROOT / f'unity/Assets/Official/World/Shared/MonsterModelsCurrent/{monster}'
def staged(work, monster): return work / f'world-monster-{monster}-assets'


def workspace(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    return work


def prepare(work, monster):
    work = workspace(work)
    apk = Apk.current()
    try:
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        decoder = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {m[2]: m[1] for m in re.finditer(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', decoder.source('Tables'))}
        table_name, = [name for name, kind in mapping.items() if kind == 'TbMonsterInfo']
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        table, = [row for row in rows if row['path'].casefold().endswith('/' + table_name.casefold() + '.g.bytes')]
        obj = apk.asset(table['bundle'], '/' + Path(table['path']).name)
        raw = obj.read().m_Script
        if isinstance(raw, str): raw = raw.encode('utf8', 'surrogateescape')
        info, = [row for row in decoder.table(raw, mapping[table_name]) if row['Id'] == monster]
        # AppearanceAddressUtils.GetMonsterModelRelativePrefabPath uses TempEntityId.
        model = f"Assets/Prefabs/Appearance/Monster/{info['TempEntityId']}/MonsterModel_{info['TempEntityId']}.prefab"
        row, = [row for row in rows if row['path'].casefold() == model.casefold()]
        table_proof = dict(asset=table, source=apk.provenance(obj), payload_sha256=sha(raw), row=info,
            decoder_sources={name: sha(text.encode('utf8')) for name, text in decoder.sources.items()})
    finally:
        apk.close()

    recovery = PartnerNativeRecovery(bundle=row['bundle'], export_name='native-export')
    binding = IslandNpcViewBinding(work, recovery=recovery, allow_checkpoint=True)
    try:
        selected = binding.bind_prefab(row)
        binding.resolve_all()
        rows = read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage', recovery.apk.archive))
        catalog = appearance_catalog(binding, rows, [selected], recovery.outputs[-1][2],
            catalog_name=f'Monster{monster}AppearanceCatalog', resource_folder=f'World/MonsterTextures/{monster}',
            seed=f'zjcs:world-native-monster:{monster}:appearance')
        script = ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpinePrefabAssets.cs'
        register_script(binding, 'Zjcs.Offline.NativeSpine.NativeSpinePrefabAssets', script)
        token = hashlib.md5(f'zjcs:world-native-monster:{monster}:assets'.encode()).hexdigest()
        fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
            m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
            m_Name=f'Original native world monster {monster}', m_EditorClassIdentifier='',
            m_Script=binding.scripts['Zjcs.Offline.NativeSpine.NativeSpinePrefabAssets'], Prefab=selected['pointer'], Appearance=catalog)
        resource = f'World/Monsters/{monster}'
        binding.queue.append((Path('Resources') / (resource + '.asset'), token, {11400000: dict(MonoBehaviour=fields)}))
        remap = {token: hashlib.md5(f'zjcs:world-native-monster:{current_version()}:{monster}:{token}'.encode()).hexdigest()
            for _, token, _ in binding.queue}
        def rewrite(value):
            if isinstance(value, dict):
                return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str) else rewrite(item)
                    for key, item in value.items()}
            if isinstance(value, list): return [rewrite(item) for item in value]
            return value
        binding.queue = [(path, remap[token], rewrite(data)) for path, token, data in binding.queue]
        outputs = write_staged_assets(binding.queue, staged(work, monster))
        refs = verify_staged_asset_references(staged(work, monster), outputs, binding.script_sources)
        for name in ('prepare_current_world_monster_model.py', 'official_tables.py', 'native_spine_assets.py',
                'prepare_current_island_npc_views.py', 'home_native_prefab.py', 'home_native_assets.py'):
            path = ROOT / 'scripts' / name
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        proof = dict(format=1, manifest=recovery.apk.version, apk_sha256=recovery.apk.source.apk_sha256,
            monster=monster, resource=resource, table=table_proof, selection=rewrite(selected),
            appearance=rewrite(catalog), inputs=binding.inputs, native_scripts=binding.script_sources,
            recovery=recovery.proof, bindings=rewrite(binding.proof), references=refs, staged_outputs=outputs,
            scope='Complete table-selected original model, authored transforms, native SDK skeleton, original Mecanim '
                'controller, material, dynamic textures and appearance requests. Entity hierarchy, pool and scene integration are separate.')
        (work / receipt(monster).name).write_text(encoded(proof), 'utf8', newline='\n')
        print(f'Staged original native monster {monster}: {len(outputs)} files', flush=True)
    finally:
        recovery.apk.close()


def verify(proof, monster):
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256 or proof['monster'] != monster:
        raise ValueError('Current monster source changed')
    for path, digest in proof['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest: raise ValueError('Changed monster input: ' + path)
    for row in proof['native_scripts'].values():
        path = ROOT / row['path']
        if sha(path.read_bytes()) != row['sha256'] or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
            raise ValueError('Changed native script: ' + str(path))
    decoder = Constructors(source.prepared_path / 'official-code')
    for name, digest in proof['table']['decoder_sources'].items():
        if sha(decoder.source(name).encode('utf8')) != digest: raise ValueError('Changed monster decoder: ' + name)


def install(work, monster):
    work = workspace(work)
    proof = json.loads((work / receipt(monster).name).read_bytes())
    verify(proof, monster)
    previous = json.loads(receipt(monster).read_bytes())['outputs'] if receipt(monster).exists() else {}
    proof['outputs'] = install_staged_assets(work, staged(work, monster), proof.pop('staged_outputs'), destination(monster),
        f'world-native-monster-{monster}', previous_outputs=previous)
    receipt(monster).write_text(encoded(proof), 'utf8', newline='\n')


def check(monster):
    proof = json.loads(receipt(monster).read_bytes())
    verify(proof, monster)
    for path, digest in proof['outputs'].items():
        if sha((ROOT / path).read_bytes()) != digest: raise ValueError('Changed native monster output: ' + path)
    print(f'Current original monster {monster} model binding verified')


def stage_validation(work, monster):
    work = workspace(work)
    if monster != 3206: raise ValueError('The rendered first-monster fixture verifies monster 3206')
    check(monster)
    project = work / 'world-unity'
    if not (project / 'Assets/Game/Runtime').is_dir():
        raise ValueError('Prepare the isolated opening-island entry project first')
    lock = project / 'Temp/UnityLockfile'
    if lock.exists():
        # Unity exclusively opens this file while the project is running.
        with lock.open('r+b'): pass
    proof = json.loads(receipt(monster).read_bytes())
    for relative in proof['outputs']:
        source = ROOT / relative
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name in ('NativeMapModelLease.cs', 'NativeMapModelLease.cs.meta', 'OfficialNativeMapNpcModel.cs'):
        relative = Path('Assets/Game/Runtime/Presentation/World') / name
        shutil.copy2(ROOT / 'unity' / relative, project / relative)
    folder = project / 'Assets/Editor/NativeWorldMonsterModelValidation'
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/native_world_monster_model_validation.cs', folder / 'NativeWorldMonsterModelValidation.cs')
    (folder / 'NativeWorldMonsterModelValidation.asmdef').write_text(encoded(dict(
        name='Zjcs.Validation.NativeWorldMonsterModel', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Zjcs.Offline.NativeSpine', 'spine-unity', 'spine-csharp',
            'Unity.RenderPipelines.Universal.Runtime'])), 'utf8', newline='\n')
    print('Staged NativeWorldMonsterModelValidation.Run; launch through unity_isolated_desktop.ps1')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--monster', type=int, default=3206)
    parser.add_argument('--workspace', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--stage-validation', action='store_true', help='Add the rendered fixture to an existing owned entry project')
    args = parser.parse_args()
    if args.install and args.stage_validation: parser.error('Choose installation or validation staging')
    if args.workspace: (stage_validation if args.stage_validation else install if args.install else prepare)(args.workspace, args.monster)
    elif args.install or args.stage_validation: parser.error('This action requires --workspace')
    else: check(args.monster)
