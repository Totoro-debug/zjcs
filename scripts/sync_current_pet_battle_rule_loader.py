"""Update the pet battle data guard after its current table/checksum pair is installed."""
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sync():
    receipt = ROOT / 'assets/reference/battle-rules/current-pet-battle-tables-source-manifest.json'
    raw = receipt.read_bytes()
    proof = json.loads(raw)
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert 'loader_binding' not in proof
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    path = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialCharacterCatalog.BattlePets.cs'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert path not in dirty and path + '.meta' not in dirty
    before = (ROOT / path).read_bytes()
    old = b'Text(payload, "manifest") != "854_156383"'
    assert before.count(old) == 1
    after = before.replace(old, ('Text(payload, "manifest") != "' + source.version + '"').encode())
    proof['loader_binding'] = dict(path=path, previous_sha256=sha(before), sha256=sha(after),
        meta_sha256=sha((ROOT / (path + '.meta')).read_bytes()),
        scope='Only the accepted pet battle rule source marker; retain full checksum validation and all merge logic',
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    assert receipt.read_bytes() == raw and (ROOT / path).read_bytes() == before
    (ROOT / path).write_bytes(after)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Synchronized current pet battle data source guard', flush=True)


if __name__ == '__main__':
    sync()
