"""Stage current official visibility inputs for already installed map data files."""
import argparse
import hashlib
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import layout
from official_ec_codec import Formats, Reader
from official_map_codec import ground, unpack
from official_source import ROOT, OfficialSource
from prepare_unity_map13_sources import encode


DESTINATION = 'unity/Assets/Official/World/Mainline/Visibility'
HISTORY = 'assets/reference/official-map/mainline-grid-visibility-data-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    cache = source.prepared_path / 'native-conversion'
    historical = json.loads((ROOT / HISTORY).read_bytes())
    selected = sorted(row['path'] for row in historical['outputs'] if row['path'].startswith(DESTINATION + '/')
        and Path(row['path']).name in ('bodies.json', 'visibility.json'))
    map_ids = sorted({int(Path(name).parent.name.removeprefix('Map')) for name in selected})
    assert len(selected) == len(map_ids) * 2
    formats = Formats(code)
    inputs = {HISTORY: sha(ROOT / HISTORY)}
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, source_inputs={}, maps=[], outputs=[])
    with CurrentNativeApk(cache, source.version) as apk:
        def payload(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            raw = obj.read().m_Script
            if isinstance(raw, str):
                raw = raw.encode('utf-8', 'surrogateescape')
            raw = bytes(raw)
            proof['source_inputs'][suffix] = dict(source=apk.provenance(obj),
                payload_sha256=hashlib.sha256(raw).hexdigest(), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            return raw

        candidates = {}
        for address, pointer in apk.container('config_ec'):
            if not address.rsplit('/', 1)[-1].startswith('World'):
                continue
            obj = pointer.deref()
            raw = obj.read().m_Script
            if isinstance(raw, str):
                raw = raw.encode('utf-8', 'surrogateescape')
            raw = bytes(raw)
            legacy = False
            try:
                rows = unpack(raw)[0]
            except (ValueError, TypeError):
                rows = unpack(raw[2:])[0]
                legacy = True
            for parent, identity, components in rows:
                if parent or (identity in candidates and legacy and not candidates[identity][1]):
                    continue
                candidates[identity] = (components, legacy, dict(source=apk.provenance(obj), asset=address,
                    payload_sha256=hashlib.sha256(raw).hexdigest()))
        wanted = {'LoGridTransformComponent', 'LoEntityComponent', 'LoEntityCampComponent', 'LoEntityCampMonsterComponent'}
        for map_id in map_ids:
            nav = ground(payload('config_ec_maprootentitylite', '/' + str(map_id) + '.g.bytes'))
            assert nav['id'] == map_id
            placements = {}
            for parent, identity, components in unpack(payload('config_ec', '/map_' + str(map_id) + '.g.bytes'))[0]:
                assert parent == map_id and identity not in placements
                placements[identity] = {typ.removeprefix('Common.'): formats.component(typ, raw)
                    for typ, raw in components if typ.removeprefix('Common.') in wanted}
            class_ids = {nav['character']}
            class_ids.update(row['LoEntityComponent']['SpanwInfo']['ClassId']
                for row in placements.values() if 'LoGridTransformComponent' in row)
            templates, template_inputs, character = [], {}, None
            for identity in sorted(class_ids):
                components, legacy, evidence = candidates[identity]
                template_inputs[str(identity)] = evidence
                for typ, raw in components:
                    name = typ.removeprefix('Common.')
                    if name not in ('GridTransformComponent', 'WorldMapCharacterComponent'):
                        continue
                    value = formats.component(typ, raw[2:] if legacy and raw else raw)
                    if name == 'GridTransformComponent':
                        value['RealCenter'] = dict(x=value['RealCenter'][0], y=value['RealCenter'][1])
                        templates.append(dict(classId=identity, body=value))
                    elif identity == nav['character']:
                        character = value
            assert character is not None and any(row['classId'] == nav['character'] for row in templates)
            raw = payload('config_ec_mapregionactiveunlockposinfo', '/' + str(map_id) + '.g.bytes')
            reader = Reader(raw)
            regions = formats.read(reader, 'MapRegionActiveUnlockPosSingleInfo')
            assert reader.pos == len(raw) and regions['MapClassId'] == map_id
            region_rows = [dict(region=int(key), **value) for key, value in regions['UnlockPosDict'].items()]
            entity_rows = [dict(placementId=identity, classId=row['LoEntityComponent']['SpanwInfo']['ClassId'],
                transform=row['LoGridTransformComponent'], campMembers=row.get('LoEntityCampComponent', {}).get('CampMonsterEntities'),
                campOwner=row.get('LoEntityCampMonsterComponent', {}).get('CampLoEntityId', 0))
                for identity, row in placements.items() if 'LoGridTransformComponent' in row]
            folder = DESTINATION + '/Resources/World/Mainline/Visibility/Map' + str(map_id)
            generated = {
                'visibility': dict(manifest=source.version, mapClassId=map_id, size=nav['size'],
                    characterClassId=nav['character'], viewRange=character['ViewRange'], regions=region_rows),
                'bodies': dict(manifest=source.version, mapClassId=map_id, templates=templates, entities=entity_rows)}
            definition = 'unity/Assets/Official/World/Map/' + str(map_id) + '/map' + str(map_id) + '.json'
            active = json.loads((ROOT / definition).read_bytes())
            inputs[definition] = sha(ROOT / definition)
            dimensions_match = nav['size'] == [active['Navigation']['Width'], active['Navigation']['Height']]
            installed = {row['Id']: row for row in active['Entities']}
            mismatches = []
            for row in entity_rows:
                item = installed.get(row['placementId'])
                position = row['transform']['Pos']
                if not item or item['EntityId'] != row['classId'] or item['Grid'] != [position['X'], position['Y']]:
                    mismatches.append(row['placementId'])
            missing = sorted(set(installed) - {row['placementId'] for row in entity_rows})
            for kind, value in generated.items():
                name = folder + '/' + kind + '.json'
                assert name in selected
                original = ROOT / name
                old = json.loads(original.read_bytes())
                inputs[name] = sha(original)
                inputs[name + '.meta'] = sha(ROOT / (name + '.meta'))
                staged = work / 'staged' / name
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(encode(value))
                proof['outputs'].append(dict(path=name, previous_sha256=inputs[name], sha256=sha(staged),
                    meta_sha256=inputs[name + '.meta'], format_changed=layout(old) != layout(value)))
            proof['maps'].append(dict(mapClassId=map_id, templates=template_inputs,
                dimensions_match=dimensions_match, mismatched_placements=mismatches, removed_placements=missing,
                installed_definition=dict(installed_path=definition, installed_sha256=inputs[definition]),
                placements=len(entity_rows), bodies=len(templates), regions=len(region_rows)))
            print('Current map visibility:', map_id, 'placements:', len(entity_rows),
                'active definition differences:', len(mismatches) + len(missing), flush=True)
        proof['native_input_union'] = apk.native_union_identity
    consumed = sorted(set(formats.sources.values()))
    proof['formatter_inputs'] = source.verify_code_files(consumed)
    proof['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/prepare_current_mainline_visibility_data.py', 'scripts/official_ec_codec.py', 'scripts/official_map_codec.py')]
    proof['operation'] = 'Replace only existing visibility and body JSON files using current official generated formatters. Preserve native ordering and all consumed fields; retain the existing RealCenter Vector2 adapter. Compare formats and active map definition compatibility before installation.'
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    (work / 'visibility-installation-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Selected JSONs:', len(proof['outputs']), 'changed layouts:', sum(row['format_changed'] for row in proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
