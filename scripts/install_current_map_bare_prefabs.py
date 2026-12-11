"""Reinstall existing bare map roots from the selected current native export."""
import argparse
from ast import literal_eval
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map_scene_tiles import historical, sha, encode
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents


RECEIPT = 'assets/reference/official-map/current-map-bare-prefabs-source-manifest.json'
TILES = 'assets/reference/official-map/current-map-scene-tiles-source-manifest.json'


def stage(work, removal_path, selection_path):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    targets = [r for r in removal['removal'] if '/NativeScene/Partition/' in r['path'] and r['path'].endswith('_bare.prefab')]
    assert len(targets) == 3
    native = source.prepared_path / 'native-conversion'
    inputs, outputs, staged = {}, [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    receipt_name = (native / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    checkpoint = json.loads(read(receipt_name))
    assert checkpoint['manifest'] == source.version
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    exports = {r['path']: r['sha256'] for r in checkpoint['outputs']}

    def exported(relative):
        raw = read((native / checkpoint['export_directory'] / relative).relative_to(ROOT).as_posix())
        assert sha(raw) == exports[relative], relative
        return raw

    # Scope and current provenance survive the requested deletion in a temporary
    # selection. Historical metadata is used only to retain local asset identity.
    candidates = defaultdict(list)
    for row in selection['covered']:
        path = row['path']
        meta = ROOT / (path + '.meta')
        if not (ROOT / path).is_file() or not meta.is_file():
            continue
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta.read_bytes())
        if guid:
            candidates[guid[1].decode()].append((path, row['proofs']))
    tile_document = json.loads(read(TILES))
    assert tile_document['manifest'] == source.version
    for index, row in enumerate(tile_document['outputs']):
        candidates[row['guid']].append((row['path'], [dict(receipt=TILES, pointer='/outputs/' + str(index), sha256=row['sha256'])]))
    code_guids = {}
    for path in subprocess.check_output(['git', 'ls-files', '-z', 'unity/Assets/Game', 'unity/Packages'], cwd=ROOT).decode().split('\0'):
        if not path.endswith('.cs.meta') or not (ROOT / path).is_file():
            continue
        match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / path).read_bytes())
        if match:
            code_guids[match[1].decode()] = path[:-5]
    dependencies = {}

    def bind(reference):
        guid = reference['guid']
        if guid in dependencies:
            return
        if guid in code_guids:
            path = code_guids[guid]
            assert reference['fileID'] == 11500000
            dependencies[guid] = dict(path=path, sha256=sha(read(path)), meta_sha256=sha(read(path + '.meta')), kind='Existing local MonoScript')
            return
        choices = {path: proofs for path, proofs in candidates[guid]}
        assert len(choices) == 1, ('Current dependency missing or ambiguous', guid, choices)
        path, proofs = next(iter(choices.items()))
        raw, meta = read(path), read(path + '.meta')
        matches = [proof for proof in proofs if proof['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))]
        assert matches, ('Current dependency changed', path)
        proof = matches[0]
        # Resolve the current-only receipt at its actual selection revision,
        # retaining the historical selection solely as an untracked scope file.
        receipt_raw = historical(selection['head'], proof['receipt']) if proof['receipt'] != TILES else read(TILES)
        doc = json.loads(receipt_raw)
        assert doc['manifest'] == source.version
        from inventory_resource_source_versions import records
        assert any(p == path and digest == proof['sha256'] and version == source.version for p, digest, version, _, _ in records(doc)), path
        current_proof = dict(path=proof['receipt'], sha256=sha(receipt_raw), record_pointer=proof.get('pointer', proof.get('record_pointer')))
        if proof['receipt'] != TILES:
            current_proof['revision'] = selection['head']
        dependencies[guid] = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), current_receipt=current_proof)

    with CurrentNativeApk(native, source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint['input_manifest_sha256']
        for row in targets:
            path = row['path']
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != row['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == row['sha256']
            meta = historical(removal['head'], path + '.meta')
            relative = 'ExportedProject/Assets/' + path.split('/NativeScene/', 1)[1]
            current, current_meta = exported(relative), exported(relative + '.meta')
            a = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
            b = documents(current.decode('utf-8-sig').replace('\r\n', '\n'))
            assert a.keys() == b.keys()
            aliases = {}

            def compare(before, after, field):
                if isinstance(before, dict) and isinstance(after, dict):
                    if 'guid' in after:
                        assert before.keys() == after.keys()
                        if after['guid'] in ('0000000000000000e000000000000000', '0000000000000000f000000000000000'):
                            assert before == after
                        else:
                            key = str(after)
                            assert key not in aliases or aliases[key] == before, field
                            aliases[key] = before
                            bind(before)
                        return
                    assert before.keys() == after.keys(), field
                    for key in before:
                        compare(before[key], after[key], field + '/' + key)
                elif isinstance(before, list) and isinstance(after, list):
                    assert len(before) == len(after), field
                    for index, (x, y) in enumerate(zip(before, after)):
                        compare(x, y, field + '/' + str(index))
                else:
                    assert before == after, (field, before, after)

            for pid in a:
                compare(a[pid], b[pid], str(pid))
            text = current.decode('utf-8-sig').replace('\r\n', '\n')

            def remap(match):
                reference = dict(fileID=int(match[1]), guid=match[2], type=int(match[3]))
                target = aliases.get(str(reference), reference)
                return '{fileID: ' + str(target['fileID']) + ', guid: ' + target['guid'] + ', type: ' + str(target['type']) + '}'

            text = re.sub(r'\{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: (\d+)\}', remap, text)
            payload = text.encode()
            assert documents(text) == a, path
            if b'\r\n' in old:
                payload = payload.replace(b'\n', b'\r\n')
            bundle = re.search(rb'(?m)^  assetBundleName: (\S+)', current_meta)[1].decode() + '.bundle'
            root, = [obj for obj in apk.objects(bundle) if obj.type.name == 'GameObject' and obj.peek_name() == Path(path).stem]
            graph = hierarchy(root)
            assert len(graph) == len(b), path
            assert sorted(obj.type.name for obj in graph.values()) == sorted(next(iter(value)) for value in b.values())
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), source=apk.provenance(root),
                exported=dict(path=(native / checkpoint['export_directory'] / relative).relative_to(ROOT).as_posix(), sha256=sha(current)),
                objects=[dict(path_id=str(obj.path_id), type=obj.type.name, object_sha256=sha(obj.get_raw_data())) for obj in graph.values()],
                reference_aliases=[dict(original=literal_eval(key), local=value) for key, value in aliases.items()],
                format='Identical complete serialized hierarchy, fields and local bindings; direct replacement'))
            print('Prepared existing bare map:',path,flush=True)

    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        native_inputs=apk.native_union_identity, export_checkpoint=dict(path=receipt_name, sha256=inputs[receipt_name]),
        inputs=[dict(path=p, sha256=h) for p,h in sorted(inputs.items())], dependencies=dependencies, outputs=outputs,
        operation='Install the three existing bare map roots from current export, retaining established local references'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p:sha(raw) for p,raw in staged.items()})))
    print(json.dumps(dict(prefabs=len(outputs), dependencies=len(dependencies), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage','install'))
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--removal-plan',type=Path)
    parser.add_argument('--selection',type=Path)
    args=parser.parse_args()
    if args.action=='stage':
        stage(args.work.resolve(),args.removal_plan.resolve(),args.selection.resolve())
    else:
        from install_current_map_scene_tiles import install
        install(args.work.resolve())
