"""Bind the existing partner lifecycle view selection to identical current fields."""
import argparse
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/partner-native-role-views-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-role-views-source-manifest.json'
TARGET = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/role-views.json'
CONSUMER = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattlePartnerNativeModelView.cs'
INVENTORY = 'unity/Assets/Official/Combat/NativePartners/catalog.json'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-role-views-current-source-proof'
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
    assert history['manifest'] == '884_156692'
    previous = {row['path']: row['sha256'] for row in history['outputs']}
    raw, meta = read(TARGET), read(TARGET + '.meta')
    consumer, consumer_meta = read(CONSUMER), read(CONSUMER + '.meta')
    assert sha(raw) == previous[TARGET] and sha(meta) == previous[TARGET + '.meta']
    assert sha(read(INVENTORY)) == history['partner_selection']['sha256']
    old = json.loads(raw)
    assert old['manifest'] == history['manifest'] and set(old) == {'manifest', 'partners'}
    inventory = json.loads((ROOT / INVENTORY).read_bytes())
    assert {(row['npcId'], row['entityId']) for row in old['partners']} == {
        (row['npcId'], row['entityId']) for row in inventory['fighters']}
    groups, pending = {}, {}
    for record in history['original_partner_views']:
        if 'field' in record:
            assert record['field'] not in pending
            pending[record['field']] = record
        else:
            assert 'driver_fields' in record
            identity = int(record['source']['bundle'].rsplit('_', 1)[1].split('.')[0])
            assert identity not in groups
            groups[identity] = (record, pending)
            pending = {}
    assert not pending and len(groups) == len(old['partners']) == 34
    source = OfficialSource()
    assert source.version == '911_156995'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT)))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT))) == record['decoded_sha256']
    schemas = CurrentSchemas(managed)
    observations = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        for role in old['partners']:
            history_driver, history_targets = groups[role['entityId']]
            origin = history_driver['source']
            obj, = [item for item in apk.objects(origin['bundle']) if str(item.path_id) == origin['path_id']]
            fields = schemas.read(obj)
            view, = [entry['data'] for entry in fields['references']['RefIds']
                     if entry['type']['class'] == 'ECFightRoleCharacterView']
            historic_view, = [entry['data'] for entry in history_driver['driver_fields']['references']['RefIds']
                              if entry['type']['class'] == 'ECFightRoleCharacterView']
            assert bool(view['mTryDiePlayableOnStart']) == role['tryOnStart']
            assert view['mGenerateDelayTime'] == role['generateDelayTime']
            assert bool(view['mGeneratePlayableNeedDelay']) == role['generateNeedsDelay']
            assert not view['mDelayVisibilityParts']
            targets = {}
            for field in ('mDiePlayable', 'mDieOnStartPlayable', 'mGeneratePlayable'):
                pointer = view[field]
                assert pointer['m_PathID'] == historic_view[field]['m_PathID']
                if not pointer['m_PathID']:
                    assert not role[field] and field not in history_targets
                    continue
                record = history_targets[field]
                target = PPtr(**pointer, assetsfile=obj.assets_file).deref()
                provenance = apk.provenance(target)
                assert target.type.name == 'GameObject' and str(target.path_id) == record['source']['path_id']
                assert target.read().m_Name == role[field].rsplit('/', 1)[-1]
                assert provenance['bundle'] == record['source']['bundle']
                assert provenance['bundle_hash'] == record['source']['bundle_hash']
                assert sha(target.get_raw_data()) == record['object_sha256']
                targets[field] = dict(source=provenance, sha256=sha(target.get_raw_data()))
            observations.append(dict(npcId=role['npcId'], entityId=role['entityId'],
                                     source=apk.provenance(obj), sha256=sha(obj.get_raw_data()),
                                     fields={key: view[key] for key in ('mTryDiePlayableOnStart', 'mGenerateDelayTime',
                                             'mGeneratePlayableNeedDelay', 'mDelayVisibilityParts')}, targets=targets))
    assert raw.count(b'884_156692') == 1 and consumer.count(b'"884_156692"') == 1
    updated = raw.replace(b'884_156692', source.version.encode())
    updated_consumer = consumer.replace(b'"884_156692"', b'"911_156995"')
    check = json.loads(updated)
    check['manifest'] = old['manifest']
    assert check == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_apk.py', 'scripts/official_source.py', 'scripts/prepare_partner_native_role_views.py',
                 Path(__file__).relative_to(ROOT)):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'role-views.json').write_bytes(updated)
    (folder / 'OfficialBattlePartnerNativeModelView.cs').write_bytes(updated_consumer)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                original_views=observations, schemas=schemas.records, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta)),
                         dict(path=CONSUMER, previous_sha256=sha(consumer), sha256=sha(updated_consumer),
                              meta_sha256=sha(consumer_meta))],
                operation='Compare the 34 existing partner role views and their original lifecycle prefab objects against the current source. Preserve identical configuration and references while synchronizing its version gate.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged 34 identical current partner lifecycle views.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'partner-role-views-current-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        payload = (folder / Path(row['path']).name).read_bytes()
        assert sha(payload) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current partner lifecycle view source versions.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
