"""Recover the current island's original NPC appearance/disappearance prefabs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from native_spine_assets import sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_home_npc_playables import HomeNpcPlayableBinding
from prepare_unity_story_playable_requests import method
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Official/World/Map/10/NativeNpcPlayablesCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-npc-playables-source-manifest.json'
NAMES = ('FeiLe_appear', 'FeiLe_disappear', 'npc_appear', 'npc_disappear')


def verify_shared_bodies(apk):
    """Reuse existing original ports only after comparing their complete bodies."""
    code = apk.source.prepared_path / 'official-code'
    pairs = {
        'MyPlayableAnimator': ('client-source', 'StoryAnimation'),
        'MyPlayableSound': ('client-source', 'StorySounds'),
        'MyPlayableActiveBone': ('client-source', 'StoryAttachment'),
        'MyPlayableFollowBone': ('client-source', 'StoryFollowBone'),
        'ApplyOnStopFadeOut': ('client-source', 'StoryFollowBone'),
        'MyPlayableSequence': ('game-framework-source/GameFramework', 'StoryPlayables'),
        'ApplyBySource': ('game-framework-source/GameFramework', 'StoryPlayables'),
        'ApplyEnableOnPlay': ('game-framework-source/GameFramework', 'StoryPlayables'),
    }
    inputs, records = {}, []
    def tokens(text): return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))
    for name, (area, local) in pairs.items():
        original = code / area / (name + '.cs')
        installed = ROOT / 'unity/Assets/Game/Runtime/Official' / local / (name + '.cs')
        converted, _ = logging_adapter(original.read_text('utf-8-sig'))
        converted = re.sub(r'(?m)^\s*\[Rename\([^\n]+\n', '', converted)
        if name == 'MyPlayableFollowBone':
            converted = converted.replace('[Inject]\n\tprivate IScriptableObjectConfig<MyPlayableConfig> MyPlayableConfig { get; set; }',
                'public MyPlayableConfig MyPlayableConfig { private get; set; }')
            converted = converted.replace('MyPlayableConfig.Value.FollowBoneGridSizeToSize', 'MyPlayableConfig.FollowBoneGridSizeToSize')
        converted = re.sub(r'(TryGetComponent<MySizeCfg>\()ref ', r'\1out ', converted)
        body = method(converted, 'public class ' + name)
        current = method(installed.read_text('utf-8-sig'), 'public class ' + name)
        if tokens(body) != tokens(current):
            raise ValueError('Migrate the changed current original playable body before reuse: ' + name)
        inputs.update(apk.source.verify_code_files([original]))
        inputs[installed.relative_to(ROOT).as_posix()] = sha(installed.read_bytes())
        records.append(dict(type=name, original=original.relative_to(ROOT).as_posix(),
            installed=installed.relative_to(ROOT).as_posix(), body_tokens_sha256=sha(tokens(current).encode())))
    return inputs, records


class IslandNpcPlayableBinding(HomeNpcPlayableBinding):
    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, relative in {
            'ApplyOnStopFadeOut': 'StoryFollowBone/ApplyOnStopFadeOut.cs',
            'MyPlayableAnimator': 'StoryAnimation/MyPlayableAnimator.cs',
            'MyPlayableSound': 'StorySounds/MyPlayableSound.cs',
            'GameFramework.ApplyEnableOnPlay': 'StoryPlayables/ApplyEnableOnPlay.cs',
            'WwiseEventReference': 'ProfessionUI/WwiseEventReference.cs',
        }.items():
            register_script(self, name, official / relative)


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_scenes_main.bundle')
    binding = IslandNpcPlayableBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    shared_inputs, shared_bodies = verify_shared_bodies(apk)
    binding.inputs.update(shared_inputs)
    rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    registry_row, = [row for row in rows if row['path'].endswith('/StoryPlayableRegisterConfig.asset')]
    registry = apk.asset(registry_row['bundle'], '/StoryPlayableRegisterConfig.asset')
    registry_fields = recovery.fields(registry)
    entries = registry_fields['StoryPlayableRegisterItems']['mSerializeBuffer']
    registered = {entry['Key']: entry['Value'] for entry in entries}
    selections = []
    for name in NAMES:
        value = registered[name]
        if value['mTrans']['m_PathID']:
            raise ValueError('Bind the original registry transform')
        row, = [row for row in rows if row['guid'] == value['mProxyRes']['mAssetGuid']]
        if not row['path'].endswith('/Story/NPCAnimator/playable_' + name + '.prefab'):
            raise ValueError('Review the changed original island playable registration')
        selected = binding.bind_prefab(row)
        selected['register_key'] = name
        index, = [i for i, (_, token, _) in enumerate(binding.queue) if token == selected['pointer']['guid']]
        _, token, data = binding.queue[index]
        target = Path('Resources/Map10/Native/NpcPlayables') / ('playable_' + name + '.prefab')
        binding.queue[index] = target, token, data
        selected['resource'] = target.with_suffix('').relative_to('Resources').as_posix()
        selections.append(selected)
        print('Bound original island NPC playable:', name, flush=True)
    config = dict(manifest=apk.version, entries=[dict(key=row['register_key'],
        officialGuid=row['asset']['guid'], resource=row['resource']) for row in selections])
    binding.queue.append((Path('Resources/Map10/Native/NpcPlayables/registry.json'),
        hashlib.md5(b'zjcs:current-island-npc-playable-registry').hexdigest(),
        (json.dumps(config, ensure_ascii=False, indent=2) + '\n').encode()))
    binding.resolve_all()
    staged = work / 'island-npc-playable-assets'
    outputs = write_staged_assets(binding.queue, staged)
    references = verify_staged_asset_references(staged, outputs, binding.script_sources)
    original = apk.source.prepared_path / 'official-code'
    consumed = [original / 'client-source' / (name + '.cs') for name in (
        'MyPlayableAnimator', 'MyPlayableSound', 'MyPlayableActiveBone', 'MyPlayableFollowBone',
        'ApplyOnStopFadeOut', 'StoryPlayableSelect', 'StoryHandleProxy', 'StoryPlayableRegisterConfig')]
    consumed += [original / 'game-framework-source/GameFramework' / (name + '.cs')
        for name in ('MyPlayableSequence', 'ApplyBySource', 'ApplyEnableOnPlay')]
    binding.inputs.update(apk.source.verify_code_files(consumed))
    for path in (Path(__file__), ROOT / 'scripts/prepare_home_npc_playables.py',
                 ROOT / 'scripts/home_native_prefab.py', ROOT / 'scripts/native_spine_assets.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources, shared_bodies=shared_bodies,
        selections=selections, recovery=recovery.proof, resources=binding.proof,
        registry=dict(source=apk.provenance(registry), object_sha256=sha(registry.get_raw_data()), fields=registry_fields),
        staged_outputs=outputs, references=references,
        scope='Complete current original island NPC playable hierarchies and dependency closure. '
              'Map entity bindings, story execution, sound routing and full playthrough require runtime validation.')
    (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    apk.close()
    print('Staged original island NPC playable closure:', len(outputs), 'files', flush=True)


def install(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    proof = json.loads((work / RECEIPT.name).read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Selected island source changed')
    for relative, digest in proof['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('NPC playable input changed: ' + relative)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    proof['outputs'] = install_staged_assets(work, work / 'island-npc-playable-assets',
        proof.pop('staged_outputs'), DEST, 'island-npc-playables', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.workspace)
