"""Bind the existing weekly battle selection to identical current data."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
import prepare_unity_map10_battle_data as battle_data

GENERATOR = ROOT / 'scripts/prepare_unity_weekly_battle_data.py'
DATA = ROOT / 'unity/Assets/Game/Resources/WeeklyChallenges/battle-stages.json'
HISTORY = ROOT / 'assets/reference/weekly-challenges/battle-stages-source-manifest.json'
RECEIPT = ROOT / 'assets/reference/weekly-challenges/current-battle-stages-source-manifest.json'
LOADER = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfflineWeeklyChallengeBattleCatalog.cs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path in (DATA, HISTORY, LOADER):
        relative = path.relative_to(ROOT).as_posix()
        assert relative not in dirty and relative + '.meta' not in dirty, relative
    assert not RECEIPT.exists()
    history, old = json.loads(HISTORY.read_bytes()), json.loads(DATA.read_bytes())
    assert history['manifest'] == old['manifest'] == '884_156692' and history['output']['sha256'] == sha(DATA)
    previous_hash, metadata_hash, history_hash = sha(DATA), sha(Path(str(DATA) + '.meta')), sha(HISTORY)
    source = GENERATOR.read_text(encoding='utf8')
    changes = {
        'source_root = ROOT / ".tools/source-packages/current" / apk.version': 'source_root = apk.source.prepared_path',
        '    weekly_ids = set()': '    existing_void_ids = set(json.loads((ROOT / "unity/Assets/Game/Resources/WeeklyChallenges/battle-stages.json").read_bytes())["voidFissureStageIds"])\n    weekly_ids = set()',
        'weekly_ids.update(int(row["Id"]) for row in rows)': 'weekly_ids.update(int(row["Id"]) for row in rows if int(row["Id"]) in existing_void_ids)',
        '"voidFissureStageIds": sorted(int(row["Id"]) for row in activity_tables["void_fissure"])': '"voidFissureStageIds": sorted(existing_void_ids)',
        'ec_source["sha256"]': 'ec_source.get("raw_sha256", ec_source.get("sha256"))',
        '    receipt_raw = json_bytes(receipt)': '    receipt["formatter_sources"] = apk.source.verify_code_files(sorted(set(formats.sources.values()) | {source_root / "official-code/common-source/Common/PropType.cs"}))\n    receipt_raw = json_bytes(receipt)',
    }
    for before, after in changes.items():
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    namespace = {'__file__': str(GENERATOR), '__name__': 'current_weekly_battle_stage'}
    exec(compile(source, str(GENERATOR), 'exec'), namespace)
    staged, staged_receipt = work / 'battle-stages.json', work / 'source-manifest.json'
    assert not staged.exists() and not staged_receipt.exists()
    namespace.update(OUTPUT=staged, RECEIPT=staged_receipt, write_meta=lambda *_: None)
    battle_data.COMMON_SOURCE = ROOT / '.tools/source-packages/current/official-code/common-source/Common'
    current = namespace['build']()
    proof = json.loads(staged_receipt.read_bytes())
    assert proof['manifest'] == current['manifest'] == '911_156995' and proof['output']['sha256'] == sha(staged)
    assert set(old) == set(current) and all(old[k] == current[k] for k in old if k != 'manifest')
    assert sha(DATA) == previous_hash and sha(Path(str(DATA) + '.meta')) == metadata_hash and sha(HISTORY) == history_hash
    for path, digest in proof['formatter_sources'].items(): assert sha(ROOT / path) == digest, path
    for row in proof['inputs']:
        if 'path' in row and 'sha256' in row: assert sha(ROOT / row['path']) == row['sha256'], row['path']
    raw_loader = LOADER.read_bytes()
    before = b'public const string ExpectedManifest = "884_156692";'
    after = b'public const string ExpectedManifest = "911_156995";'
    assert raw_loader.count(before) == 1
    new_loader = raw_loader.replace(before, after)
    proof['output']['path'] = DATA.relative_to(ROOT).as_posix()
    proof['output']['previous_sha256'] = previous_hash
    proof['output']['meta_sha256'] = metadata_hash
    proof['historical_receipt'] = dict(path=HISTORY.relative_to(ROOT).as_posix(), sha256=history_hash)
    proof['generator'] = dict(path=GENERATOR.relative_to(ROOT).as_posix(), sha256=sha(GENERATOR))
    proof['binding_tool'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__)))
    proof['loader'] = dict(path=LOADER.relative_to(ROOT).as_posix(), previous_sha256=sha(LOADER),
        sha256=hashlib.sha256(new_loader).hexdigest())
    proof['operation'] = 'Reconstruct only the existing weekly stage selection from the current source; all data fields match the installed data, retaining its format, scope and metadata.'
    DATA.write_bytes(staged.read_bytes())
    LOADER.write_bytes(new_loader)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Bound existing weekly battle stages to identical current data.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
