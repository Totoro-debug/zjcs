"""Bind the existing SuiMo tracks and complete local graph from authenticated raw input."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess

import UnityPy

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_map14_unchanged_entity_timelines import BASE, FIELDS, HISTORY, NATIVE
from bind_current_materials import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/official-map/current-map14-suimo-tracks-source-manifest.json'
BUNDLE = 'defaultpackage_share_c1ac95acfee50e28ab9ed5989714e14e.bundle'


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    def authenticated(path, expected):
        raw = read(path)
        assert expected in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}, ('Historical conversion input changed', path)
        return json.loads(raw)

    history = json.loads(read(HISTORY))
    field_input, = [r for r in history['dependencies'] if r['path'] == FIELDS]
    field_receipt = authenticated(FIELDS, field_input['sha256'])
    source_input, = [r for r in field_receipt['inputs'] if r['path'].endswith('/entity-timelines.json')]
    timelines = authenticated(source_input['path'], source_input['sha256'])
    native = json.loads(read(NATIVE))
    bundle, = [r for r in native['inputs'] if r['name'] == BUNDLE]
    raw = read((work / (bundle['raw_md5'] + '.bundle')).relative_to(ROOT).as_posix())
    assert sha(raw) == bundle['raw_sha256']
    environment = UnityPy.load(Apk.decode(raw))
    old = {(o.assets_file.name.lower(), o.path_id): o for o in environment.objects}
    timeline, = [r for r in timelines['timelines'] if r['asset']['fields']['m_Name'] == 'SuiMo_StoryShow05']
    root = timeline['asset']
    typed = {(r['cab'].lower(), int(r['path_id'])): r for r in [root, *timeline['objects']]}
    groups = defaultdict(list)
    installed = {r['path']: r for r in history['outputs']}
    for row in field_receipt['bindings']:
        path = BASE + row['path'].split('/ExportedProject/Assets/')[1]
        if row['cab'] == root['cab'].lower() and path in installed and Path(path).suffix != '.anim':
            groups[path].append(row)
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    for name, row in code['assemblies'].items():
        assert sha(read((source.prepared_path / 'native-conversion/inputs/Managed' / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    graph, outputs = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        new = {(o.assets_file.name.lower(), o.path_id): o for o in apk.objects(BUNDLE)}
        queue, checked = [(root['cab'].lower(), int(root['path_id']))], set()
        while queue:
            key = queue.pop()
            if key in checked:
                continue
            checked.add(key)
            before, after = old[key], new[key]
            assert before.type.name == after.type.name
            assert before.get_raw_data() == after.get_raw_data(), ('Changed complete object', key)
            fields = schemas.read(after) if after.type.name == 'MonoBehaviour' else after.read_typetree(check_read=True)
            old_external = [x.path for x in before.assets_file.externals]
            new_external = [x.path for x in after.assets_file.externals]
            assert canonical(fields, old_external) == canonical(fields, new_external), ('Pointer target changed', key)
            if key in typed:
                assert sha(before.get_raw_data()) == typed[key]['payload_sha256']
                assert canonical(fields, new_external) == canonical(typed[key]['fields'], old_external)
            references = []
            for ref in pointers(fields):
                if ref['m_FileID'] == 0:
                    queue.append((key[0], ref['m_PathID']))
                else:
                    references.append(dict(cab=new_external[ref['m_FileID'] - 1], path_id=str(ref['m_PathID'])))
            graph.append(dict(cab=key[0], path_id=str(key[1]), type=after.type.name,
                source=apk.provenance(after), object_sha256=sha(after.get_raw_data()),
                external_references=references))
        assert set(typed) <= checked
        for path, rows in sorted(groups.items()):
            payload, meta = read(path), read(path + '.meta')
            assert installed[path]['sha256'] in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}
            assert installed[path + '.meta']['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            docs = documents(payload.decode('utf-8-sig').replace('\r\n', '\n'))
            assert set(docs) - {100100000} == {r['fileId'] for r in rows}
            assert all((r['cab'], r['path_id']) in checked for r in rows)
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                historical_bindings=rows, native_objects=[dict(cab=r['cab'], path_id=str(r['path_id'])) for r in rows]))
    assert len(outputs) == 9
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        generator_sha256=sha(Path(__file__).read_bytes()), outputs=outputs, local_graph=graph,
        schemas=schemas.records,
        operation='Bind only the existing SuiMo StoryShow05 Timeline and eight installed track/clip assets. Recover the authenticated historical raw bundle and exact native export mapping. Traverse every local pointer from the Timeline root, including animation and script dependencies, requiring complete original-object byte equality and unchanged typed external targets; all retained track/clip fields also equal the authenticated original projection. Every local serialized subasset in each output has an exact native mapping. Preserve same-format payloads, GUIDs, IDs, timing and importer settings without unused conversion or runtime validation. External dependency payloads, actors, audio, localization and script implementations retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound SuiMo existing Timeline/track files:', len(outputs), 'complete local graph objects:', len(graph), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
