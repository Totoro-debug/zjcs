"""Retain existing map UI clips only when every possible native input is unchanged."""
import argparse
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/official-map/current-map-ui-animation-inputs-source-manifest.json'


def bind(work, *, recovered_inputs=False):
    receipt_path = RECEIPT.replace('animation-inputs-', 'animation-recovered-inputs-') if recovered_inputs else RECEIPT
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / receipt_path).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, snapshots, selected = {}, [], []

    def read(path):
        assert path == 'scripts/bind_current_map_ui_animations.py' or path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    for snapshot in json.loads((work / 'map-ui-animation-snapshots.json').read_bytes()):
        receipt = json.loads(read(snapshot['receipt']))
        assert any(r.get('path') == snapshot['path'] and r['sha256'] == snapshot['sha256'] for r in receipt['inputs'])
        original = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + snapshot['path']])
        assert sha(original) == snapshot['sha256']
        data = json.loads(original)
        records = []
        for i, component in enumerate(data['components']):
            for j, clip in enumerate(component.get('fields', {}).get('clips', [])):
                if 'source' in clip:
                    records.append(dict(component=component, clip=clip,
                        pointer='/components/' + str(i) + '/fields/clips/' + str(j)))
        for output in receipt['outputs']:
            path = output.get('path', '')
            if not path.endswith('.anim') or not path.startswith('unity/Assets/Game/Resources/Map' + str(snapshot['map']) + '/UI/'):
                continue
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw.replace(b'\r\n', b'\n')) == output['sha256']
            meta_sha = output.get('meta_sha256') or next(r['sha256'] for r in receipt['outputs'] if r['path'] == path + '.meta')
            assert sha(meta.replace(b'\r\n', b'\n')) == meta_sha
            docs = documents(raw.decode())
            assert list(docs) == [7400000]
            name = docs[7400000]['AnimationClip']['m_Name']
            equivalents = []
            if snapshot['map'] == 14 and name.startswith('Native-'):
                aliases = set()
                for other_map in (12, 13):
                    other_path = path.replace('/Map14/', '/Map' + str(other_map) + '/')
                    prior, = [r for r in selected if r['path'] == other_path]
                    other_raw = read(other_path)
                    assert sha(other_raw) == prior['sha256']
                    other_docs = documents(other_raw.decode())
                    other_body = other_docs[7400000]['AnimationClip']
                    if dict(docs[7400000]['AnimationClip'], m_Name=other_body['m_Name']) == other_body:
                        aliases.add(other_body['m_Name'])
                        equivalents.append(dict(path=other_path, sha256=sha(other_raw),
                            historical_receipt=prior['historical_receipt'], original_name=other_body['m_Name']))
                assert len(aliases) == 1, ('Recover the historical generated clip name', path)
                name, = aliases
            matches = []
            for record in records:
                component, clip = record['component'], record['clip']
                if component['type'] == 'PopupWindow':
                    filename = (component['panel'] + '-' if component['panel'].startswith('LostGoddessResult') else '') + clip['name']
                    if path.rsplit('/', 1)[-1] == filename + '.anim':
                        matches.append(record)
                elif component['type'].startswith('Native') and clip['name'] == name and ('/Native-' in path):
                    matches.append(record)
            selected.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                historical_receipt=snapshot['receipt'], historical_ui=snapshot, candidates=matches,
                consumer_name_equivalents=equivalents))
        snapshots.append(snapshot)

    if recovered_inputs:
        previous = json.loads(read(RECEIPT))
        assert previous['manifest'] == source.version and previous['apk_sha256'] == source.apk_sha256
        wanted = {r['path'] for r in previous['pending']}
        selected = [r for r in selected if r['path'] in wanted]

    native, loaded, outputs, pending = {}, {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for row in selected:
            proof_ids, reason = [], None
            if not row['candidates']:
                reason = 'Recover the exact imported clip consumer mapping'
            for candidate in row['candidates']:
                old = candidate['clip']['source']
                key = old['bundle'] + ':' + str(old['path_id'])
                if key not in native:
                    cache_path = '.tools/source-packages/cloud/DefaultPackage/' + old['bundle_hash'] + '.bundle'
                    try:
                        assert (ROOT / cache_path).is_file(), 'Historical raw input requires recovery'
                        raw = read(cache_path)
                        assert sha(raw) == old.get('raw_sha256', old.get('bundle_sha256'))
                        if cache_path not in loaded:
                            env = UnityPy.load(Apk.decode(raw))
                            loaded[cache_path] = {str(o.path_id): o for o in env.objects}
                        before = loaded[cache_path][str(old['path_id'])]
                        choices = [o for o in apk.objects(old['bundle']) if o.type.name == 'AnimationClip' and str(o.path_id) == str(old['path_id'])]
                        assert len(choices) == 1, 'Recover current native clip relocation'
                        after, = choices
                        assert before.type.name == after.type.name == 'AnimationClip'
                        assert before.read().m_Name == candidate['clip'].get('nativeName', candidate['clip']['name'])
                        assert before.get_raw_data() == after.get_raw_data(), 'Current complete clip bytes differ'
                        external = [e.path for e in after.assets_file.externals]
                        old_external = [e.path for e in before.assets_file.externals]
                        fields = before.read_typetree(check_read=True)
                        assert fields == after.read_typetree(check_read=True)
                        references = []

                        def used_references(value, field=''):
                            if isinstance(value, dict):
                                if value.keys() == {'m_FileID', 'm_PathID'}:
                                    if value['m_PathID']:
                                        file_id = value['m_FileID']
                                        previous_cab = old_external[file_id - 1] if file_id else before.assets_file.name
                                        current_cab = external[file_id - 1] if file_id else after.assets_file.name
                                        assert previous_cab == current_cab, ('Current used clip reference differs', field)
                                        references.append(dict(field=field, cab=current_cab, file_id=file_id, path_id=str(value['m_PathID'])))
                                else:
                                    for k, v in value.items():
                                        used_references(v, field + '/' + k)
                            elif isinstance(value, list):
                                for i, v in enumerate(value):
                                    used_references(v, field + '/' + str(i))

                        if recovered_inputs:
                            used_references(fields)
                        else:
                            assert old_external == external, 'Current clip external table differs'
                        native[key] = dict(unchanged=True, source=apk.provenance(after), historical_source=old,
                            historical_raw=cache_path, object_sha256=sha(after.get_raw_data()), external_table=external,
                            historical_external_table=old_external, used_reference_comparison=recovered_inputs, references=references)
                    except (AssertionError, KeyError, ValueError) as error:
                        native[key] = dict(unchanged=False, historical_source=old, reason=str(error))
                if not native[key]['unchanged']:
                    reason = native[key]['reason']
                proof_ids.append(dict(native_proof=key, historical_ui_pointer=candidate['pointer']))
            row.pop('candidates')
            if reason:
                pending.append(dict(path=row['path'], reason=reason, candidate_inputs=proof_ids))
            else:
                outputs.append(dict(**row, candidate_inputs=proof_ids,
                    format='Identical complete original clip data and actual used external references; existing imported clip format, consumer adaptation, bytes, GUID and local ID retained'))
    finish(inputs, snapshots, native, outputs, pending, source, read, receipt_path)


def finish(inputs, snapshots, native, outputs, pending, source, read, receipt_path):
    for path in ('scripts/bind_current_map_ui_animations.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
            'scripts/prepare_current_partner_native.py', 'scripts/prepare_unity_map11_ui.py',
            'unity/Assets/Game/Editor/OfficialMap11UiTools.cs', 'unity/Assets/Game/Editor/OfficialMap11UiTools.Animation.cs'):
        read(path)
    assert outputs
    for row in outputs:
        inputs.pop(row['path'])
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_ui_snapshots=snapshots, native_clips=native, outputs=outputs, pending=pending,
        operation='Recover the exact historical UI inputs from Git and authenticate their recorded raw official bundles. Compare each complete native AnimationClip byte, full typed fields and ordered external table against the current selected source. Recovered-input mode allows unused external-table changes only after explicitly comparing every non-null typed pointer CAB/PID. Map popup filenames by the existing importer; for generated Native clips require all source-name consumer candidates to pass. Retain existing imported payloads only; preserve original consumer adaptations and reference identities. Same format, no runtime validation. Other UI data and runtime code are separate scopes.')
    (ROOT / receipt_path).write_bytes(encode(result))
    print('Retained existing current map UI animations:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--recovered-inputs', action='store_true')
    args = parser.parse_args()
    bind(args.work.resolve(), recovered_inputs=args.recovered_inputs)
