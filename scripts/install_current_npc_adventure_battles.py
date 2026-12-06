"""Install the same-format current data for existing NPC Adventure battles."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_npc_adventure_battles import DATA, HISTORY

RESOURCE_RECEIPT = ROOT / 'unity/Assets/Game/Resources/NpcAdventure/battle-stages-source-manifest.json'
SOURCE_RECEIPT = ROOT / 'assets/reference/npc-adventure/current-battle-stages-source-manifest.json'
LOADER = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialNpcAdventureBattleCatalog.cs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    proof = json.loads((work / 'source-manifest.json').read_bytes())
    staged = work / 'battle-stages.json'
    assert proof['manifest'] == '911_156995' and proof['output']['sha256'] == sha(staged)
    assert proof['previous']['path'] == DATA.relative_to(ROOT).as_posix()
    assert proof['previous']['sha256'] == sha(DATA) and proof['previous']['meta_sha256'] == sha(Path(str(DATA) + '.meta'))
    assert proof['previous']['historical_receipt_sha256'] == sha(HISTORY)
    assert proof['original_generator']['sha256'] == sha(ROOT / proof['original_generator']['path'])
    assert proof['stage_tool']['sha256'] == sha(ROOT / proof['stage_tool']['path'])
    for path, digest in proof['formatter_sources'].items():
        assert sha(ROOT / path) == digest, path
    for row in proof['inputs']:
        if 'path' in row and 'sha256' in row:
            assert sha(ROOT / row['path']) == row['sha256'], row['path']
    old, new = json.loads(DATA.read_bytes()), json.loads(staged.read_bytes())
    assert set(old) == set(new) and all(old[k] == new[k] for k in old if k not in ('manifest', 'levelNumbers'))
    a, b = old['levelNumbers'], new['levelNumbers']
    assert len(a) == len(b) == 1 and a[0]['id'] == b[0]['id']
    assert set(a[0]) == set(b[0]) == {'id', 'values'} and b[0]['values'][:len(a[0]['values'])] == a[0]['values']
    assert old['manifest'] == '884_156692' and new['manifest'] == '911_156995'
    assert not SOURCE_RECEIPT.exists()
    paths = [p.relative_to(ROOT).as_posix() for p in (DATA, RESOURCE_RECEIPT, LOADER)]
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert not any(p in dirty or p + '.meta' in dirty for p in paths)
    old_resource_receipt = json.loads(RESOURCE_RECEIPT.read_bytes())
    assert old_resource_receipt['manifest'] == '884_156692' and old_resource_receipt['output']['sha256'] == sha(DATA)
    raw = LOADER.read_bytes()
    before = b'private const string ExpectedManifest = "884_156692";'
    after = b'private const string ExpectedManifest = "911_156995";'
    assert raw.count(before) == 1
    updated = raw.replace(before, after)
    proof['output'].pop('staged_path')
    proof['output']['meta_sha256'] = sha(Path(str(DATA) + '.meta'))
    proof['loader'] = dict(path=LOADER.relative_to(ROOT).as_posix(), previous_sha256=sha(LOADER),
        sha256=hashlib.sha256(updated).hexdigest())
    proof['installer'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__)))
    proof['operation'] = 'Update the existing authorized battle projection from the fixed source, preserving the data format and all installed stage selections.'
    receipt = (json.dumps(proof, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf8')
    DATA.write_bytes(staged.read_bytes())
    RESOURCE_RECEIPT.write_bytes(receipt)
    LOADER.write_bytes(updated)
    SOURCE_RECEIPT.write_bytes(receipt)
    print('Installed current NPC Adventure battle data and updated the existing source binding.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
