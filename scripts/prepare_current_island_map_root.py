"""Recover the complete selected official island root and its character extension."""
import argparse
import hashlib
import json
from pathlib import Path

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from native_spine_assets import sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_current_island_npc_views import IslandNpcRecovery, IslandNpcViewBinding

DEST = ROOT / 'unity/Assets/Official/World/Map/10/NativeRootCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-map-root-source-manifest.json'


class IslandRootBinding(IslandNpcViewBinding):
    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, folder in {
            'MyMap': 'EntityRootComponents', 'MyWorld': 'EntityRootComponents', 'MyGridGround': 'EntityRootComponents',
            'MyMapCharacterSpawner': 'EntityRootComponents', 'MyAreaAgent': 'EntityRootComponents',
            'MyEntityVisibilityAgent': 'EntityRootComponents', 'MyGridVisibilityAgent': 'MapRootViews',
            'MyAreaExploreSpawner': 'EntityRootComponents', 'MapInput': 'MapRootViews',
            'CloudController2': 'MapRootFog', 'MeMapCharacterExtendSupport': 'MapRootViews',
        }.items(): register_script(self, name, official / folder / (name + '.cs'))
        for name in ('TipDotGraphNode', 'TipDotNodeGraph', 'TipDotGraphConditionNode'):
            register_script(self, name, official / 'ProfessionUI' / (name + '.cs'))
        register_script(self, 'UnityEngine.Rendering.Universal.Light2D',
            ROOT / 'unity/Packages/com.unity.render-pipelines.universal/Runtime/2D/Light2D.cs')
        register_script(self, 'TextMeshProColorProxy', official / 'World/NativeLabelUI/TextMeshProColorProxy.cs')
        assembly = official / 'MapRootViews/Zjcs.Official.MapRootViews.asmdef'
        for name in ('ECMapView', 'ECGridVisibilityAgentView', 'ECMapCharacterSpawnerView'):
            path = official / 'MapRootViews' / (name + '.cs')
            self.managed_types[name] = dict(target=dict(**{'class': name}, ns='Zjcs.Official.MapRootViews', asm='Zjcs.Official.MapRootViews'), source=path)
            for p in (path, assembly): self.inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
        path = official / 'ProfessionUI/TipDotCommonNode.cs'
        self.managed_types['TipDotCommonNode'] = dict(target=dict(**{'class': 'TipDotCommonNode'}, ns='Zjcs.Official.ProfessionUI', asm='Zjcs.Official.ProfessionUI'), source=path)
        self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        node_root = official / 'MapPlayerTipDots'
        for name in ('TipDotEquipMismatchConditionNode', 'TipDotEquipMissConditionNode',
                     'TipDotHasSkillMismatchConditionNode', 'TipDotPlayerHpHasTipConditionNode', 'TipDotSkillCanEquipConditionNode'):
            path = node_root / (name + '.cs')
            self.managed_types[name] = dict(target=dict(**{'class': name}, ns='Zjcs.Official.MapPlayerTipDots', asm='Zjcs.Official.MapPlayerTipDots'), source=path)
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle')
    binding = IslandRootBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    constructors = Constructors(apk.source.prepared_path / 'official-code')
    container = apk.asset('config_luban_ec', '/EC/container.g.bytes')
    rows = constructors.table(container.read().m_Script.encode('utf8', 'surrogateescape'), 'TbContainerInfo')
    info, = [r for r in rows if r['ClassId'] == 10]
    root_class = info['RootEntityClassId']
    index = apk.asset('config_ec', '/index.g.txt')
    directory, = [key for key, classes in json.loads(index.read().m_Script).items() if root_class in classes]
    path = 'Assets/Prefabs/EcEntity/' + directory + '/' + str(root_class) + '.prefab'
    rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    root_row, = [row for row in rows if row['path'] == path]
    extension_row, = [row for row in rows if row['path'] == 'Assets/Prefabs/Map/Common/MapCharacter/MeCharacterExtendSupport.prefab']
    selections = []
    for kind, row in (('character-extension', extension_row), ('root', root_row)):
        try:
            try: result = binding.bind_prefab(row)
            except ValueError:
                pending = recovery.outputs[-1][2]['unresolved']
                if not pending or any(v['type'] != 'MonoBehaviour' for v in pending.values()): raise
                for key in pending:
                    recovery.prefab_bindings[key] = binding.original_asset(binding.original(key))
                recovery.outputs.pop(); recovery.proof['prefabs'].pop()
                result = binding.bind_prefab(row)
        except (ValueError, KeyError):
            if recovery.outputs:
                (work / 'island-root-unresolved.json').write_text(json.dumps(recovery.outputs[-1][2], ensure_ascii=False, indent=2), 'utf8')
                print('Root dependency failure', recovery.outputs[-1][2]['unresolved'], flush=True)
                print('Root scripts', recovery.outputs[-1][2]['scripts'], flush=True)
            raise
        i, = [i for i, (_, token, _) in enumerate(binding.queue) if token == result['pointer']['guid']]
        _, token, data = binding.queue[i]
        if kind == 'root':
            source, = [file_id for file_id, doc in data.items() if doc.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyEntity']]
            bridge_id = max(map(int, data)) + 1
            native = data[source]['MonoBehaviour']
            fields = {key: native[key] for key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier')}
            fields.update(m_Script=binding.scripts['Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding'], owner=dict(fileID=source))
            data[bridge_id] = dict(MonoBehaviour=fields)
            data[native['m_GameObject']['fileID']]['GameObject']['m_Component'].append(dict(component=dict(fileID=bridge_id)))
            result['lifecycle_bridge'] = dict(source=source, adapter=bridge_id)
        relative = Path('Resources/Map10/Native/Root') / (str(root_class) + '-' + kind + '.prefab')
        binding.queue[i] = relative, token, data
        result.update(kind=kind, resource=relative.with_suffix('').relative_to('Resources').as_posix())
        selections.append(result)
        for key, file_id in recovery.outputs[-1][2]['objectMap'].items():
            recovery.prefab_bindings[key] = dict(result['pointer'], fileID=file_id)
        print('Bound selected original root', kind, len(result['objects']), 'objects', flush=True)
    binding.resolve_all()
    remap = {token: hashlib.md5(('zjcs:island-map-root:' + apk.version + ':' + token).encode()).hexdigest()
        for _, token, _ in binding.queue}
    def rewrite(value):
        if isinstance(value, dict): return {k: remap.get(v, v) if k == 'guid' and isinstance(v, str) else rewrite(v) for k, v in value.items()}
        if isinstance(value, list): return [rewrite(v) for v in value]
        return value
    binding.queue = [(p, remap[token], rewrite(data)) for p, token, data in binding.queue]
    selections, binding.proof = rewrite(selections), rewrite(binding.proof)
    # Compose exact original addresses, retaining the current NPC catalog's own
    # resource ownership and source manifest rather than duplicating its assets.
    npc_receipt = ROOT / 'assets/reference/official-map/current-island-npc-views-source-manifest.json'
    npc_registry = ROOT / 'unity/Assets/Official/World/Map/10/NativeNpcViewsCurrent/Resources/Map10/Native/Npcs/registry.json'
    registry = json.loads(npc_registry.read_bytes())
    if registry['Manifest'] != apk.version: raise ValueError('Original map root/NPC sources differ')
    registry['Entries'].extend(dict(ClassId=root_class, Kind=item['kind'], OriginalPath=item['asset']['path'],
        OriginalGuid=item['asset']['guid'], Resource=item['resource']) for item in selections)
    binding.queue.append((Path('Resources/Map10/Native/Root/registry.json'), hashlib.md5(b'zjcs:island-map-root-registry').hexdigest(),
        (json.dumps(registry, indent=2) + '\n').encode()))
    staged = work / 'island-map-root-assets'
    outputs = write_staged_assets(binding.queue, staged)
    references = verify_staged_asset_references(staged, outputs, binding.script_sources)
    for p in (Path(__file__), ROOT / 'scripts/prepare_current_island_npc_views.py',
              ROOT / 'scripts/prepare_current_map_root_views.py',
              ROOT / 'assets/reference/official-map/current-map-player-tip-nodes-source-manifest.json',
              ROOT / 'assets/reference/official-map/current-map-root-views-source-manifest.json', npc_receipt, npc_registry):
        binding.inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
    proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
        selections=selections, managed_bindings=binding.managed_bindings, resources=binding.proof, recovery=recovery.proof,
        container=dict(source=apk.provenance(container), payload_sha256=sha(container.read().m_Script.encode('utf8', 'surrogateescape')), row=info),
        staged_outputs=outputs, references=references,
        scope='Complete original selected island root and character-extension hierarchies and reference closure. '
              'Full owning map, player, input, light and fog service integration requires runtime validation.')
    (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    apk.close(); print('Staged complete root closure', len(outputs), flush=True)


def install(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file(): raise ValueError('Use an owned validation workspace')
    proof = json.loads((work / RECEIPT.name).read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version: raise ValueError('Original root source changed')
    for p, digest in proof['inputs'].items():
        if sha((ROOT / p).read_bytes()) != digest: raise ValueError('Original root input changed: ' + p)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    staged = proof.pop('staged_outputs')
    expected = {(DEST / path).relative_to(ROOT).as_posix(): digest for path, digest in staged.items()}
    extra = set(previous) - set(expected)
    unchanged = (bool(previous) and all(previous.get(path) == digest for path, digest in expected.items())
        and all(path.endswith('.meta') and (ROOT / path).with_suffix('').is_dir() for path in extra)
        and all((ROOT / path).is_file() and sha((ROOT / path).read_bytes()) == digest for path, digest in previous.items()))
    # A source/adapter proof may change while every installed asset byte stays
    # identical. Verify the complete prior output set before reusing that install.
    proof['outputs'] = previous if unchanged else install_staged_assets(work, work / 'island-map-root-assets', staged,
        DEST, 'island-native-root', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true'); args = parser.parse_args()
    (install if args.install else prepare)(args.workspace)
