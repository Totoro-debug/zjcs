"""Preserve the committed LF representation after validated panel component edits."""
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def normalize():
    receipt = ROOT / 'assets/reference/dungeon-ui/current-panel-components-source-manifest.json'
    original = receipt.read_bytes()
    proof = json.loads(original)
    assert proof['validation']['passed'] and 'text_normalization' not in proof
    changes, pending = [], []
    for row in proof['outputs']:
        for suffix, field in (('', 'sha256'), ('.meta', 'meta_sha256')):
            name = row['path'] + suffix
            path = ROOT / name
            raw = path.read_bytes()
            assert sha(raw) == row[field]
            prior = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
            normalized = raw if b'\r\n' in prior else raw.replace(b'\r\n', b'\n')
            changes.append(dict(path=name, tested_sha256=sha(raw), sha256=sha(normalized)))
            pending.append((path, normalized))
            row[field] = sha(normalized)
            if name in proof['inputs'] and raw != normalized:
                assert proof['inputs'][name] == sha(raw)
                proof.setdefault('historical_text_inputs', {})[name] = proof['inputs'][name]
                proof['inputs'][name] = sha(normalized)
    for path, raw in pending:
        path.write_bytes(raw)
    proof['text_normalization'] = dict(generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),
        sha256=sha(Path(__file__).read_bytes())), input_receipt_sha256=sha(original), outputs=changes,
        operation='Retain the already committed line-ending representation. LF assets are exactly the tested payloads with CRLF converted to LF; existing CRLF metadata is preserved. Serialized fields, metadata and resource format are unchanged. Native comparison records retain the tested original hashes.')
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    normalize()
