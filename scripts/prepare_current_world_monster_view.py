"""Recover the complete current world-monster root, view driver and native hierarchy."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import identity
from prepare_current_island_npc_views import IslandNpcRecovery, IslandNpcViewBinding
from home_native_prefab import register_script
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets

RECEIPT = ROOT / 'assets/reference/official-map/current-world-monster-view-5001-source-manifest.json'
DEST = ROOT / 'unity/Assets/Official/World/Shared/MonsterViewsCurrent'
RESOURCE = 'World/NativeMonsters/5001'


def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return json.dumps(value, ensure_ascii=False, indent=2) + '\n'
def workspace(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file(): raise ValueError('Use an owned validation workspace')
    return work


class MonsterRecovery(IslandNpcRecovery):
    def recover(self, *args, **kwargs):
        super().recover(*args, **kwargs)
        first = self.outputs[-1]; _, output, panel, record = first
        output.write_text(encoded(panel), 'utf8', newline='\n')
        self.bind_scripts(panel['scripts'])
        if panel['unresolved']:
            print('Original monster reference gaps:', json.dumps(panel['unresolved'], ensure_ascii=False), flush=True)
            for key, info in list(panel['unresolved'].items()):
                self.prefab_bindings[key] = self.resolve_reference(key, info)
            # Recover again using the same verified native root and decoded
            # original fields, now with the exact referenced prefabs bound.
            self.outputs.remove(first); self.proof['prefabs'].remove(record)
            super().recover(*args, **kwargs)


class MonsterViewBinding(IslandNpcViewBinding):
    def bind_required_scripts(self, scripts):
        for script in scripts:
            name = '.'.join(filter(None, (script['namespace'], script['type'])))
            if name in self.scripts: continue
            candidates = list((ROOT / 'unity/Assets/Game/Runtime/Official').rglob(script['type'] + '.cs'))
            if len(candidates) != 1:
                raise ValueError('Resolve the original controller explicitly: ' + name + ' / ' + repr(candidates))
            register_script(self, name, candidates[0])
            print('Bound existing migrated original controller:', name, candidates[0].relative_to(ROOT).as_posix(), flush=True)

    def resolve_prefab_reference(self, key, info):
        obj = self.original(key)
        if obj.type.name not in ('GameObject', 'MonoBehaviour'): raise ValueError('Review original monster reference: ' + repr(info))
        root = obj if obj.type.name == 'GameObject' else obj.read(check_read=False).m_GameObject.deref()
        while True:
            parent = root.read().m_Component[0].component.read().m_Father
            if parent.path_id == 0: break
            root = parent.read().m_GameObject.deref()
        if not hasattr(self, 'reference_roots'): self.reference_roots = {}
        if identity(root) not in self.reference_roots:
            bundle = self.recovery.apk.provenance(root)['bundle']
            path, = [path for path, pointer in self.recovery.apk.container(bundle) if identity(pointer.deref()) == identity(root)]
            row, = [row for row in self.rows if row['path'] == path and row['bundle'] == bundle]
            self.reference_roots[identity(root)] = self.bind_prefab(row)
        selected = self.reference_roots[identity(root)]
        return dict(fileID=selected['objects'][key], guid=selected['pointer']['guid'], type=3)

    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, folder in {
                'MyStageBehStage': 'EntityStageMonsterViews', 'MapMonsterLoader': 'MapMonsterLoading',
                'SpriteRendererList': 'StorySourceFade', 'MeshMaterialProperty': 'BattleMaterialPlayables',
                'MapControllerEntityRadarTipStageCamp': 'EntityRadar'}.items():
            register_script(self, name, official / folder / (name + '.cs'))
        for name, folder in {
                'ECStageBehStageView': 'EntityStageMonsterViews',
                'ECMapControllerEntityRadarSupportView': 'EntityRadar',
                'ECWorldStageCfgNormalProvider': 'EntityWorldStages',
                'ECWorldStageInteractionOperationClick': 'EntityStageMonsterViews',
                'EcMapEntityFadeOutDelayDestoryHandler': 'World.Map13EntityFadeHandlers'}.items():
            path = official / folder.replace('.', '/') / (name + '.cs'); assembly, = path.parent.glob('*.asmdef')
            self.managed_types[name] = dict(target=dict(**{'class': name}, ns='Zjcs.Official.' + folder,
                asm=json.loads(assembly.read_bytes())['name']), source=path)
            for item in (path, assembly): self.inputs[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
        receipt = ROOT / 'assets/reference/official-map/current-map-monster-shadow-source-manifest.json'
        self.shadow = json.loads(receipt.read_bytes()); self.inputs[receipt.relative_to(ROOT).as_posix()] = sha(receipt.read_bytes())
        if self.shadow['manifest'] != current_version(): raise ValueError('Current original shadow required')
        self.shared_shadow = {}
        for relative, digest in self.shadow['outputs'].items():
            path = ROOT / relative
            if sha(path.read_bytes()) != digest: raise ValueError('Changed shared shadow: ' + relative)
            if path.suffix == '.meta' and path.with_suffix('').is_dir(): continue
            self.shared_shadow[relative] = digest; self.inputs[relative] = digest

    def load(self, source_guid):
        if source_guid in self.redirects: return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is not None and identity(obj) == self.shadow['selection']['original']:
            pointer = dict(self.shadow['selection']['pointer']); self.script_guids.add(pointer['guid'])
            self.redirects[source_guid] = pointer
            self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                shared_receipt='assets/reference/official-map/current-map-monster-shadow-source-manifest.json', pointer=pointer)
            return pointer
        if obj is not None and (obj.type.name == 'GameObject' or
                (obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_GameObject.path_id)):
            pointer = self.resolve_prefab_reference(identity(obj), dict(type=obj.type.name))
            self.redirects[source_guid] = pointer; self.script_guids.add(pointer['guid'])
            self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                type=obj.type.name, prefab_component_pointer=pointer)
            return pointer
        return super().load(source_guid)


def prepare(work):
    work = workspace(work); apk = Apk.current()
    try:
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        row, = [row for row in rows if row['path'] == 'Assets/Prefabs/EcEntity/MapWorld/WorldMonster/5001.prefab']
    finally: apk.close()
    recovery = MonsterRecovery(bundle=row['bundle'], export_name='native-export')
    try:
        if recovery.apk.version != current_version(): raise ValueError('Pinned current source required')
        binding = MonsterViewBinding(work, recovery=recovery, allow_checkpoint=True)
        binding.rows = rows; recovery.resolve_reference = binding.resolve_prefab_reference; recovery.bind_scripts = binding.bind_required_scripts
        selected = binding.bind_prefab(row); binding.resolve_all()
        index, = [index for index, (_, token, _) in enumerate(binding.queue) if token == selected['pointer']['guid']]
        _, token, data = binding.queue[index]
        source, = [file_id for file_id, document in data.items() if document.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyEntity']]
        bridge_id = max(map(int, data)) + 1; fields = data[source]['MonoBehaviour']
        bridge = {key: fields[key] for key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
            'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier')}
        bridge.update(m_Script=binding.scripts['Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding'], owner=dict(fileID=source))
        data[bridge_id] = dict(MonoBehaviour=bridge)
        data[fields['m_GameObject']['fileID']]['GameObject']['m_Component'].append(dict(component=dict(fileID=bridge_id)))
        displays = [document['MonoBehaviour'] for document in data.values() if document.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyMapDisplay']]
        rewritten = []
        if displays:
            display, = displays
            if display['mMyEntity'] != dict(fileID=source): raise ValueError('Original monster map-display owner differs')
            display['mMyEntity'] = dict(fileID=bridge_id); rewritten.append('MyMapDisplay.mMyEntity')
        selected['lifecycle_bridge'] = dict(source=source, adapter=bridge_id, rewritten_fields=rewritten)
        binding.queue[index] = Path('Resources') / (RESOURCE + '.prefab'), token, data
        remap = {token: hashlib.md5(('zjcs:world-native-monster-view:' + current_version() + ':' + token).encode()).hexdigest() for _, token, _ in binding.queue}
        def rewrite(value):
            if isinstance(value, dict): return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str) else rewrite(item) for key, item in value.items()}
            if isinstance(value, list): return [rewrite(item) for item in value]
            return value
        binding.queue = [(path, remap[token], rewrite(data)) for path, token, data in binding.queue]
        staged = work / 'world-monster-view-assets'; outputs = write_staged_assets(binding.queue, staged)
        closure = work / 'world-monster-view-reference-closure'; closure.mkdir(exist_ok=True); combined = dict(outputs)
        for relative in outputs:
            target = closure / relative; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(staged / relative, target)
        for relative, digest in binding.shared_shadow.items():
            name = 'SharedShadow/' + relative.removeprefix('unity/Assets/Official/World/Shared/MonsterShadowCurrent/')
            target = closure / name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT / relative, target); combined[name] = digest
        refs = verify_staged_asset_references(closure, combined, binding.script_sources)
        for path in (Path(__file__), *(ROOT / 'scripts' / name for name in ('native_spine_assets.py', 'prepare_current_island_npc_views.py', 'home_native_prefab.py', 'home_native_assets.py'))):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        proof = dict(manifest=recovery.apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
            selection=rewrite(selected), resource=RESOURCE, bindings=rewrite(binding.proof), managed_bindings=binding.managed_bindings,
            recovery=recovery.proof, references=refs, staged_outputs=outputs,
            scope='Complete current 5001 root and native entity/display/view hierarchy with original managed references, '
                'model loader, stage view, radar, fade graph and shared original shadow. Scene services remain consuming bindings.')
        (work / RECEIPT.name).write_text(encoded(proof), 'utf8', newline='\n')
        print('Staged complete original monster view:', len(outputs), 'files', flush=True)
    finally: recovery.apk.close()


def verify(proof):
    assert proof['manifest'] == OfficialSource().version == current_version()
    for path, digest in proof['inputs'].items(): assert sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['native_scripts'].values():
        path = ROOT / row['path']; assert sha(path.read_bytes()) == row['sha256'] and sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256'], path


def install(work):
    work = workspace(work); proof = json.loads((work / RECEIPT.name).read_bytes()); verify(proof)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    proof['outputs'] = install_staged_assets(work, work / 'world-monster-view-assets', proof.pop('staged_outputs'), DEST,
        'world-native-monster-view', previous_outputs=previous)
    RECEIPT.write_text(encoded(proof), 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path); parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    if args.workspace: (install if args.install else prepare)(args.workspace)
    elif args.install: parser.error('--install requires --workspace')
    else:
        proof = json.loads(RECEIPT.read_bytes()); verify(proof)
        for path, digest in proof['outputs'].items(): assert sha((ROOT / path).read_bytes()) == digest, path
        print('Current complete original monster view verified')
