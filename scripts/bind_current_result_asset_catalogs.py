"""Bind existing arena/demon result audio events and reference directories to current resources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_pointer_adapter_catalogs import SYSTEM_FIELDS
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/current-result-asset-catalogs-source-manifest.json'
AUDIO = 'assets/reference/current-existing-native-audio-source-manifest.json'
FONT = 'assets/reference/current-existing-font-copies-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, cache, dependencies, outputs, inline = {}, {}, {}, [], {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    for name in (AUDIO, FONT):
        raw = read(name)
        document = json.loads(raw)
        assert document['manifest'] == source.version and document['apk_sha256'] == source.apk_sha256
        selection['receipts'][name] = sha(raw)
        for path, digest, version, pointer, meta in records(document):
            if version == source.version:
                covered.setdefault(path, []).append(dict(receipt=name, pointer=pointer, manifest=version, sha256=digest, meta_sha256=meta))
    audio = json.loads(read(AUDIO))

    def dependency(ref):
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
        name, = lookup[ref['guid']]
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        if name in inline:
            assert sha(raw) == inline[name]['sha256'] and sha(meta) == inline[name]['meta_sha256']
            return name
        selected = None
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in cache:
                encoded = read(owner)
                assert sha(encoded) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(encoded)))
            assert (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in cache[owner]
            if row.get('meta_sha256'):
                assert sha(meta) == row['meta_sha256']
            selected = row
            break
        assert selected, ('No complete current resource output', name)
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        else:
            assert ref['fileID'] == (8300000 if name.endswith(('.wav', '.ogg')) else 4900000)
        dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected)
        return name

    def installed(name):
        raw, meta = read(name), read(name + '.meta')
        history = remaining[name]['historical']
        assert any(row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))} for row in history)
        for row in history:
            document = json.loads(read(row['receipt']))
            assert (name, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(document))
        docs = documents(raw.decode('utf-8-sig'))
        assert list(docs) == [11400000]
        body = docs[11400000]['MonoBehaviour']
        script, = lookup[body['m_Script']['guid']]
        read(script)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == body['m_Script']['guid']
        return body, dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), historical=history, script=script)

    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        events = {str(obj.path_id): obj for obj in apk.objects('defaultpackage_assets_wwise_scriptableobjects_event.bundle')}
        for module_name in ('ArenaResult', 'DemonResult'):
            prefix = 'unity/Assets/Official/Combat/' + module_name + '/Resources/Combat/' + module_name + '/'
            history_name = 'assets/reference/' + ('arena' if module_name == 'ArenaResult' else 'demon') + '-result-native-source-manifest.json'
            history_raw = read(history_name)
            history = json.loads(history_raw)
            module_index, module = next((i, row) for i, row in enumerate(audio['modules']) if row['conversion']['path'] == history_name)
            assert module['conversion']['sha256'] in {sha(history_raw), sha(history_raw.replace(b'\r\n', b'\n'))}
            body, output = installed(prefix + 'audio.asset')
            assert set(body) - SYSTEM_FIELDS == {'Events'}
            old_by_id = {row['event']['id']: (key, row) for key, row in history['audio'].items()}
            assert [row['EventId'] for row in body['Events']] == sorted(old_by_id)
            bindings = {row['event_id']: (i, row) for i, row in enumerate(module['bindings'])}
            proof_events = []
            for row in body['Events']:
                key, old = old_by_id[row['EventId']]
                native = events[key.rsplit(':', 1)[1]]
                assert sha(native.get_raw_data()) == old['original_sha256']
                assert schemas.read(native) == old['event']
                clip_path = None
                if row['Clip']['fileID']:
                    clip_path = dependency(row['Clip'])
                    binding_index, current = bindings[row['EventId']]
                    assert clip_path in current['outputs'] and current['historical_object'] == key
                    assert sha(read(clip_path)) == old['output_sha256']
                if module_name == 'ArenaResult':
                    # All arena actions share the identical current complete bank,
                    # including the stop-only event which produces no PCM output.
                    assert any(binding['bank_id'] == old['bank']['id'] and binding['bank_byte_identical'] and
                               binding['bank_sha256'] == old['bank']['sha256'] for binding in module['bindings'])
                    actions = old['source_actions']
                    stops = [action for action in actions if action['kind'] == 258]
                    play = next((action for action in actions if action['kind'] == 1027), None)
                    assert row['TargetIds'] == old['target_ids']
                    assert row['StopTargetIds'] == [action['target'] for action in stops]
                    assert row['StopSeconds'] == [action['seconds'] for action in stops]
                    assert row['StopCurves'] == [action['curve'] for action in stops]
                    assert row['FadeInSeconds'] == (play['seconds'] if play else 0)
                    assert row['FadeInCurve'] == (play['curve'] if play else 1)
                else:
                    assert set(row) == {'EventId', 'Clip'}
                proof_events.append(dict(event_id=row['EventId'], source=apk.provenance(native),
                    object_sha256=sha(native.get_raw_data()), clip=clip_path,
                    current_audio_module=module_index, historical_event=key, actions=old.get('source_actions')))
            output['events'] = proof_events
            inline[output['path']] = output
            outputs.append(output)
            body, output = installed(prefix + 'catalog.asset')
            def visit(value):
                if isinstance(value, dict):
                    assert set(value) == {'fileID', 'guid', 'type'}
                    return dependency(value)
                assert isinstance(value, list)
                return [visit(child) for child in value]
            output['bindings'] = {key: visit(value) for key, value in body.items() if key not in SYSTEM_FIELDS}
            outputs.append(output)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_pointer_adapter_catalogs.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), format_changed=False,
        operation='Bind only existing arena/demon result audio and asset catalogs. Verify every current native event, PCM binding and the arena stop/fade/target settings against its unchanged complete bank. Result references, including private fonts, point to complete current installed outputs. Retain original directory bytes, native event IDs, ordered actions, GUIDs and adapters. Same content and format: no unused conversion or additional runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound four existing result audio and asset catalogs.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
