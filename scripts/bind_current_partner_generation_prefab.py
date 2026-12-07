"""Bind the installed partner generation prefab to its identical current bundle."""
import argparse
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/partner-native-role-views-source-manifest.json'
VIEWS = 'assets/reference/battle-animation/current-partner-role-views-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-generation-prefab-source-manifest.json'
PREFAB = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/RoleGraphs/Prefabs/Playables/EC/Battle/Monster/playable_10608_generate.prefab'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-generation-prefab-current-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    views = json.loads(read(VIEWS))
    assert history['manifest'] == '884_156692' and views['manifest'] == '911_156995'
    expected = {row['path']: row['sha256'] for row in history['outputs']}
    assert sha(read(PREFAB)) == expected[PREFAB] and sha(read(PREFAB + '.meta')) == expected[PREFAB + '.meta']
    original, = history['originals']
    assert original['id'] == 'generate' and original['original_game_object_name'] == 'playable_10608_generate'
    old_source = original['source']
    source = OfficialSource()
    assert source.version == '911_156995'
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        obj, = [item for item in apk.objects(old_source['bundle']) if str(item.path_id) == old_source['path_id']]
        current = apk.provenance(obj)
        assert obj.type.name == 'GameObject' and obj.read().m_Name == original['original_game_object_name']
        assert current['bundle_hash'] == old_source['bundle_hash']
        assert current.get('bundle_sha256', current.get('raw_sha256')) == old_source['bundle_sha256']
        assert current.get('bundle_size', current.get('raw_size')) == old_source['bundle_size']
        assert sha(obj.get_raw_data()) == original['original_game_object_sha256']
        targets = [row['targets']['mGeneratePlayable'] for row in views['original_views']
                   if 'mGeneratePlayable' in row['targets']]
        assert targets and all(row['source']['bundle_hash'] == current['bundle_hash']
                               and row['source']['path_id'] == old_source['path_id']
                               and row['sha256'] == original['original_game_object_sha256'] for row in targets)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_partner_native_role_views.py', Path(__file__).relative_to(ROOT)):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                historical_source=old_source, current_source=current, native_object_sha256=sha(obj.get_raw_data()),
                installed_prefab=dict(path=PREFAB, sha256=expected[PREFAB], meta_sha256=expected[PREFAB + '.meta']),
                format_changed=False, operation='Bind the used partner generation prefab to the byte-identical current official bundle and its existing role view references; preserve the converted prefab and GUID.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged identical partner generation prefab source.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-generation-prefab-current-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Recorded identical current partner generation prefab source.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
