"""Stage current data for the already authorized NPC Adventure battle scope."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
import prepare_unity_map10_battle_data as battle_data

ORIGINAL = ROOT / 'scripts/prepare_unity_npc_adventure_battle_data.py'
DATA = ROOT / 'unity/Assets/Game/Resources/NpcAdventure/battle-stages.json'
HISTORY = ROOT / 'assets/reference/npc-adventure/battle-stages-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert DATA.relative_to(ROOT).as_posix() not in dirty and HISTORY.relative_to(ROOT).as_posix() not in dirty
    history = json.loads(HISTORY.read_bytes())
    assert history['manifest'] == '884_156692' and history['output']['sha256'] == sha(DATA)
    source = ORIGINAL.read_text(encoding='utf8')
    changes = {
        'if apk.version != "884_156692":': 'if apk.version != "911_156995":',
        'source_root = ROOT / ".tools/source-packages/current" / apk.version': 'source_root = apk.source.prepared_path',
        '    receipt_raw = json_bytes(receipt)':
            '    receipt["formatter_sources"] = apk.source.verify_code_files(sorted(set(formats.sources.values()) | {source_root / "official-code/common-source/Common/PropType.cs"}))\n    receipt_raw = json_bytes(receipt)',
    }
    for before, after in changes.items():
        assert source.count(before) == 1
        source = source.replace(before, after)
    namespace = {'__file__': str(ORIGINAL), '__name__': 'current_npc_adventure_stage'}
    exec(compile(source, str(ORIGINAL), 'exec'), namespace)
    staged, evidence = work / 'battle-stages.json', work / 'source-manifest.json'
    assert not staged.exists() and not evidence.exists()
    namespace.update(OUTPUT=staged, SOURCE_RECEIPT=evidence, RESOURCE_RECEIPT=work / 'resource-manifest.json',
        write_meta=lambda *_: None)
    battle_data.COMMON_SOURCE = ROOT / '.tools/source-packages/current/official-code/common-source/Common'
    receipt = namespace['build']()
    assert receipt['manifest'] == '911_156995' and sha(staged) == receipt['output']['sha256']
    old, new = json.loads(DATA.read_bytes()), json.loads(staged.read_bytes())
    assert set(old) == set(new) and old['manifest'] == '884_156692' and new['manifest'] == '911_156995'
    assert all(old[key] == new[key] for key in old if key not in ('manifest', 'levelNumbers'))
    assert len(old['levelNumbers']) == len(new['levelNumbers']) == 1
    previous, current = old['levelNumbers'][0], new['levelNumbers'][0]
    assert set(previous) == set(current) == {'id', 'values'} and previous['id'] == current['id']
    assert len(current['values']) >= len(previous['values']) and current['values'][:len(previous['values'])] == previous['values']
    assert all(isinstance(x, (int, float)) for x in current['values'])
    receipt['original_generator'] = dict(path=ORIGINAL.relative_to(ROOT).as_posix(), sha256=sha(ORIGINAL))
    receipt['stage_tool'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__)))
    receipt['previous'] = dict(path=DATA.relative_to(ROOT).as_posix(), sha256=sha(DATA),
        meta_sha256=sha(Path(str(DATA) + '.meta')), historical_receipt=HISTORY.relative_to(ROOT).as_posix(),
        historical_receipt_sha256=sha(HISTORY))
    receipt['output']['staged_path'] = receipt['output']['path']
    receipt['output']['path'] = DATA.relative_to(ROOT).as_posix()
    receipt['comparison'] = dict(unchanged='All authorized stages, scenes, rosters, arrays, rules and stage IDs',
        level_number_id=current['id'], previous_length=len(previous['values']), current_length=len(current['values']),
        format='Same fields and value types; existing level-number prefix is unchanged')
    evidence.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Staged current NPC Adventure battle data:', receipt['comparison'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
