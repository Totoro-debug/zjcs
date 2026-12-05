"""Refresh installed pet follower/transfer field projections from current native views."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def object_path(transform):
    parts = []
    seen = set()
    while True:
        key = transform.assets_file.name, transform.path_id
        assert key not in seen, 'Cyclic native transform hierarchy'
        seen.add(key)
        fields = transform.read()
        parts.insert(0, fields.m_GameObject.read().m_Name)
        if not fields.m_Father.path_id:
            return '/'.join(parts[1:])
        transform = fields.m_Father.deref()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    receipt = 'assets/reference/battle-animation/current-pet-view-configurations-source-manifest.json'
    assert not (ROOT / receipt).exists()
    source = OfficialSource()
    inputs, previous, configs, graphs = {}, {}, {}, {}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(name):
        assert name not in dirty, ('Concurrent pet configuration input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    for kind in ('follower', 'transfer'):
        name = 'unity/Assets/Game/Resources/Combat/pet-' + kind + 's.json'
        previous[name] = read(name)
        configs[kind] = json.loads(previous[name])
        assert configs[kind]['manifest'] != source.version
        graph_name = 'unity/Assets/Game/Resources/Combat/pet-' + kind + '-graphs.json'
        graph_receipt = 'assets/reference/battle-animation/current-pet-' + kind + '-graphs-source-manifest.json'
        graph_data, graph_proof = json.loads(read(graph_name)), json.loads(read(graph_receipt))
        assert graph_data['manifest'] == graph_proof['manifest'] == source.version
        output, = [row for row in graph_proof['outputs'] if row['path'] == graph_name]
        assert inputs[graph_name] == output['sha256'] and graph_proof['apk_sha256'] == source.apk_sha256
        graphs[kind] = {row['id']: row for row in graph_proof['originals']}
        assert set(graphs[kind]) == {row['id'] for row in graph_data['graphs']}
    followers = {row['entityId']: row for row in configs['follower']['models']}
    transfers = {row['entityId']: row for row in configs['transfer']['models']}
    assert followers.keys() == transfers.keys()
    assert len(followers) == len(configs['follower']['models']) == len(configs['transfer']['models'])
    code_path = source.prepared_path / 'code-manifest.json'
    code = json.loads(read(code_path.relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    constructors = Constructors(source.prepared_path / 'official-code')
    table_mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    records, current = [], {'follower': {}, 'transfer': {}}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def record(obj):
            return dict(source=apk.provenance(obj), type=obj.type.name, object_sha256=sha(obj.get_raw_data()))

        def graph(kind, obj):
            name = obj.read().m_Name
            proof = graphs[kind][name]
            assert obj.type.name == 'GameObject'
            assert str(obj.path_id) == str(proof['source']['path_id'])
            assert sha(obj.get_raw_data()) == proof['original_game_object_sha256']
            assert apk.provenance(obj) == proof['source']
            return name

        table_obj, = [obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle')
            if obj.type.name == 'TextAsset' and obj.read().m_Name.rsplit('/', 1)[-1] == 'pet.g']
        table_raw = table_obj.read().m_Script.encode('utf-8', 'surrogateescape')
        table = constructors.table(table_raw, table_mapping['pet'])
        pets = {row['ClassId']: row for row in table}
        assert len(pets) == len(table)
        table_proof = dict(record(table_obj), payload_sha256=sha(table_raw), constructor=table_mapping['pet'])
        for entity, old in followers.items():
            assert pets[old['petClassId']]['FightEntityClassId'] == entity
            objects = apk.objects('defaultpackage_assets_prefabs_ecentity_fight_fightpet_' + str(entity) + '.bundle')
            components = [(obj, obj.read(check_read=False).m_Script.read().m_ClassName)
                for obj in objects if obj.type.name == 'MonoBehaviour']
            component, = [obj for obj, name in components if name == 'GridTransformFollower']
            fields = schemas.read(component)
            renderer = PPtr(**fields['mModelTransform'], assetsfile=component.assets_file).deref()
            playable = PPtr(**fields['mMoveAnimPlayable'], assetsfile=component.assets_file).deref()
            current['follower'][entity] = dict(entityId=entity, petClassId=old['petClassId'],
                moveGridTime=fields['mMoveGridTime'], startDelay=fields['mStartMovingDelay'],
                teleportDistance=fields['mTeleportDistance'], followPosZ=bool(fields['mFollowPosZ']),
                useLastMovingData=bool(fields['mUseLastMovingData']), modelPath=object_path(renderer),
                movePlayable=graph('follower', playable))
            selected = []
            for driver, name in components:
                if name != 'ECViewDriver':
                    continue
                driver_fields = schemas.read(driver)
                assert driver_fields['references']['version'] == 2
                active = {row['rid'] for row in driver_fields['mECViews']}
                for view in driver_fields['references']['RefIds']:
                    if view['rid'] in active and view['type'] == dict(asm='Assembly-CSharp', ns='', **{'class': 'ECFightRolePetTransferView'}):
                        selected.append((driver, view))
            driver, view = selected[0]
            assert len(selected) == 1
            values = view['data']
            deref = lambda value: PPtr(**value, assetsfile=driver.assets_file).deref()
            hide, show = deref(values['mHidePlayable']), deref(values['mShowPlayable'])
            groups = [deref(value) for value in values['mGraphGroups']]
            current['transfer'][entity] = dict(entityId=entity, transferTime=values['mTransferTime'],
                graphGroups=[object_path(obj.read().m_Component[0].component.deref()) for obj in groups],
                hidePlayable=graph('transfer', hide), showPlayable=graph('transfer', show))
            records.append(dict(entity_id=entity, follower=record(component), follower_fields=fields,
                model_transform=record(renderer), move_graph=record(playable), transfer_driver=record(driver),
                transfer_view=view, graph_groups=[record(obj) for obj in groups], hide=record(hide), show=record(show)))
            print('Read current pet view fields:', entity, flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    source_files = []
    for name in constructors.sources:
        path = source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')
        source_files.append(path)
        read(path.relative_to(ROOT).as_posix())
    source.verify_code_files(source_files)
    outputs, payloads, loader_updates = [], {}, []
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    for kind, config in configs.items():
        name = 'unity/Assets/Game/Resources/Combat/pet-' + kind + 's.json'
        incoming = [current[kind][row['entityId']] for row in config['models']]
        if canonical(incoming) != canonical(config['models']):
            (work / (kind + '-changed-fields.json')).write_text(json.dumps(incoming, ensure_ascii=False, indent=2), encoding='utf-8')
            raise ValueError('Review changed pet view projection before replacement: ' + kind)
        raw = previous[name]
        assert raw.count(config['manifest'].encode()) == 1
        payloads[name] = raw.replace(config['manifest'].encode(), source.version.encode())
        meta = read(name + '.meta')
        outputs.append(dict(path=name, previous_sha256=sha(raw), sha256=sha(payloads[name]), meta_sha256=sha(meta)))
        loader = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattlePet' + kind.title() + 'Catalog.cs'
        raw_loader = read(loader)
        prefix = 'configuration' if kind == 'transfer' else 'data'
        old_guard = (prefix + '?.manifest != "' + config['manifest'] + '"').encode()
        assert raw_loader.count(old_guard) == 1 and ('graphs?.manifest != "' + source.version + '"').encode() in raw_loader
        payloads[loader] = raw_loader.replace(old_guard, (prefix + '?.manifest != "' + source.version + '"').encode())
        loader_updates.append(dict(path=loader, previous_sha256=sha(raw_loader), sha256=sha(payloads[loader]),
            meta_sha256=sha(read(loader + '.meta')), scope='Only the accepted view configuration source marker'))
    read('official-source.json')
    for name in ('scripts/current_native_apk.py', 'scripts/current_component_schemas.py', 'scripts/official_tables.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for name, raw in previous.items():
        (work / (Path(name).stem + '-preimage.json')).write_bytes(raw)
        assert (ROOT / name).read_bytes() == raw
    for name, raw in payloads.items():
        (ROOT / name).write_bytes(raw)
    (ROOT / receipt).write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, loader_markers=loader_updates, original_views=records,
        pet_table=table_proof, schemas=schemas.records,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read only the installed pet entities and existing follower/transfer field projections from their actual current native components and active managed references. Resolve hierarchy paths and graph PPtrs against authenticated current graph receipts, and verify pet-class/entity mapping in the current table. Require exact complete typed equality of every existing ordered projection; update only resource and matching loader source markers. Preserve metadata, paths, fields and selected entities. No unused conversion or runtime code migration. Same formats require no runtime validation.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Synchronized current pet view configuration projections:', len(followers), 'entities', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
