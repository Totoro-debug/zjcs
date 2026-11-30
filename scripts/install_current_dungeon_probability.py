"""Install the actual-flow-validated current native probability attachment and retire its predecessor."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import open_current_recovery


def atomic(work, target, raw):
    temporary = work / ('probability-install-' + uuid.uuid4().hex)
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
    base = source.prepared_path / 'official-code'
    original = [base / 'client-source' / (name + '.cs') for name in
        ('ItemIconAttachmentCell', 'MultiLanguageTransformControler')]
    original += [base / 'launch-source' / (name + '.cs') for name in ('LanguageGroup', 'LanguageGroupConfig')]
    source.verify_code_files(original)
    ports = [ROOT / 'unity/Assets/Game/Runtime/Official' / path for path in
        ('ProfessionUI/ItemIconAttachmentCell.cs', 'HomeTaskUI/MultiLanguageTransformControler.cs')]
    comparisons = []
    for original_path, port, methods in zip(original, ports, (
        ('OnGameObjectPoolClear', 'OnGameObjectPoolReset'),
        ('Equals', 'Awake', 'OnEnable', 'OnDisable', 'OnLanguageChanged', 'GetCurrentTransform', 'Refresh', 'ApplyTransform'))):
        left = original_path.read_text('utf-8-sig').replace('LanguageGroupConfig.Value.GetLanguageGroupByType(', 'GetLanguageGroup(').replace('LanguageGroup languageGroupByType', 'int languageGroupByType')
        right = port.read_text('utf-8-sig')
        for method in methods:
            if body(left, method) != body(right, method): raise ValueError('Changed current native probability method: ' + method)
        comparisons.append(dict(original=identity(original_path), port=identity(port), verified_methods=methods,
            adaptation='Existing namespace and injected local language provider; original method bodies retained. Enum serialization uses its original integer values.'))
    recovery, _ = open_current_recovery(work)
    try:
        entries = read_asset_manifest(source.manifest_bytes('DefaultPackage', recovery.apk.archive))
        row, = [row for row in entries if row['path'].endswith('/LanguageGroupConfig.asset')]
        obj = recovery.apk.asset(row['bundle'], row['path']); fields = recovery.fields(obj)
        mapping = fields['LanguageGroupMappingDict']['mSerializeBuffer']
        groups = [entry['Key'] for entry in mapping if 0 in entry['Value']]
        if groups != [0]: raise ValueError('Review current zh_CN language group before binding')
        configuration = dict(source=recovery.apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), fields=fields)
    finally:
        recovery.apk.close()
    return dict(code=[identity(path) for path in original], comparisons=comparisons, configuration=configuration)


def install(work):
    work = work_directory(work); folder = work / 'current-dungeon-probability'
    proof_path = folder / 'source-manifest.json'; proof = json.loads(proof_path.read_bytes())
    validation_path = folder / 'validation-inputs.json'; validation = json.loads(validation_path.read_bytes())
    result = work / 'dungeon-probability-flow-result.json'; log = work / 'current-probability-flow.log'
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256): raise ValueError('Use the selected current official source')
    if validation['source'] != identity(proof_path) or json.loads(result.read_bytes()).get('passed') is not True: raise ValueError('Pass the exact staged native probability Home flow first')
    if 'CURRENT_DUNGEON_PROBABILITY_FLOW_PASSED' not in log.read_text('utf-8-sig'): raise ValueError('Require actual completed native preview lifecycle')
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
    if identity(ROOT / row['path']) != row['previous'] or identity(ROOT / row['staged']['path']) != row['staged']: raise ValueError('Preserve independently changed binding configuration')
    before, after = (json.loads((ROOT / row[key]['path']).read_bytes()) if key == 'staged' else json.loads((ROOT / row['path']).read_bytes()) for key in ('previous', 'staged'))
    for document in (before, after): document['prefabs'] = [entry for entry in document['prefabs'] if entry['name'] != 'ProbabilityGo']
    if before != after: raise ValueError('Preserve all other reward bindings')
    old = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/ProbabilityGo.prefab'
    retired = [identity(Path(str(old) + suffix)) for suffix in ('', '.meta')]
    for row in proof['outputs']:
        if row['previous'] is not None or (ROOT / row['path']).exists(): raise ValueError('Preserve independently existing current output')
        if identity(ROOT / row['staged']['path']) != row['staged']: raise ValueError('Changed staged native probability')
    for row in proof['outputs']:
        if row['path'].endswith('.meta') and (ROOT / row['staged']['path']).read_bytes() != Path(str(old)+'.meta').read_bytes(): raise ValueError('Preserve original resource GUID')
    for row in retired: (ROOT / row['path']).unlink()
    installed = []
    for row in proof['outputs'] + [bindings['output']]:
        target = ROOT / row['path']; atomic(work, target, (ROOT / row['staged']['path']).read_bytes()); installed.append(identity(target))
    installed += [pair['source'] for pair in validation['runtime']]
    target = ROOT / 'assets/reference/dungeon-ui/current-probability-source-manifest.json'
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, generator=identity(Path(__file__).resolve()),
        source=identity(proof_path), extraction=proof, controllers=controllers, bindings=identity(bindings_path),
        validation=identity(validation_path), validation_result=identity(result), runtime_log=identity(log),
        rendered=identity(work / 'current-dungeon-probability-detail.png'), installed_outputs=installed, retired=retired,
        scope='Complete current native probability attachment installed at a generic resource address. Original layer, language transform, localized text and Sprite bindings retained. Actual Home detail reward preview, activation, pool callbacks, close and reopen passed with isolated character saves. Superseded prefab and metadata deleted without backups.')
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
    (work / 'current-probability-refreshed-consumers.json').write_bytes((json.dumps(refreshed, indent=2)+'\n').encode())
    print('Installed current native probability and removed both superseded files; refreshed', len(refreshed), 'shared consumers.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work.resolve())
