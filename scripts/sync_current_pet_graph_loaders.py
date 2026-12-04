"""Synchronize graph source guards without relabelling separately migrated pet view data."""
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sync():
    source = OfficialSource()
    receipt = ROOT / 'assets/reference/battle-animation/current-pet-graph-loader-bindings-source-manifest.json'
    assert not receipt.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, writes = {}, [], []
    for kind, name, variable in [('transfer', 'Transfer', 'configuration'), ('follower', 'Follower', 'data')]:
        catalog = 'unity/Assets/Game/Resources/Combat/pet-' + kind + '-graphs.json'
        proof = 'assets/reference/battle-animation/current-pet-' + kind + '-graphs-source-manifest.json'
        path = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattlePet' + name + 'Catalog.cs'
        assert all(p not in dirty for p in (catalog, proof, path, path + '.meta'))
        raw_catalog, raw_proof = (ROOT / catalog).read_bytes(), (ROOT / proof).read_bytes()
        document = json.loads(raw_proof)
        assert json.loads(raw_catalog)['manifest'] == document['manifest'] == source.version
        assert document['apk_sha256'] == source.apk_sha256
        row, = [r for r in document['outputs'] if r['path'] == catalog]
        assert sha(raw_catalog) == row['sha256']
        before = (ROOT / path).read_bytes()
        old = ('graphs?.manifest != ' + variable + '.manifest').encode()
        assert before.count(old) == 1
        after = before.replace(old, ('graphs?.manifest != "' + source.version + '"').encode())
        # The separate model/view configuration retains its own real source guard.
        assert (variable + '?.manifest != "884_156692"').encode() in after
        inputs[catalog], inputs[proof] = sha(raw_catalog), sha(raw_proof)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after),
            meta_sha256=sha((ROOT / (path + '.meta')).read_bytes()),
            scope='Only the migrated graph manifest guard; existing model/view configuration and runtime implementation retain separate provenance'))
        writes.append((path, before, after))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    for path, before, after in writes:
        assert (ROOT / path).read_bytes() == before
    for path, before, after in writes:
        (ROOT / path).write_bytes(after)
    receipt.write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),
            sha256=sha(Path(__file__).read_bytes())),
        operation='Accept the authenticated current graph source independently of the separately sourced existing pet model/view bindings. Preserve all loading, entry-count and binding checks; change only graph manifest expectations. Same graph format requires no runtime validation.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Synchronized current pet graph source guards:', len(outputs), flush=True)


if __name__ == '__main__':
    sync()
