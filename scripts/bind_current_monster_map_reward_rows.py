"""Bind existing map-specific monster reward rows to the current table."""
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Game/Resources/World/Mainline/monster-reward-inputs.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialMainlineMonsterRewardCatalog.cs'
RECEIPT = 'assets/reference/official-map/current-monster-map-reward-rows-source-manifest.json'
RULE_IDS = (8, 16, 26, 35, 82, 726, 739, 749)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', LOADER): assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    raw, loader = (ROOT / DATA).read_bytes(), (ROOT / LOADER).read_bytes()
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    old = json.loads(raw)
    assert old['manifest'] == '884_156692'
    previous = [row for row in old['rewardRules'] if row['Id'] in RULE_IDS]
    keys = {(row['Id'], row['Order']) for row in previous}
    assert len(keys) == len(previous) and {row['Id'] for row in previous} == set(RULE_IDS)
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        obj = apk.asset('config_luban', '/reward_rule.g.bytes')
        payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        current = json.loads(json.dumps(constructors.table(payload, 'TbRewardRuleInfo'), ensure_ascii=False))
        selected = [dict(row, HasCondition=row['Condition'] is not None)
                    for row in current if (row['Id'], row['Order']) in keys]
        assert selected == previous
        omitted = [row for row in current if row['Id'] in RULE_IDS and (row['Id'], row['Order']) not in keys]
        assert len(omitted) == len(RULE_IDS) * 2
        assert all(row['Condition']['_type'] == 'MapGroupLocationCondition'
                   and row['Condition']['MapGroupId'] in (25, 26) for row in omitted)
        code = apk.source.prepared_path / 'official-code'
        paths = []
        for name, content in constructors.sources.items():
            if not content: continue
            candidates = (code / 'common-source/Common' / (name + '.cs'),
                          code / 'common-source/Common.LubanGen' / (name + '.cs'))
            if name in ('Pos2d', 'Vector2', 'Vector3'): candidates = candidates[1:]
            paths.append(next(path for path in candidates if path.is_file()))
        verified_code = apk.source.verify_code_files(sorted(set(paths)))
        apk_hash, provenance = apk.source.apk_sha256, apk.provenance(obj)
    assert (ROOT / DATA).read_bytes() == raw and (ROOT / LOADER).read_bytes() == loader
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash,
             'source': {'constructor': 'TbRewardRuleInfo', 'source': provenance,
                        'payload_sha256': sha(payload)},
             'official_code': verified_code, 'rule_ids': list(RULE_IDS),
             'selected_rows': len(selected), 'unconverted_map_groups': [25, 26],
             'loader': {'path': LOADER, 'sha256': sha(loader)},
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Verify existing map-specific reward rows against the current source. Do not introduce rows for unimplemented map groups; other changed reward rules remain separately maintained.',
             'output': {'path': DATA, 'sha256': sha(raw), 'meta_sha256': meta}}
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound existing map-specific monster reward rows to the current source.')


if __name__ == '__main__':
    bind()
