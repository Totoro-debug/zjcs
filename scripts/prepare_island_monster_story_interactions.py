"""Recover current island monster story operations and their condition closure."""
from official_source import current_version
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_tables import Constructors
from official_unity_schema import ScriptSchemas
from prepare_unity_map13_sources import encode, meta, source_path, write
from record_island_player_conditions import fragment

OUTPUT = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/monster-story-interactions.json'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-monster-story-interactions-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Use the selected current island source')
        code = apk.source.prepared_path / 'official-code'
        schemas, constructors = ScriptSchemas(code_root=code), Constructors(code)
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        proofs, entries, condition_ids = [], [], set()
        for path in ('Assets/Prefabs/Map/Common/EntityDisplaysWorldMonster/5002_view.prefab',
                     'Assets/Prefabs/Map/Map_10/EntityDisplays/WorldMonster/5006_10_view.prefab'):
            row, = [row for row in rows if row['path'] == path]
            root = apk.asset(row['bundle'], '/' + Path(path).name)
            drivers = [ref.component.deref() for ref in root.read().m_Component
                if ref.component.type.name == 'MonoBehaviour'
                and ref.component.deref().read(check_read=False).m_Script.read().m_ClassName == 'ECViewDriver']
            driver, = drivers
            fields = schemas.read(driver)
            references = {row['rid']: row for row in fields['references']['RefIds']}

            def resolve(value, chain=()):
                if isinstance(value, dict) and set(value) == {'rid'}:
                    rid = value['rid']
                    if rid < 0:
                        return None
                    if rid in chain:
                        raise ValueError('Cycle in original monster interaction references')
                    source = references[rid]
                    return dict(type=source['type']['class'], data=resolve(source['data'], chain + (rid,)))
                if isinstance(value, dict):
                    return {key: resolve(item, chain) for key, item in value.items()}
                if isinstance(value, list):
                    return [resolve(item, chain) for item in value]
                return value

            views = [resolve(value) for value in fields['mECViews']]
            view, = [row for row in views if row['type'] == 'ECWorldStageView']
            provider = view['data']['mWorldStageCfgProviderData']['ECWorldStageCfgProvider']
            if provider['type'] != 'ECWorldStageCfgNormalProvider':
                raise ValueError('Review original monster state provider')
            operations = [state['InteractionOperation']['InteractionOperation']
                for state in provider['data']['mStateCfgs']]

            def collect(value):
                if isinstance(value, dict):
                    condition_ids.update(value.get('mConditionIds', []))
                    for child in value.values():
                        collect(child)
                elif isinstance(value, list):
                    for child in value:
                        collect(child)

            collect(operations)
            entries.append(dict(modelPath=path.removeprefix('Assets/Prefabs/').removesuffix('.prefab'),
                operations=[json.dumps(operation, ensure_ascii=False, separators=(',', ':')) for operation in operations]))
            proofs.append(dict(asset=path, root=apk.provenance(root), driver=apk.provenance(driver),
                object_sha256=sha(driver.get_raw_data()), original_views=fields))
        obj = apk.asset('config_luban', '/conditions.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        conditions = {row['ClassId']: row for row in constructors.table(raw, 'TbConditionInfo')}
        closure = {}
        while pending := condition_ids - closure.keys():
            for identity in sorted(pending):
                closure[identity] = conditions[identity]
                condition_ids.update(conditions[identity]['Condition'].get('Ids') or [])
        payload = encode(dict(manifest=apk.version, entries=entries,
            playerConditions=[closure[key] for key in sorted(closure)]))
        write(OUTPUT, payload)
        meta(OUTPUT)
        names = ('ECViewDriver', 'ECWorldStageView', 'ECWorldStageCfgNormalProvider', 'ECWorldStageInteractionOperationCondition',
            'ECWorldStageInteractionOperationOnlyStory', 'ECWorldStageInteractionOperationStoryBase',
            'ECWorldStageInteractionOperationClick', 'ECWorldStageInteractionOperationBase',
            'ClickMapEntityInLogicNode', 'MapWorldStageInteractionHandler')
        verified = apk.source.verify_code_files([code / 'client-source' / (name + '.cs') for name in names])
        verified.update(apk.source.verify_code_files([code / 'common-source/Common' / name for name in
            ('TbConditionInfo.cs', 'ConditionInfo.cs', 'StoryCountCondition.cs')]))
        directory = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/'
        adapters = [fragment(directory + 'OfficialMainlineMapRuntime.StoryAdapter.cs',
            '                case "ClickMapEntityInLogicNode":', '\n                case "MapEntityMoveInteractionNode":'),
            fragment(directory + 'OfficialMainlineMapRuntime.Interactions.cs',
            '        private sealed class OpeningIslandInteraction', '\n        private sealed class MountainInteraction')]
        write(RECEIPT, encode(dict(manifest=apk.version, prefabs=proofs,
            condition_table=dict(source=apk.provenance(obj), payload_sha256=sha(raw)),
            verified_code=verified, tools={source_path(Path(__file__)): sha(Path(__file__).read_bytes())},
            adapter_fragments=adapters,
            adapter={directory + 'OfficialMainlineMapRuntime.IslandMonsterStories.cs': sha((ROOT / directory / 'OfficialMainlineMapRuntime.IslandMonsterStories.cs').read_bytes())},
            output=dict(path=source_path(OUTPUT), sha256=sha(payload)),
            operation='Resolve the actual current ECViewDriver managed-reference operation graph by state. '
                'Keep condition IDs, all/any selection, story scenario and the nullable post-story operation. '
                'No automatic battle is appended when StoryEndOperation is empty.')))
        print('Recovered current island monster operations:', len(entries), 'models,', len(closure), 'conditions')


if __name__ == '__main__':
    build()
