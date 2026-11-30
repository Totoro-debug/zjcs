"""Recover source Home NPC environment bindings and original portal sequences."""
import argparse
import hashlib
import json
from pathlib import Path

from UnityPy.classes.PPtr import PPtr
from home_native_assets import install_staged_assets, write_staged_assets
from home_native_prefab import register_script
from native_spine_assets import NativeSpineBinding, guid, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, identity

DEST = ROOT / 'unity/Assets/Official/Home/NpcStoryPlayables'
RECEIPT = ROOT / 'assets/reference/home-npc-story-playables-source-manifest.json'


class HomeNpcPlayableBinding(NativeSpineBinding):
    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, path in {
            'GameFramework.MyPlayableSequence': 'StoryPlayables/MyPlayableSequence.cs',
            'GameFramework.ApplyBySource': 'StoryPlayables/ApplyBySource.cs',
            'MyPlayableFollowBone': 'StoryFollowBone/MyPlayableFollowBone.cs',
            'MyPlayableActiveBone': 'StoryAttachment/MyPlayableActiveBone.cs',
        }.items():
            register_script(self, name, official / path)


def prepare(work):
    work = work.resolve()
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_scenes_main.bundle')
    binding = HomeNpcPlayableBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    records = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    original_sources = set()
    manager, = [obj for obj in recovery.objects if obj.type.name == 'MonoBehaviour'
        and obj.read(check_read=False).m_Script.read().m_ClassName == 'HomeEnvironmentManagerMono']
    fields = recovery.fields(manager)
    environment = dict(source=apk.provenance(manager), object_sha256=sha(manager.get_raw_data()),
        npc=fields['NpcBehaviour'], ancestors=[])
    transform = PPtr(**fields['NpcBehaviour']['Root'], assetsfile=manager.assets_file).deref()
    while transform:
        environment['ancestors'].append(dict(source=apk.provenance(transform), object_sha256=sha(transform.get_raw_data()),
            name=transform.read().m_GameObject.read().m_Name, fields=recovery.fields(transform)))
        parent = transform.read().m_Father
        transform = parent.deref() if parent.path_id else None
    source_path = ROOT / 'unity/Assets/Game/Resources/Home/forced-story-actions.json'
    source = json.loads(source_path.read_bytes())
    binding.inputs[source_path.relative_to(ROOT).as_posix()] = sha(source_path.read_bytes())
    playables = {}
    for graph_id, graph in source['graphs'].items():
        if not any(node['_type'] == 'ActionPlayableNode' for node in graph['nodes'].values()): continue
        graph_row, = [row for row in records if row['guid'] == graph_id]
        graph_obj = apk.asset(graph_row['bundle'], '/' + graph_row['path'].rsplit('/', 1)[-1])
        for reference in recovery.fields(graph_obj)['nodes']:
            node = PPtr(**reference, assetsfile=graph_obj.assets_file).deref()
            if node.read(check_read=False).m_Script.read().m_ClassName != 'ActionPlayableNode': continue
            prefab = PPtr(**recovery.fields(node)['PlayablePrefab'], assetsfile=node.assets_file).deref()
            key = identity(prefab)
            playables.setdefault(key, dict(root=prefab, bindings=[]))['bindings'].append(dict(
                graph_guid=graph_id, source=apk.provenance(node), object_sha256=sha(node.get_raw_data())))
    selections = []
    for key, playable in playables.items():
        prefab = playable['root']
        name = prefab.read().m_Name
        if name not in ('playable_npc_appear', 'playable_npc_disappear'):
            raise ValueError('Bind additional original Home NPC action playable: ' + name)
        matches = []
        for row in records:
            if not row['path'].endswith('/' + name + '.prefab'): continue
            roots = [ptr.deref() for path, ptr in apk.container(row['bundle'])
                if path.casefold() == row['path'].casefold() and ptr.deref().type.name == 'GameObject']
            if len(roots) == 1 and identity(roots[0]) == key: matches.append(row)
        row, = matches
        selected = binding.bind_prefab(row)
        selected['action_bindings'] = playable['bindings']
        # Runtime lookup addresses select original interactive prefabs.
        index, = [index for index, (_, token, _) in enumerate(binding.queue) if token == selected['pointer']['guid']]
        _, token, payload = binding.queue[index]
        binding.queue[index] = Path('Resources/Home/NpcStoryPlayables') / (name + '.prefab'), token, payload
        selected['resource'] = 'Home/NpcStoryPlayables/' + name
        selections.append(selected)
    binding.resolve_all()
    remap = {token: hashlib.md5(('zjcs:home-npc-playables:' + apk.version + ':' + token).encode()).hexdigest()
        for _, token, _ in binding.queue}
    def rewrite(value):
        if isinstance(value, dict):
            return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str)
                else rewrite(item) for key, item in value.items()}
        if isinstance(value, list): return [rewrite(item) for item in value]
        return value
    binding.queue = [(path, remap[token], rewrite(payload)) for path, token, payload in binding.queue]
    selections, binding.proof = rewrite(selections), rewrite(binding.proof)
    staged = work / 'home-npc-playable-assets'
    outputs = write_staged_assets(binding.queue, staged)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    original = ROOT / '.tools/source-packages/current' / apk.version / 'official-code/client-source'
    original_sources.update(original / filename for filename in (
        'HomeEnvironmentManagerMono.cs', 'Home/HomeNpcBehaviour.cs', 'Home.ActorBehaviour/ActionPlayableNode.cs',
        'Home.ActorBehaviour/ActionPlayAnimationNode.cs', 'Home.ActorBehaviour/HomeActorMoveRuntime.cs',
        'MyPlayableFollowBone.cs', 'MyPlayableActiveBone.cs'))
    original_sources.update(original.parent / 'game-framework-source/GameFramework' / filename
        for filename in ('MyPlayableSequence.cs', 'ApplyBySource.cs'))
    binding.inputs.update(apk.source.verify_code_files(sorted(original_sources)))
    installed = install_staged_assets(work, staged, outputs, DEST, 'home-npc-story-playables', previous_outputs=previous)
    for path in (Path(__file__), ROOT / 'scripts/native_spine_assets.py', ROOT / 'scripts/home_native_prefab.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
        environment=environment, selections=selections, recovery=recovery.proof, resources=binding.proof,
        outputs=installed, scope='Complete original Home NPC appear/disappear sequence and particle hierarchy, plus original actor parent transforms and scale. Shared playable execution and formal Home story integration require runtime validation.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    apk.close()
    print('Bound original Home NPC portal sequences:', len(installed), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
