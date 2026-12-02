"""Bind existing material payloads only after comparing current fields and resolved references."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from bind_current_material_fields import compare
from bind_current_weapon_materials import material
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_key(source):
    return source.get('bundle', Path(source.get('input', '')).name), str(source['path_id'])


def bind(work, destination):
    work, destination = work.resolve(), destination.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert (destination.is_relative_to((ROOT / 'assets/reference').resolve()) or destination.is_relative_to(work)) and not destination.exists()
    source = OfficialSource()
    candidates = json.loads((work / 'current-material-field-candidates.json').read_bytes())
    names = json.loads((work / 'current-material-name-candidates.json').read_bytes())
    online_names = {name for name, rows in names['current'].items()
        if any(r['source'].get('origin') == 'official_cdn' for r in rows)}
    history = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    bank = json.loads((work / 'material-dependency-source-candidates.json').read_bytes())['mapped']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, cache, read_cache = {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent dependency change', name)
        if name not in read_cache:
            raw = (ROOT / name).read_bytes()
            inputs[name] = sha(raw)
            read_cache[name] = raw
        return read_cache[name]

    def document(name):
        if name not in cache:
            cache[name] = json.loads(read(name))
        return cache[name]

    # Prefer a current binding when an earlier receipt uses a retired source
    # alias. Ambiguous identities are excluded instead of guessed from names.
    guids, ownership, conflicts = {}, {}, []
    for guid, rows in bank.items():
        current = [r for r in rows if r['current']]
        eligible = current or rows
        identities = {source_key(r['source']) for r in eligible}
        if len(identities) != 1:
            conflicts.append(guid)
            continue
        row = sorted(eligible, key=lambda r: (r['receipt'], r['path']))[0]
        ownership[guid] = row
        bundle, pid = next(iter(identities))
        guids[guid] = dict(source=dict(bundle=bundle, path_id=pid))

    def dependency(guid):
        row = ownership[guid]
        name = row['receipt']
        assert inputs.get(name, sha(read(name))) == row['receipt_sha256'], name
        original = pointer(document(name), row['pointer'])
        assert original['source'] == row['source'], (name, row['pointer'])
        path = row['path']
        values = [original.get('path'), original.get('output')]
        if isinstance(original.get('output'), dict):
            values.append(original['output'].get('path'))
        assert original.get('guid') == guid or any(isinstance(v, str) and
            (path == v.replace('\\', '/') or path.endswith('/' + v.replace('\\', '/').removeprefix('Assets/'))) for v in values)
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256'], path
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == guid
        if path.endswith(('.shader', '.shadergraph')):
            local_id = 4800000
        elif path.endswith('.png'):
            local_id = 2800000
        else:
            header = re.search(rb'(?m)^--- !u!\d+ &(-?\d+)', raw)
            assert header is not None, ('Unmapped dependency format', path)
            local_id = int(header[1])
        return row, local_id

    outputs, pending = [], list(candidates['pending'])
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for ordinal, (path, choices) in enumerate(candidates['matched'].items(), 1):
            if names['existing'][path] in online_names:
                choices = [r for r in choices if r['source'].get('origin') == 'official_cdn']
                if not choices:
                    pending.append(dict(path=path, reason='Current online same-name material fields differ; do not bind an APK fallback'))
                    continue
            if path not in history:
                pending.append(dict(path=path, reason='Installed history requires recovery'))
                continue
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent material change'))
                continue
            previous = history[path]
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            assert sha(raw) == previous['previous_sha256'] and sha(meta) == previous['meta_sha256'], path
            for original in previous['historical']:
                assert pointer(document(original['receipt']), original['pointer']) == original['sha256']
                assert original['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
            installed = material(raw)
            last_error = None
            for current in sorted(choices, key=lambda r: (r['source'].get('origin') != 'official_cdn', r['cab'], r['path_id'])):
                try:
                    apk.load(canonical_bundle_name(apk.cabs[current['cab']], apk.index))
                    obj = apk.env.get_cab(current['cab']).objects[int(current['path_id'])]
                    assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == current['object_sha256']
                    references = []
                    compare(obj.read_typetree(check_read=True), installed, obj, apk, guids, references, 'Material')
                    dependencies = []
                    for ref in references:
                        row, local_id = dependency(ref['pointer']['guid'])
                        assert ref['pointer']['fileID'] == local_id, ('Installed dependency local ID differs', row['path'])
                        dependencies.append(dict(field=ref['field'], pointer=ref['pointer'], source=ref['source'],
                            path=row['path'], receipt=row['receipt'], record_pointer=row['pointer']))
                    outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                        source=apk.provenance(obj), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                        historical=previous['historical'], references=dependencies,
                        format='Existing Material class 21 fields, Float32 values, keywords, property maps and resolved reference IDs retained'))
                    break
                except (AssertionError, ValueError, KeyError, FileNotFoundError) as error:
                    last_error = type(error).__name__ + ': ' + str(error)
            else:
                pending.append(dict(path=path, reason=last_error))
            if ordinal % 100 == 0:
                print('Existing materials:', ordinal, 'bound', len(outputs), 'pending', len(pending), flush=True)
            if len(apk.loaded) > 100:
                apk.loaded.clear(); apk.env.files.clear(); apk.env.cabs.clear()
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name in ('scripts/bind_current_existing_material_payloads.py', 'scripts/bind_current_material_fields.py',
                 'scripts/bind_current_weapon_materials.py', 'scripts/current_native_apk.py', 'scripts/refresh_current_existing_sprites.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, ambiguous_dependency_guids=conflicts,
        operation='Bind only existing historically recorded Material payloads whose complete current native fields and resolved Shader/Texture identities match. Compare Float32 values and all property maps; normalize known editor defaults only for comparison. Dependency file IDs must match actual installed native objects. Prefer current online same-name objects; never fall back to an APK copy when only that copy retains old material fields. Preserve existing bytes, GUIDs, paths and formats without conversion or runtime validation. Equal complete content is the binding; no unproved historical consumer identity is inferred from a material name. Dependency payloads retain their own source receipts; pending materials and other consumer assets are not certified.')
    assert not destination.exists()
    destination.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound existing current material payloads:', len(outputs), 'pending', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    bind(args.work, args.destination)
