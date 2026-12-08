"""Bind executed CRLF tool sources to their exact committed LF representations."""
import json
from pathlib import Path
import subprocess

from official_source import ROOT
from stage_current_map16_configuration import sha, encode


def record():
    folder = ROOT / 'assets/reference/official-map'
    target = folder / 'current-map16-configuration-validation-source-manifest.json'
    original = target.read_bytes()
    proof = json.loads(original)
    native = json.loads((folder / 'current-map16-definition-source-manifest.json').read_bytes())
    assert proof['passed'] and proof['manifest'] == native['manifest']
    assert 'tool_checkout_representations' not in proof
    sources = dict(native['tools'], **proof['fixture_inputs'])
    representations = []
    for name, expected in sorted(sources.items()):
        working = (ROOT / name).read_bytes()
        assert sha(working) == expected
        committed = subprocess.check_output(['git', 'show', ':' + name], cwd=ROOT)
        if working == committed:
            continue
        assert Path(name).suffix in ('.py', '.cs'), 'Resource payload identities must match Git bytes directly'
        assert b'\r\n' not in committed and committed.replace(b'\n', b'\r\n') == working
        representations.append(dict(path=name, executed_sha256=expected, git_sha256=sha(committed),
            reconstruction='Replace each LF in the Git bytes with CRLF; the reconstructed complete hash must equal executed_sha256.'))
    proof['tool_checkout_representations'] = representations
    proof['checkout_identity_postprocessor'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(),
        sha256=sha(Path(__file__).read_bytes()), input_receipt_sha256=sha(original))
    target.write_bytes(encode(proof))
    print('Recorded reversible source checkout identities:', len(representations), flush=True)


if __name__ == '__main__':
    record()
