"""Bind both installed activity rank configurations to current official tables."""
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors

RECEIPT = 'assets/reference/daily-challenges/current-activity-rank-configuration-source-manifest.json'
HISTORY = {
    'Activity': 'assets/reference/daily-challenges/activity-page-native-source-manifest.json',
    'Rank': 'assets/reference/daily-challenges/activity-rank-native-source-manifest.json',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    decoder = Constructors(source.prepared_path / 'official-code')
    decoded, origins = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for name, table_type in (('game_settings', 'TbGameSettings'), ('rule_tip', 'TbRuleTipInfo')):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            cached = (source.prepared_path / 'official-data' / (name + '.g.bytes')).relative_to(ROOT).as_posix()
            assert read(cached) == raw
            decoded[name] = decoder.table(raw, table_type)
            origins[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
    rules = []
    for key in ('ActivityDomainBoss', 'SecretAreaTop'):
        orders = sorted(r['Order'] for r in decoded['rule_tip'] if r['RuleKey'] == key)
        assert orders and orders[0] == 0 and len(orders) == len(set(orders))
        rules.append(dict(Key=key, TitleKey='rule_tip_' + key + '_0',
            TipKeys=['rule_tip_' + key + '_' + str(order) for order in orders[1:]]))
    projection = dict(ShowPlayerCountLimit=decoded['game_settings']['TopPanelShowPlayerCountLimit'], Rules=rules)
    outputs = []
    for group, receipt in HISTORY.items():
        history = json.loads(read(receipt))
        assert history['manifest'] == '884_156692'
        path = f'unity/Assets/Official/DailyChallenges/UI/{group}/Resources/DailyChallenges/{group}/config.json'
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == history['installed'][path]
        assert sha(meta) == history['installed'][path + '.meta']
        assert json.loads(raw) == projection
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), historical_receipt=receipt))
    code_paths = []
    for name, body in decoder.sources.items():
        if not body:
            continue
        path = decoder.source_root / (name + '.cs')
        if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = decoder.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        code_paths.append(path)
    code_inputs = source.verify_code_files(code_paths)
    for path in ('scripts/bind_current_884_activity_rank_configuration.py', 'scripts/official_tables.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in {**inputs, **code_inputs}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        original_tables=origins, code_inputs=code_inputs, outputs=outputs,
        operation='Bind the two existing 884 activity/rank configuration projections to complete current official settings and rule-tip inputs decoded by current generated constructors. Full projected values match; preserve both existing JSON files, importers, GUIDs and selected rules. Texts and prefabs retain independent source records.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing 884 activity/rank configurations:', len(outputs), flush=True)


if __name__ == '__main__':
    main()
