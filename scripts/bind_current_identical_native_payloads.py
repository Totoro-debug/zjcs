"""Bind selected existing historical payloads to byte-identical current exports."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

from home_native_cache_verification import code_receipt_matches
from official_source import ROOT, OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work, selection_path, receipt):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    target = (ROOT / receipt).resolve()
    assert target.is_relative_to(ROOT / 'assets/reference') and not target.exists()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    inventory_path = cache / 'source-manifest.json'
    checkpoint_raw, inventory_raw = checkpoint_path.read_bytes(), inventory_path.read_bytes()
    checkpoint, inventory = json.loads(checkpoint_raw), json.loads(inventory_raw)
    assert checkpoint['manifest'] == inventory['manifest'] == source.version
    assert inventory['apk_sha256'] == source.apk_sha256
    assert checkpoint['input_manifest_sha256'] == sha(inventory_raw)
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    selection_raw = selection_path.read_bytes()
    selection = json.loads(selection_raw)
    assert selection['manifest'] == source.version
    exported = defaultdict(list)
    for row in checkpoint['outputs']:
        name = Path(row['path'])
        assert not name.is_absolute() and '..' not in name.parts
        if name.parts[:2] == ('ExportedProject', 'Assets') and name.suffix != '.meta':
            exported[row['sha256']].append(row)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    outputs, inputs = [], {}
    for row in sorted(selection['remaining'], key=lambda r: (not any(h['manifest'] == '884_156692' for h in r['historical']), r['path'])):
        name = row['path']
        if name in dirty or name + '.meta' in dirty or any(h['receipt'] in dirty for h in row['historical']):
            continue
        path, meta = ROOT / name, ROOT / (name + '.meta')
        assert name.startswith('unity/Assets/') and '..' not in Path(name).parts
        if not path.is_file() or not meta.is_file():
            continue
        raw, metadata = path.read_bytes(), meta.read_bytes()
        if sha(raw) != row['sha256']:
            continue
        normalized = raw.replace(b'\r\n', b'\n') if raw.startswith(b'%YAML') else raw
        candidates = [r for digest in {sha(raw), sha(normalized)} for r in exported.get(digest, [])
                      if Path(r['path']).suffix == path.suffix]
        if not candidates:
            continue
        current = min(candidates, key=lambda r: (Path(r['path']).name != path.name, r['path']))
        native = cache / 'native-export' / current['path']
        native_raw = native.read_bytes()
        assert sha(native_raw) == current['sha256']
        assert raw == native_raw or (raw.startswith(b'%YAML') and native_raw.startswith(b'%YAML')
                                    and normalized == native_raw.replace(b'\r\n', b'\n'))
        for h in row['historical']:
            original = ROOT / h['receipt']
            assert sha(original.read_bytes()) == selection['receipts'][h['receipt']]
            inputs[h['receipt']] = selection['receipts'][h['receipt']]
        inputs[native.relative_to(ROOT).as_posix()] = sha(native_raw)
        outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(metadata),
            current_export=dict(path=native.relative_to(ROOT).as_posix(), sha256=sha(native_raw)),
            historical_receipts=sorted({h['receipt'] for h in row['historical']}),
            format='Complete payload bytes equal; Unity YAML permits newline differences only. Existing importer and GUID retained.'))
    assert outputs, 'No identical selected payloads'
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert checkpoint_path.read_bytes() == checkpoint_raw and inventory_path.read_bytes() == inventory_raw
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, outputs=outputs, inputs=inputs,
        export_checkpoint=dict(path=checkpoint_path.relative_to(ROOT).as_posix(), sha256=sha(checkpoint_raw)),
        input_inventory=dict(path=inventory_path.relative_to(ROOT).as_posix(), sha256=sha(inventory_raw)),
        selection_sha256=sha(selection_raw),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only selected installed historical payloads using complete identical files individually authenticated in the current native export checkpoint. Retain identical bytes, GUIDs and importers. No unused conversion or same-format runtime validation. Dependencies and runtime code have separate provenance; this receipt does not certify their contents or completion of the containing module.')
    target.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound byte-identical current native payloads:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args()
    bind(args.work, args.selection.resolve(), args.receipt)
