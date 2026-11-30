"""Install the actual-flow-validated current adventure node reward label and retire its predecessor."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from npc_travel_language import language
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import open_current_recovery


def atomic(work, target, raw):
    temporary = work / ('node-reward-install-' + uuid.uuid4().hex)
    temporary.write_bytes(raw)
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(temporary, target)


def body(text, name):
    match = re.search(r'\b' + name + r'\([^)]*\)\s*\{', text)
    if not match: raise ValueError('Missing native method: ' + name)
    start = text.index('{', match.start()); depth = 1; end = start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}'); end += 1
    text = re.sub(r'//[^\n]*', '', text[start:end])
    return re.sub(r'\s+', '', text)


def verify_controllers(work):
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/NpcAdventureNodeRewardItem.cs'
    source.verify_code_files([original])
    port = ROOT / 'unity/Assets/Game/Runtime/Official/DungeonSettlementUI/NpcAdventureNodeRewardItem.cs'
    if body(original.read_text('utf-8-sig'), 'Init') != body(port.read_text('utf-8-sig'), 'Init'):
        raise ValueError('Preserve the complete current native node reward initializer')
    return dict(original=identity(original), port=identity(port), verified_methods=['Init'],
        adaptation='Namespace/type aliases and a read-only serialized-label accessor for the existing local result presenter. Original initializer retained. Existing local reward-value formatting remains explicit.')


def install(work, refresh=False):
    work = work_directory(work); folder = work / 'current-dungeon-node-reward'
    proof_path = folder / 'source-manifest.json'; proof = json.loads(proof_path.read_bytes())
    validation_path = folder / 'validation-inputs.json'; validation = json.loads(validation_path.read_bytes())
    result = work / 'dungeon-node-reward-flow-result.json'; log = work / 'current-node-reward-flow.log'
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256): raise ValueError('Use the selected current official source')
    if validation['source'] != identity(proof_path) or json.loads(result.read_bytes()).get('passed') is not True: raise ValueError('Pass the exact staged native node-reward Home flow first')
    if 'CURRENT_DUNGEON_NODE_REWARD_FLOW_PASSED' not in log.read_text('utf-8-sig'): raise ValueError('Require actual completed native preview lifecycle')
    for row in (proof['generator'], proof['binding_generator'], validation['generator'], validation['runner']): verify_recorded_source(row)
    for row in (validation['compiled_runner'], validation['editor'], validation['editor_template'], *validation['outputs']):
        if identity(ROOT / row['path']) != row: raise ValueError('Changed actual compiled validation input')
    if validation['runner']['sha256'] != validation['compiled_runner']['sha256']: raise ValueError('Compile the exact native runner')
    runtime = []
    for pair in validation['runtime'] + [validation['bindings']]:
        for row in pair.values():
            if identity(ROOT / row['path']) != row: raise ValueError('Changed actual production binding')
        if pair['source']['sha256'] != pair['compiled']['sha256']: raise ValueError('Compile exact production binding bytes')
        runtime.append(pair['source'])
    controllers = verify_controllers(work)
    bindings_path = folder / 'bindings-source-manifest.json'; bindings = json.loads(bindings_path.read_bytes()); row = bindings['output']
    if identity(ROOT / row['staged']['path']) != row['staged'] or identity(ROOT / row['path']) not in (row['previous'], dict(path=row['path'], sha256=row['staged']['sha256'])): raise ValueError('Preserve independently changed binding configuration')
    before, after = (json.loads((ROOT / row[key]['path']).read_bytes()) if key == 'staged' else json.loads((ROOT / row['path']).read_bytes()) for key in ('previous', 'staged'))
    for document in (before, after): document['prefabs'] = [entry for entry in document['prefabs'] if entry['name'] != 'NpcAdventureNodeRewardItem']
    if before != after: raise ValueError('Preserve all other reward bindings')
    old = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/NpcAdventureNodeRewardItem.prefab'
    existing_path = ROOT / 'assets/reference/dungeon-ui/current-node-reward-source-manifest.json'
    previous = json.loads(existing_path.read_bytes()) if refresh else None
    retired = previous['retired'] if refresh else [identity(Path(str(old) + suffix)) for suffix in ('', '.meta')]
    if refresh and any((ROOT / row['path']).exists() for row in retired): raise ValueError('Keep replaced legacy assets deleted')
    for row in proof['outputs']:
        if row['previous'] is not None: raise ValueError('Use the original staged native output')
        if (ROOT / row['path']).exists() and (not refresh or identity(ROOT / row['path']) not in previous['installed_outputs']): raise ValueError('Preserve independently existing current output')
        if identity(ROOT / row['staged']['path']) != row['staged']: raise ValueError('Changed staged native node-reward')
    for row in proof['outputs']:
        if row['path'].endswith('.meta') and identity(ROOT / row['staged']['path'])['sha256'] != next(item['sha256'] for item in retired if item['path'].endswith('.meta')): raise ValueError('Preserve original resource GUID')
    for row in retired: (ROOT / row['path']).unlink(missing_ok=refresh)
    installed = []
    for row in proof['outputs'] + [bindings['output']]:
        target = ROOT / row['path']; atomic(work, target, (ROOT / row['staged']['path']).read_bytes()); installed.append(identity(target))
    installed += [pair['source'] for pair in validation['runtime']]
    target = ROOT / 'assets/reference/dungeon-ui/current-node-reward-source-manifest.json'
    keys = ['PropType.TravelNodeBaseRewardAddCount', 'PropType.TravelNodeBaseRewardAddPercent', 'PropType.TravelNodeExtraRewardAddProbability']
    texts, language_sources = language(keys, source)
    if set(texts) != set(keys): raise ValueError('Resolve all current official node reward templates')
    receipt = dict(localization=dict(texts=texts, sources=language_sources), manifest=source.version, apk_sha256=source.apk_sha256, generator=identity(Path(__file__).resolve()),
        source=identity(proof_path), extraction=proof, controllers=controllers, bindings=identity(bindings_path),
        validation=identity(validation_path), validation_result=identity(result), runtime_log=identity(log),
        rendered=identity(work / 'current-dungeon-node-reward-result.png'), installed_outputs=installed, retired=retired,
        scope='Complete current native adventure node reward hierarchy and original initializer installed at a generic resource address. Serialized text and Sprite bindings retained. Actual Home result presenter rendered configured nonzero additions, omitted them on loss, and recreated them after closing/reopening, with isolated character saves. Existing local reward-value formatting retained. Superseded prefab and metadata deleted without backups.')
    atomic(work, target, (json.dumps(receipt, ensure_ascii=False, indent=2)+'\n').encode())
    changes = {row['path']:row for row in installed}; refreshed = []
    for path in sorted(target.parent.glob('current-*-source-manifest.json')):
        if path == target: continue
        data = json.loads(path.read_bytes()); updated = False
        for key in ('installed_outputs', 'outputs'):
            for row in data.get(key, []):
                current = changes.get(row.get('path'))
                if current and current['sha256'] != row.get('sha256'):
                    row.update(current); data.setdefault('shared_runtime_consumers', {})[row['path']] = target.relative_to(ROOT).as_posix(); updated = True
        if updated:
            atomic(work, path, (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode()); refreshed.append(path.relative_to(ROOT).as_posix())
    controller_path = target.with_name('current-result-window-controller-source-manifest.json')
    controller = json.loads(controller_path.read_bytes())
    controller['native_window'] = identity(target.with_name('current-result-window-source-manifest.json'))
    atomic(work, controller_path, (json.dumps(controller, ensure_ascii=False, indent=2)+'\n').encode())
    if controller_path.relative_to(ROOT).as_posix() not in refreshed:
        refreshed.append(controller_path.relative_to(ROOT).as_posix())
    (work / 'current-node-reward-refreshed-consumers.json').write_bytes((json.dumps(refreshed, indent=2)+'\n').encode())
    print('Installed current native node-reward and removed both superseded files; refreshed', len(refreshed), 'shared consumers.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True, type=Path); parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args(); install(args.work.resolve(), args.refresh)
