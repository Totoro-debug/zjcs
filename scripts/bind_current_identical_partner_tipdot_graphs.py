"""Bind installed partner tip graphs with identical complete current native objects."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


HISTORIES = tuple('assets/reference/' + name + '-source-manifest.json' for name in (
    'partner-card-binding', 'partner-detail-window-native', 'partner-panel-native',
    'partner-profile-native', 'partner-star-god-native'))
TYPES = {'TipDotNodeGraph', 'TipDotGraphNode', 'TipDotGraphConditionNode', 'TipDotGraphDynamicLinkNode'}
RECEIPT = 'assets/reference/current-partner-tipdot-graphs-source-manifest.json'


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, candidates = {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent graph input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    tracked = subprocess.check_output(['git', 'ls-files', '-z', '--', 'unity/Assets/Official/Partners'], cwd=ROOT).decode().split('\0')
    installed = {}
    for name in tracked:
        if '/Graph/' not in name or not name.endswith('.asset.meta'):
            continue
        raw = read(name)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()
        assert guid not in installed, ('Duplicate graph GUID', guid)
        installed[guid] = name[:-5]
    for history_path in HISTORIES:
        history = json.loads(read(history_path))
        expected = history.get('installed_output_sha256', {})
        if not expected:
            assert isinstance(history['installed_root'], str)
            expected = {history['installed_root'] + '/' + k: v for k, v in history['outputs'].items()}
        for key, record in history['objects'].items():
            if record.get('type') not in TYPES:
                continue
            path = installed[record['guid']]
            raw, meta = read(path), read(path + '.meta')
            origin = record['source']
            identity = origin['bundle'], origin['path_id']
            projection = dict(path=path, receipt=history_path, sha256=expected[path], meta_sha256=expected[path + '.meta'])
            row = dict(record=record, paths={path}, history={history_path}, projections=[projection])
            if identity in candidates:
                previous = candidates[identity]
                assert previous['record'] == record, ('Historical graph identity drift', identity)
                previous['paths'].add(path)
                previous['history'].add(history_path)
                previous['projections'].append(projection)
            else:
                candidates[identity] = row
    for candidate in candidates.values():
        for path in candidate['paths']:
            raw, meta = read(path), read(path + '.meta')
            payload_hashes = {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            meta_hashes = {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            matching = [r for r in candidate['projections'] if r['path'] == path
                and r['sha256'] in payload_hashes and r['meta_sha256'] in meta_hashes]
            assert matching, ('Installed graph lacks a matching historical projection and importer', path)
    schemas = CurrentSchemas()
    outputs, objects, bundles = [], {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for (bundle, path_id), candidate in sorted(candidates.items()):
            if bundle not in bundles:
                bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
            obj = bundles[bundle][path_id]
            record = candidate['record']
            assert obj.type.name == 'MonoBehaviour'
            assert sha(obj.get_raw_data()) == record['original_sha256'], ('Changed graph needs replacement', bundle, path_id)
            script = obj.read(check_read=False).m_Script.read()
            full_type = '.'.join(filter(None, [script.m_Namespace, script.m_ClassName]))
            assert full_type == record['type']
            links = []

            def references(value, location=''):
                if isinstance(value, dict):
                    if set(value) == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID']:
                            return
                        target = PPtr(**value, assetsfile=obj.assets_file).deref()
                        origin = apk.provenance(target)
                        if location == '/m_Script':
                            assert target.type.name == 'MonoScript'
                            return
                        linked = (origin['bundle'], origin['path_id'])
                        assert linked in candidates, ('Current graph reference has no installed historical identity', linked)
                        assert sha(target.get_raw_data()) == candidates[linked]['record']['original_sha256'], linked
                        links.append(dict(field=location, bundle=linked[0], path_id=linked[1],
                            installed_guids=[re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(p + '.meta'))[1].decode()
                                for p in sorted(candidates[linked]['paths'])]))
                        return
                    for k, v in value.items():
                        references(v, location + '/' + str(k))
                elif isinstance(value, (list, tuple)):
                    for i, v in enumerate(value):
                        references(v, location + '/' + str(i))

            references(schemas.read(obj))
            native = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=full_type, links=links,
                historical_receipts=sorted(candidate['history']), historical_projections=candidate['projections'])
            objects[bundle + ':' + path_id] = native
            for path in sorted(candidate['paths']):
                raw, meta = read(path), read(path + '.meta')
                outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                    native_object=bundle + ':' + path_id,
                    format='Complete native object bytes and resolved graph dependencies identical; retain historical local projection, managed type aliases, GUID and payload bytes'))
        assert len(outputs) == len({r['path'] for r in outputs})
    for path in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / path).relative_to(ROOT).as_posix())
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('bind_current_identical_partner_tipdot_graphs.py', 'current_native_apk.py',
                 'current_component_schemas.py', 'official_unity_schema.py', 'official_source.py', 'official_bundle_reader.py'):
        read('scripts/' + name)
    for row in outputs:
        inputs.pop(row['path'])
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, native_objects=objects, schemas=schemas.records,
        operation='Bind only already installed partner UI tip graphs. Require complete current native object byte identity, historical installed projection/meta hashes, and every resolved non-script graph reference to reach another identical installed historical object. Keep existing local script/managed type aliases and all payload/importer bytes; runtime code and other resources retain independent provenance. Same contents/format need no Unity runtime validation. No unused graph is converted.')
    (work / 'current-partner-tipdot-graphs.json').write_bytes(encode(receipt))
    (ROOT / RECEIPT).write_bytes(encode(receipt))
    print('Current identical partner tip graphs:', len(outputs), 'native objects:', len(objects), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
