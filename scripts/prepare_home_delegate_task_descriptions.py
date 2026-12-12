"""Extract current delegate descriptions and bind native instance text queries."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from npc_travel_language import language

DATA = ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-data.json'
WORDS = DATA.with_name('home-delegate-task-texts.json')
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeDelegateTaskDescriptions.cs'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-descriptions-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    data = json.loads(DATA.read_text('utf8'))
    if data['manifest'] != source.version or source.version != current_version():
        raise ValueError('Review delegate description definitions for the selected source')
    proof_path = ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json'
    proof = json.loads(proof_path.read_text('utf8'))
    if proof['output'] != dict(path=DATA.relative_to(ROOT).as_posix(), sha256=sha(DATA.read_bytes())):
        raise ValueError('Original delegate definitions changed')
    keys = {'condition_Common_jump'}
    for task in data['tasks']:
        keys.update((f'task_{task["ClassId"]}_desc', f'task_{task["ClassId"]}_progress'))
        finish = task['FinishCondition']
        if finish['_type'] == 'HandInItemCondition':
            keys.update(f'item_{id}_name' for id in (finish['Items'] or {}))
        elif finish['_type'] == 'GameMonsterDestroyCondition':
            keys.update(f'monster_{id}' for id in (finish['MonsterIds'] or []))
        else:
            raise ValueError('Review expanded delegate description type: ' + finish['_type'])
    texts, provenance = language(keys, source)
    if keys - texts.keys():
        raise ValueError('Original delegate language is absent: ' + repr(sorted(keys - texts.keys())[:20]))
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / name for name in (
        'client-source/ClientHandInItemCondition.cs', 'client-source/ClientGameMonsterDestroyCondition.cs',
        'client-source/BaseTaskListLiteItem.cs',
        'common-source/Common/HandInItemCondition.cs', 'common-source/Common/GameMonsterDestroyCondition.cs',
        'common-source/Common/ICondition.cs', 'common-source/Common/ConditionTextUtils.cs',
        'common-source/Common/ConditionTextProcessor.cs', 'common-source/Common/TextUnchangedProcessor.cs',
        'common-source/Common/LanguageUtils.cs')])
    for path in (Path(__file__), DATA, proof_path, ROOT / 'scripts/npc_travel_language.py', ROOT / 'scripts/official_source.py',
                 ROOT / 'scripts/fixtures/home_delegate_task_detail_profile_validation.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {WORDS: (json.dumps(dict(manifest=source.version, texts=dict(sorted(texts.items()))), ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf8')}
    for path in (WORDS, RUNTIME):
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(
            ('zjcs:home-delegate-task-descriptions:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest() + '\n').encode('utf8')
    hashes = {path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()}
    hashes[RUNTIME.relative_to(ROOT).as_posix()] = sha(RUNTIME.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, language=provenance, outputs=hashes,
        scope='Original description/progress/name text for every selected delegate definition and the default native row navigation caption; original first-target formatting, inventory display clamp, committed-instance progress, culture arguments and condition color marker. The actual native task player reads these methods directly; no reward generation or transactions.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for path, raw in outputs.items():
            if path.read_bytes() != raw:
                raise ValueError('Original delegate text binding changed: ' + str(path))
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Original delegate text provenance changed')
    else:
        for path, raw in outputs.items():
            path.write_bytes(raw)
        RECEIPT.write_bytes(receipt)
    print('HOME_DELEGATE_TASK_DESCRIPTIONS_VERIFIED', flush=True)
