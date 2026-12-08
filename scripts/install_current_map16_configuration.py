"""Replace the installed map16 data using current inputs with the same JSON field format."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from stage_current_map16_configuration import sha, encode
from prepare_mainline_map_definition import compact

RECEIPT = 'assets/reference/official-map/current-map16-definition-source-manifest.json'
HISTORY = 'assets/reference/official-map/map16-definition-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/16/'
VALIDATION = 'assets/reference/official-map/current-map16-configuration-validation-source-manifest.json'


def schema(value, path='', result=None):
    if result is None:
        result = defaultdict(set)
    kind = type(value).__name__
    if path in ('/*/LoStageResultLoEntitySpawnComponent/SpawnActions',
                '/*/StageBehStageComponent/StateMapStageFastForwardTypes',
                '/*/StageBehStageCampComponent/StateMapStageFastForwardTypes'):
        assert value is None or value == [], ('Review populated optional array format', path)
        kind = 'nullable-list'
    elif path == '/TbMapAreaInfo/*/AreaTag':
        assert value is None or isinstance(value, str)
        kind = 'nullable-string'
    result[path].add(kind)
    if isinstance(value, dict):
        for key, child in value.items():
            schema(child, path + '/' + ('*' if str(key).lstrip('-').isdigit() else str(key)), result)
    elif isinstance(value, list):
        for child in value:
            schema(child, path + '/*', result)
    return result


def stage_installation(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    plan = json.loads((work / 'map16-configuration-plan.json').read_bytes())
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['installed']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for name, digest in plan['tools'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for name, digest in plan['original_code'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    historical_raw = (ROOT / HISTORY).read_bytes()
    history = json.loads(historical_raw)
    assert history['manifest'] == '884_156692' and history['mapClassId'] == 16
    recorded = {r['path']: r['sha256'] for r in history['outputs']}
    writes, outputs, formats, metadata = {}, [], [], {}
    for row in plan['outputs']:
        name = row['path']
        assert name not in dirty and name + '.meta' not in dirty
        previous, raw = (ROOT / name).read_bytes(), (work / row['staged']).read_bytes()
        assert sha(previous) == row['previous_sha256'] and sha(raw) == row['sha256']
        assert recorded[name] in (sha(previous), sha(previous.replace(b'\r\n', b'\n')))
        before, current = json.loads(previous), json.loads(raw)
        a, b = schema(before), schema(current)
        changed = a != b
        if changed:
            assert name.endswith('/templates.json'), ('Review additional field format changes', name)
            normalized = deepcopy(current)
            for identity, components in normalized.items():
                for component in ('StageBehStageComponent', 'StageBehStageCampComponent'):
                    fields = components.get(component)
                    if fields is not None and 'StateMapStageFastForwardTypes' not in before[identity].get(component, {}):
                        assert fields.pop('StateMapStageFastForwardTypes') == []
            assert schema(normalized) == a, 'Additional template format changes need separate handling'
        raw = previous if before == current else raw
        writes[name] = raw
        metadata[name + '.meta'] = sha((ROOT / (name + '.meta')).read_bytes())
        outputs.append(dict(path=name, sha256=sha(raw), bytes=len(raw)))
        formats.append(dict(path=name, format_changed=changed,
            previous_schema_sha256=sha(encode({k: sorted(a[k]) for k in sorted(a)})),
            current_schema_sha256=sha(encode({k: sorted(b[k]) for k in sorted(b)}))))
    old_map = (ROOT / (BASE + 'map16.json')).read_bytes()
    old_manifest = (ROOT / (BASE + 'source-manifest.json')).read_bytes()
    old_source = json.loads(old_manifest)
    assert old_source['manifest'] == '884_156692' and old_source['output']['sha256'] == sha(old_map)
    historical_references = []
    for row in old_source['inputs']:
        raw = (ROOT / row['path']).read_bytes()
        if row['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
            assert row['path'] == HISTORY
            revision = 'c0bcf8d89a28e77f8d70f39f0d09a786f1aa20b3'
            original = subprocess.check_output(['git', 'show', revision + ':' + HISTORY], cwd=ROOT)
            assert sha(original) == row['sha256']
            saved = json.loads(original)
            for key in ('manifest', 'mapClassId', 'apk_sha256', 'inputs', 'outputs', 'templates'):
                assert saved[key] == history[key], ('Historical cache relocation changed map source', key)
            historical_references.append(dict(path=HISTORY, revision=revision, sha256=sha(original),
                current_receipt_sha256=sha(raw)))
    for name in (BASE + 'map16.json', BASE + 'source-manifest.json'):
        assert name not in dirty and name + '.meta' not in dirty
        metadata[name + '.meta'] = sha((ROOT / (name + '.meta')).read_bytes())
    tools = dict(plan['tools'])
    for name in ('scripts/install_current_map16_configuration.py', 'scripts/prepare_unity_map16_entity_catalog.py'):
        tools[name] = sha((ROOT / name).read_bytes())
    receipt = dict(format=1, manifest=source.version, mapClassId=16, apk_sha256=source.apk_sha256,
        inputs=plan['inputs'], templates=plan['template_sources'], original_code=plan['original_code'], tools=tools,
        historical_inputs=dict(receipt=HISTORY, sha256=sha(historical_raw), outputs=plan['outputs'],
            runtime_source_references=historical_references),
        outputs=outputs, format_comparison=formats, preserved_metadata=metadata,
        validation_required=any(r['format_changed'] for r in formats), validation_receipt=VALIDATION,
        operation='Replace only the installed map16 navigation, placement, entity, template and table projections. Keep identical navigation bytes and all resource metadata. Record the added template fast-forward field as a format change requiring validation. Nullable strings and existing optional list values retain their declared types. No new art, prefab or map selection is converted.')
    receipt_raw = encode(receipt)
    inputs = [dict(path=RECEIPT, sha256=sha(receipt_raw)), *outputs]
    input_json = compact(inputs)
    definition = json.loads((work / plan['definition']['staged']).read_bytes())
    assert sha(encode(definition)) == plan['definition']['sha256']
    definition['SourceManifestSha256'] = sha(input_json.encode('utf8'))
    assert schema(json.loads(old_map)) == schema(definition), 'Map definition JSON format changed'
    definition_raw = encode(definition)
    manifest_raw = encode(dict(format=1, manifest=source.version, mapClassId=16, inputs=inputs,
        sourceInputsJson=input_json, sourceInputsSha256=sha(input_json.encode('utf8')),
        output=dict(path='map16.json', size=len(definition_raw), sha256=sha(definition_raw))))
    writes.update({RECEIPT: receipt_raw, BASE + 'map16.json': definition_raw, BASE + 'source-manifest.json': manifest_raw})
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
    assert (ROOT / (BASE + 'map16.json')).read_bytes() == old_map
    assert (ROOT / (BASE + 'source-manifest.json')).read_bytes() == old_manifest
    for name, digest in metadata.items():
        assert sha((ROOT / name).read_bytes()) == digest
    staged = []
    for name, raw in writes.items():
        target = work / 'package' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        previous = ROOT / name
        staged.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(previous.read_bytes()) if previous.exists() else None))
    (work / 'map16-installation-plan.json').write_bytes(encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        outputs=staged, metadata=metadata, tools=tools, native_plan_sha256=sha((work / 'map16-configuration-plan.json').read_bytes()))))
    print('Staged current map16 source data and source-hash configuration; template format validation required.', flush=True)


def activate(work):
    source = OfficialSource()
    plan = json.loads((work / 'map16-installation-plan.json').read_bytes())
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert sha((work / 'map16-configuration-plan.json').read_bytes()) == plan['native_plan_sha256']
    result_raw = (work / 'map16-configuration-result.json').read_bytes()
    assert json.loads(result_raw)['passed']
    launch = json.loads((work / 'map16-validation-launch.json').read_text(encoding='utf-8-sig'))
    status = Path(launch['StatusPath']).resolve()
    assert status.parent == work
    state = json.loads(status.read_text(encoding='utf-8-sig'))
    assert state['Phase'] == 'completed' and state['ExitCode'] == 0
    assert state['CurrentDesktop'] == state['Desktop'] == launch['Desktop'] != state['InputDesktop']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for name, digest in plan['tools'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    overlay = json.loads((work / 'map16-validation-overlay.json').read_bytes())
    for name, digest in overlay['fixture_inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for row in plan['outputs']:
        name = row['path']
        assert name not in dirty and name + '.meta' not in dirty
        target = ROOT / name
        assert (sha(target.read_bytes()) if target.exists() else None) == row['previous_sha256']
        assert sha((work / 'package' / name).read_bytes()) == row['sha256']
        if name.startswith('unity/Assets/'):
            tested = Path(overlay['project']) / name.removeprefix('unity/')
            assert sha(tested.read_bytes()) == row['sha256']
    for name, digest in plan['metadata'].items():
        assert sha((ROOT / name).read_bytes()) == digest
    assert not (ROOT / VALIDATION).exists()
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((work / 'package' / row['path']).read_bytes())
    (ROOT / VALIDATION).write_bytes(encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        passed=True, result_sha256=sha(result_raw), fixture_inputs=overlay['fixture_inputs'],
        outputs=[dict(path=r['path'], sha256=r['sha256']) for r in plan['outputs']],
        scope='Actual Unity TextAsset import, production map catalog/provider loading and source-hash verification, and deserialization of the added empty template fast-forward field. Navigation, placement selection and runtime entity projection remain identical. No visual assets or game-save format change; complete map playability is not certified.')))
    print('Installed current map16 configuration after Unity source-format validation.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', action='store_true')
    args = parser.parse_args()
    (activate if args.activate else stage_installation)(args.work.resolve())
