"""Bind installed old dungeon outputs to identical authenticated current exports."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from home_native_cache_verification import code_receipt_matches
from official_apk import ROOT
from official_source import OfficialSource

HISTORY = 'assets/reference/dungeon-ui/884_156692/source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-identical-exported-payloads-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def payload(raw):
    # Newline equivalence applies to Unity YAML only, never binary image data.
    return raw.replace(b'\r\n', b'\n') if raw.startswith(b'%YAML') else raw


def bind(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists(), 'Preserve the existing current binding'
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint_raw = checkpoint_path.read_bytes()
    checkpoint = json.loads(checkpoint_raw)
    inventory_path = cache / 'source-manifest.json'
    inventory = json.loads(inventory_path.read_bytes())
    assert inventory['manifest'] == checkpoint['manifest'] == source.version
    assert inventory['apk_sha256'] == source.apk_sha256
    assert checkpoint['input_manifest_sha256'] == sha(inventory_path.read_bytes())
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json',
                                checkpoint['code_manifest_sha256'], source.version)
    exported = {r['path']: r for r in checkpoint['outputs']}
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    wanted = {r['path']: r for r in selection['remaining']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert HISTORY not in dirty
    historical_raw = (ROOT / HISTORY).read_bytes()
    historical = json.loads(historical_raw)
    outputs, pending, inputs = [], [], {}
    for row in historical['outputs']:
        name = row['path']
        if name not in wanted:
            continue
        assert name not in dirty and name + '.meta' not in dirty, ('Concurrent edit', name)
        assert any(r['receipt'] == HISTORY for r in wanted[name]['historical'])
        target, meta = ROOT / name, ROOT / (name + '.meta')
        raw, metadata = target.read_bytes(), meta.read_bytes()
        assert sha(raw) == wanted[name]['sha256']
        if (row['sha256'] not in (sha(raw), sha(payload(raw)))
                or row['meta_sha256'] not in (sha(metadata), sha(metadata.replace(b'\r\n', b'\n')))):
            pending.append(dict(path=name, reason='Installed payload or importer differs from the historical output; preserve separately'))
            continue
        relative = Path(row['source'])
        assert not relative.is_absolute() and '..' not in relative.parts
        exported_name = 'ExportedProject/Assets/' + relative.as_posix()
        native = cache / 'native-export' / exported_name
        if not native.is_file() or exported_name not in exported:
            pending.append(dict(path=name, reason='Current exported object requires source mapping'))
            continue
        current = native.read_bytes()
        assert sha(current) == exported[exported_name]['sha256'], ('Current export changed', exported_name)
        if payload(raw) != payload(current):
            pending.append(dict(path=name, reason='Current payload differs; migrate separately'))
            continue
        inputs[native.relative_to(ROOT).as_posix()] = sha(current)
        outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw),
            meta_sha256=sha(metadata), guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode(),
            current_export=dict(path=native.relative_to(ROOT).as_posix(), sha256=sha(current)),
            historical_receipt=HISTORY, original_path=relative.as_posix(),
            format='Complete identical payload; Unity YAML permits newline differences only. Existing GUID and importer retained.'))
    assert outputs
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert (ROOT / HISTORY).read_bytes() == historical_raw
    assert checkpoint_path.read_bytes() == checkpoint_raw
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        export_checkpoint=dict(path=checkpoint_path.relative_to(ROOT).as_posix(), sha256=sha(checkpoint_raw)),
        input_inventory=dict(path=inventory_path.relative_to(ROOT).as_posix(), sha256=sha(inventory_path.read_bytes())),
        historical=dict(path=HISTORY, sha256=sha(historical_raw)), inputs=inputs, outputs=outputs, pending=pending,
        operation='Compare only existing historical outputs still selected for replacement against individually authenticated files in the selected current native export checkpoint. The checkpoint may be incomplete globally; every selected output must be recorded and match its full SHA256. Complete identical payloads retain their bytes, local GUID and importer. No unused resource conversion or same-format runtime validation. Different and unlocated objects remain pending.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound existing identical current dungeon exports:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
