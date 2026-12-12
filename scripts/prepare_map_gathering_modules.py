"""Project current gathering stages, rewards and weighted refresh groups."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import entities, unpack
from official_source import OfficialSource
from official_tables import Constructors

OUTPUT = ROOT / 'unity/Assets/Game/Resources/World/MapModules/gathering.json'
RECEIPT = ROOT / 'assets/reference/official-map/map-gathering-source-manifest.json'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(write=False):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Gathering requires the selected official source')
    code = source.prepared_path / 'official-code'
    constructors, formats = Constructors(code), Formats(code)
    mapping = {name: cls for cls, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    inputs, templates, sites, selected, overrides, bound_templates = [], {}, [], {}, [], []
    with Apk.current() as apk:
        def read(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            raw = obj.read().m_Script
            raw = raw if isinstance(raw, bytes) else raw.encode('utf8', 'surrogateescape')
            inputs.append(dict(asset=suffix, **apk.provenance(obj), payload_sha256=digest(raw)))
            return raw

        def table(name):
            bundle = 'config_luban_' + name.split('/')[0].lower() if '/' in name else 'config_luban'
            return constructors.table(read(bundle, '/' + name.split('/')[-1] + '.g.bytes'), mapping[name])

        index = table('EC/ecentity_file_index')['EntityFileIndex']
        rules = table('reward_rule')
        areas = {(v['ClassId'], v['Area']): v for v in table('Map/map_area')}
        groups = {v['Id']: v for v in table('Map/map_entity_group')}
        displays = table('Map/entity_map_display')
        worlds = {v['ClassId']: v for v in table('Map/map_world')}
        parameters = {v['EntityClassId']: v for v in table('Map/entity_extend_parameter')}
        quality_source = code / 'common-source/Common/Quality.cs'
        qualities = re.findall(r'^\s*(\w+)\s*[,=]', quality_source.read_text('utf-8-sig'), re.M)
        maps = {m: entities(read('config_mapinfowrap', f'/mapinfowrap_{m}.g.bytes')) for m in range(10, 17)}
        group_ids = {v['refresh'] for m in maps.values() for v in m['entities'] if v['type'] in (701, 702) and v['refresh']}
        used_groups = {i: groups[i] for i in sorted(group_ids)}
        for group in used_groups.values():
            if (group['RefreshType'] != 1 or group['RefreshPrecent'] != 10000
                    or group['FilterCondition'] and group['FilterCondition']['_type'] != 'NoneCondition'
                    or len(group['Entitys']) != len(group['Weights']) or not group['Entitys']
                    or any(w <= 0 for w in group['Weights']) or group['RefreshDistance'] < 0):
                raise ValueError('Unreviewed gathering refresh group: ' + str(group['Id']))
        wanted = {v['entity'] for m in maps.values() for v in m['entities'] if v['type'] in (701, 702)}
        wanted.update(i for g in used_groups.values() for i in g['Entitys'])
        for name, ids in index.items():
            if not wanted.intersection(ids):
                continue
            for parent, identity, components in unpack(read('config_ec', f'/{name}.g.bytes'))[0]:
                if parent or identity not in wanted:
                    continue
                if identity in templates:
                    raise ValueError('Duplicate indexed gathering template')
                templates[identity] = {typ.split('.')[-1]: formats.component(typ, raw) for typ, raw in components}
        if set(templates) != wanted:
            raise ValueError('Missing indexed gathering templates')

        def stage_rules(identity):
            components = templates[identity]
            stage = components['WorldStageComponent']
            sub = stage['StateInfos'][0]['SubStateList'][0]
            if (not stage['DestroyOnEnd'] or not stage['AutoNextState'] or stage['StageWorldType'] not in (701, 702)
                    or len(stage['StateInfos']) != 1 or stage['StateInfos'][0]['EnterResults']
                    or len(stage['StateInfos'][0]['SubStateList']) != 1 or sub['Conditions']
                    or sub['Behaviour'] != dict(CompType=2, CompIndex=0)
                    or sub['Results'] != [dict(CompType=200, CompIndex=0)] or sub['Select'] != 7
                    or stage['InteractionFirst'] or stage['InteractiveRange'] != [dict(X=0, Y=0)]
                    or [v['Pos'] for v in components['GridTransformComponent']['BodyRangeInfos']] != [dict(X=0, Y=0)]):
                raise ValueError('Unreviewed gathering stage/body: ' + str(identity))
            awards = components['StageResultAwardComponent']['AwardInfos']
            if len(awards) != 1 or awards[0]['AdditionPropType'] != 0:
                raise ValueError('Unreviewed gathering reward factor')
            return awards[0]['RuleIds']

        def select_rule(m, rule_id):
            def match(row, group):
                condition = row['Condition']
                if condition is None:
                    return True
                if condition['_type'] != 'MapGroupLocationCondition':
                    raise ValueError('Unreviewed gathering condition')
                return condition['MapGroupId'] == group and (condition['TagId'] <= 0 or condition['TagId'] == m['tag'])
            candidates = sorted((r for r in rules if r['Id'] == rule_id), key=lambda r: (r['Order'] == -1, r['Order']))
            rule = next((r for r in candidates if match(r, m['group'])), None)
            if rule is None and m['id'] == 10 and rule_id == 170:
                rule = next(r for r in candidates if match(r, 11))
            if rule is None or rule['LevelCountId'] or rule['SubRankCountId'] or rule['IndexMininum'] or rule['RecordSharedId']:
                raise ValueError(f'Unconverted gathering reward: {m["id"]}:{rule_id}')
            selected[f'{m["id"]}:{rule_id}'] = rule

        for map_id, m in maps.items():
            runtime = json.loads((ROOT / f'unity/Assets/Official/World/Map/{map_id}/map{map_id}.json').read_bytes())
            runtime_sites = {v['Id']: v for v in runtime['Entities'] if v['TypeId'] in (701, 702)}
            source_sites = {v['id']: v for v in m['entities'] if v['type'] in (701, 702)}
            if set(runtime_sites) != set(source_sites) or any(
                    (v['EntityId'], v['TypeId'], v['Region'], tuple(v['Grid']), v['Refresh'], v['Private'], v['Public']) !=
                    (source_sites[k]['entity'], source_sites[k]['type'], source_sites[k]['region'], tuple(source_sites[k]['grid']),
                     source_sites[k]['refresh'], source_sites[k]['private'], source_sites[k]['public']) for k, v in runtime_sites.items()):
                raise ValueError(f'Gathering runtime placements differ from current source: {map_id}')
            map_classes = set()
            for placement in source_sites.values():
                identity = placement['entity']
                rule_ids = stage_rules(identity)
                if templates[identity]['WorldStageComponent']['StageWorldType'] != placement['type']:
                    raise ValueError('Gathering template/placement stage type differs')
                map_classes.add(identity)
                interval = 0
                if placement['refresh']:
                    group = used_groups[placement['refresh']]
                    map_classes.update(group['Entitys'])
                    area = areas[map_id, placement['area']]
                    interval = area['RefreshIntervals'][area['RefreshGroups'].index(placement['refresh'])]
                    if interval <= 0:
                        raise ValueError('Unreviewed gathering refresh schedule')
                sites.append(dict(MapClassId=map_id, PlacementId=placement['id'], EntityClassId=identity,
                                  Region=placement['region'], Area=placement['area'], X=placement['grid'][0], Y=placement['grid'][1],
                                  RefreshGroup=placement['refresh'], RefreshInterval=interval, RuleIds=rule_ids))
                if map_id == 10 and 170 in rule_ids:
                    overrides.append(dict(MapClassId=10, PlacementId=placement['id'], RuleId=170, RewardMapGroupId=11))
            for identity in sorted(map_classes):
                rule_ids = stage_rules(identity)
                for rule_id in rule_ids:
                    select_rule(m, rule_id)
                candidates = [v for v in displays if v['EntityClassId'] == identity and v['MapClassId'] in (0, map_id)
                              and v['GroupId'] == 0 and v['GroundType'] == 8888 and v['AreaTag'] == 'IgnoreKey']
                if not candidates:
                    raise ValueError(f'Missing original gathering display: {map_id}:{identity}')
                candidates.sort(key=lambda v: (v['MapClassId'] != map_id, v['DisplayPath']))
                display = candidates[0]
                components = [dict(Type=k, Json=json.dumps(v, ensure_ascii=False, separators=(',', ':')))
                              for k, v in templates[identity].items()]
                bound_templates.append(dict(MapClassId=map_id, EntityClassId=identity,
                    TypeId=templates[identity]['WorldStageComponent']['StageWorldType'], RuleIds=rule_ids,
                    ModelPath=display['DisplayPath'], Quality=qualities[parameters[identity]['EntityQuality']] if parameters[identity]['EntityQuality'] else 'White',
                    Components=components))

    data = dict(manifest=source.version, sites=sites, templates=bound_templates,
                maps=[{key: worlds[mid][key] for key in ('ClassId', 'SupportMapPrivateRegion', 'SupportMapPublicRegion', 'IsDefaultPublicMap')}
                      for mid in range(10, 17)],
                groups=[dict(Id=g['Id'], EntityIds=g['Entitys'], Weights=g['Weights'], Radius=g['RefreshDistance'])
                        for g in used_groups.values()],
                rewards=[dict(MapClassId=int(k.split(':')[0]), Rule=dict(v, Condition=None)) for k, v in selected.items()])
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    official = set(formats.sources.values())
    official.add(quality_source)
    official.update(constructors.source_root / (name + '.cs') for name in constructors.sources
                    if (constructors.source_root / (name + '.cs')).is_file())
    official.update(code / 'common-source/Common' / (name + '.cs') for name in
                    ('MapGroupLocationCondition', 'StageResultAwardComponent', 'RewardRuleInfoParser', 'MapAreaInfo', 'MapAreaInfoParser',
                     'GridMoverComponent', 'GridGroundComponent', 'EntityLockComponent', 'EntityLockBodyGroundTypeOverrideComponent'))
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                   code=source.verify_code_files(sorted(official)), templates={str(k): v for k, v in templates.items()},
                   selected_rules=selected, refresh_groups={str(k): v for k, v in used_groups.items()}, offline_overrides=overrides,
                   offline_refresh='User-approved weighted variants and uniformly selected legal empty cells in the original anchor radius; '
                                   'the committed profile stores the chosen variant, grid, generation and RNG together.',
                   output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=digest(raw)),
                   tool_sha256=digest(Path(__file__).read_bytes()))
    if write:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        if not OUTPUT.exists() or OUTPUT.read_bytes() != raw:
            OUTPUT.write_bytes(raw)
        RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    elif OUTPUT.read_bytes() != raw or json.loads(RECEIPT.read_bytes()) != receipt:
        raise ValueError('Gathering payload/source receipt differs')
    print(f'Verified {len(sites)} gathering placements, {len(bound_templates)} map templates and {len(used_groups)} refresh groups')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
