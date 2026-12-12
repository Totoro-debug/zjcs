"""Recover the five exact native prefabs referenced by the selected Home graphs."""
from official_source import current_version
import hashlib
import json
from pathlib import Path

from home_native_furniture_builder import install_furniture_bundle
from official_source import OfficialSource, ROOT
from prepare_home_auto_increase_runtime import metadata, method

DEST = ROOT / 'unity/Assets/Official/Home/ActorPlayables'
RECEIPT = ROOT / 'assets/reference/home-actor-playables-native-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Official/HomeActorGraphs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_source():
    """Verify reuse against the selected code without re-exporting unchanged assets."""
    import re
    receipt = json.loads(RECEIPT.read_bytes())
    for relative, expected in dict(receipt['outputs'], **receipt['borrowed_outputs']).items():
        if sha(ROOT / relative) != expected:
            raise ValueError('Native Home playable payload changed: ' + relative)
    source = OfficialSource()
    if source.version != current_version() or receipt['manifest'] != source.version:
        raise ValueError('Verify shared playable code only against the selected native source')
    code = source.prepared_path / 'official-code'
    framework = code / 'game-framework-source/GameFramework'
    paths = [framework / (name+'.cs') for name in ('MyPlayable', 'MyPlayableCenter',
        'MyPlayableSequence', 'ApplyBySource', 'ApplyEnableOnPlay')]
    paths += [code / 'client-source' / (name+'.cs') for name in ('MyPlayableActiveBone', 'MyPlayableFollowBone')]
    receipt['inputs'].update(source.verify_code_files(paths))
    signatures = {
        'MyPlayableSequence': ['protected override void PlayImpl()', 'public override void Stop(bool immediate = false)',
            'protected override void RemoveImpl()', 'protected override bool ProcessFrameImpl(float deltaTime)',
            'protected override bool PostProcessFrameImpl(float deltaTime)', 'protected override void StopImpl()',
            'public override float GetDuration()', 'public override void ResetData()', 'private void InitDataOnPlay()',
            'private void SinglePlay(MyPlayableTimeCfg playable)', 'private void SingleStop(MyPlayableTimeCfg playable, bool immediate)',
            'private void SingleRemvoe(MyPlayableTimeCfg playable)'],
        'ApplyBySource': ['protected override void InitImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr)',
            'protected override void PlayImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr)',
            'private void SetMyApplyComponent(MyPlayable playable, MyPlayableApplyAttribute applyAttr)'],
        'ApplyEnableOnPlay': ['protected override void OnDestroy()',
            'protected override void InitImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr)',
            'protected override void PlayImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr)',
            'private void SetInitBeforeActive(MyPlayable myPlayable)'],
    }
    checks = {}
    for name, members in signatures.items():
        original = (framework / (name+'.cs')).read_text('utf-8-sig')
        runtime = (ROOT / 'unity/Assets/Game/Runtime/Official/StoryPlayables' / (name+'.cs')).read_text('utf-8-sig')
        for signature in members:
            body = re.sub(r'\s+', '', method(original, signature))
            if body != re.sub(r'\s+', '', method(runtime, signature)):
                raise ValueError('Review shared playable logic against the selected source: '+name+'.'+signature)
            checks[name+'.'+signature] = hashlib.sha256(body.encode()).hexdigest()
    for name, historical in [('MyPlayableActiveBone', 'map14-story-attachment-runtime-source-manifest.json'),
            ('MyPlayableFollowBone', 'map14-story-follow-bone-runtime-source-manifest.json')]:
        proof = ROOT / 'assets/reference/official-map' / historical
        prior = json.loads(proof.read_bytes())
        entry, = [entry for entry in prior['inputs'] if entry['path'].startswith('.tools/') and entry['path'].endswith('/'+name+'.cs')]
        if sha(code / 'client-source' / (name+'.cs')) != entry['sha256']:
            raise ValueError('Review the changed current source before reusing '+name)
        receipt['inputs'][proof.relative_to(ROOT).as_posix()] = sha(proof)
        checks[name] = entry['sha256']
    receipt['shared_logic_checks'] = checks
    receipt['inputs'][Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__))
    receipt['validation_inputs'] = {path.relative_to(ROOT).as_posix(): sha(path) for path in (
        ROOT / 'scripts/fixtures/home_actor_playables_validation.cs', ROOT / 'scripts/test_home_actor_playables.ps1')}
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    print('Verified selected shared playable logic:', len(checks), 'checks', flush=True)


def build():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Home actor playables require the selected official source')
    graph_path = ROOT / 'unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json'
    graph_proof = ROOT / 'assets/reference/home-actor-graphs-source-manifest.json'
    proof = json.loads(graph_proof.read_bytes())
    if proof['manifest'] != source.version or proof['outputs'][graph_path.relative_to(ROOT).as_posix()] != sha(graph_path):
        raise ValueError('The selected original Home graph catalog changed')
    resources = {key: value for key, value in json.loads(graph_path.read_bytes())['resources'].items()
        if value['kind'] == 'GameObject'}
    names = sorted(value['name'] for value in resources.values())
    if len(resources) != 5 or len(set(names)) != 5:
        raise ValueError('Review the selected original graph playable references')
    npc_proof = ROOT / 'assets/reference/home-npc-story-playables-source-manifest.json'
    npc = json.loads(npc_proof.read_bytes())
    if npc['manifest'] != source.version:
        raise ValueError('Reuse only the verified current native Home NPC playables')
    for relative, expected in npc['outputs'].items():
        if sha(ROOT / relative) != expected:
            raise ValueError('The shared native NPC playable closure changed: ' + relative)
    borrowed = {}
    for selection in npc['selections']:
        identity = selection['original'].casefold()
        matches = [value for key, value in resources.items() if key.casefold() == identity]
        if len(matches) != 1 or selection['asset']['path'].split('/')[-1] != matches[0]['name']+'.prefab':
            raise ValueError('Native NPC playable source identity differs from the original actor graph')
        borrowed[matches[0]['name']] = selection['pointer']
    if set(borrowed) != {'playable_npc_appear', 'playable_npc_disappear'}:
        raise ValueError('Review the shared Home NPC playable selection')
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    scripts = ROOT / 'unity/Assets/Game/Runtime/Official'
    extra = {
        'GameFramework.MyPlayableSequence': scripts / 'StoryPlayables/MyPlayableSequence.cs',
        'GameFramework.ApplyBySource': scripts / 'StoryPlayables/ApplyBySource.cs',
        'GameFramework.ApplyEnableOnPlay': scripts / 'StoryPlayables/ApplyEnableOnPlay.cs',
        'MyPlayableActiveBone': scripts / 'StoryAttachment/MyPlayableActiveBone.cs',
        'MyPlayableFollowBone': scripts / 'StoryFollowBone/MyPlayableFollowBone.cs',
    }
    receipt = install_furniture_bundle(cache_name='home-actor-playables-native',
        bundle='defaultpackage_assets_prefabs_home_dynamic_playable.bundle',
        prefabs=tuple('Prefabs/Home/Dynamic/Playable/'+name+'.prefab' for name in names if name not in borrowed),
        dest=DEST, receipt_path=RECEIPT, guid_prefix='zjcs:home-actor-playables-native:',
        install_prefix='native-home-actor-playables', script_path=Path(__file__),
        scope='Exact current player particle hierarchies and original playable sequences; the two NPC sequences reuse the verified shared Home NPC closure. Together they bind every GameObject referenced by the Home action graphs.',
        extra_scripts=extra, ensure_cache=True)
    prefabs = {row['name']: row['pointer'] for row in receipt['prefabs']}
    prefabs.update(borrowed)
    if set(prefabs) != set(names):
        raise ValueError('Native graph playable root identities differ')
    catalog = DEST / 'Resources/Home/ActorGraphs/playables.asset'
    script = RUNTIME / 'HomeActorPlayableAssets.cs'
    script_meta = metadata(script)
    import re
    guid = re.search(r'(?m)^guid: ([0-9a-f]{32})$', script_meta.read_text('utf8'))[1]
    lines = ['%YAML 1.1', '%TAG !u! tag:unity3d.com,2011:', '--- !u!114 &11400000', 'MonoBehaviour:',
        '  m_ObjectHideFlags: 0', '  m_CorrespondingSourceObject: {fileID: 0}',
        '  m_PrefabInstance: {fileID: 0}', '  m_PrefabAsset: {fileID: 0}',
        '  m_GameObject: {fileID: 0}', '  m_Enabled: 1', '  m_EditorHideFlags: 0',
        '  m_Script: {fileID: 11500000, guid: '+guid+', type: 3}',
        '  m_Name: OriginalHomeActorPlayables', '  m_EditorClassIdentifier:', '  Prefabs:']
    for identity, value in sorted(resources.items()):
        pointer = prefabs[value['name']]
        lines += ['  - Identity: '+identity, '    Name: '+value['name'],
            '    Prefab: {fileID: '+str(pointer['fileID'])+', guid: '+pointer['guid']+', type: '+str(pointer['type'])+'}']
    catalog.write_text('\n'.join(lines)+'\n', 'utf8', newline='\n')
    for path in (catalog, metadata(catalog)):
        receipt['outputs'][path.relative_to(ROOT).as_posix()] = sha(path)
    parent = catalog.parent
    while parent.is_relative_to(DEST):
        item = metadata(parent, True)
        receipt['outputs'][item.relative_to(ROOT).as_posix()] = sha(item)
        parent = parent.parent
    for path in (graph_path, graph_proof, script, script_meta, npc_proof):
        receipt['inputs'][path.relative_to(ROOT).as_posix()] = sha(path)
    receipt['borrowed_outputs'] = npc['outputs']
    receipt['graph_bindings'] = {key: dict(name=value['name'], pointer=prefabs[value['name']], source=value['source'])
        for key, value in resources.items()}
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    # Retire only this generator's previous unchanged, now-unreferenced payloads.
    # A new closure cannot silently keep a second copy of the shared NPC models.
    retired = set(previous) - set(receipt['outputs'])
    if retired:
        import uuid
        backup = ROOT / 'output/validation' / ('home-actor-playables-retired-'+uuid.uuid4().hex)
        backup.mkdir(parents=True)
        (backup / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
        for relative in sorted(retired):
            path = (ROOT / relative).resolve()
            if not path.is_relative_to(DEST.resolve()) or sha(path) != previous[relative]:
                raise ValueError('Preserve a changed retired actor playable resource: ' + relative)
            target = backup / path.relative_to(DEST.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            path.replace(target)
    record_source()
    print('Bound all five exact graph playable resources:', len(receipt['outputs']), 'files', flush=True)


if __name__ == '__main__':
    build()
