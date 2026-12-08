"""Stage existing map interaction rows from the pinned current official source."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from prepare_mainline_interactions import load_current_interaction_inputs
from prepare_unity_map14_interactions import interaction_payload
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/mainline-interaction-maps-source-manifest.json'
MAPS = ((12, 99), (13, 106), (14, 111), (16, 43))


def stage(work, selected_maps=None):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'mainline-interaction-maps-current-stage'
    assert not folder.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty or path == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    source = OfficialSource()
    assert source.version == '911_156995'
    history = json.loads(read(HISTORY))
    # AreaTag is source data, not part of the runtime interaction-area schema.
    schema = read('unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineInteractionCatalog.cs').decode('utf-8')
    area_schema = schema.split('class OfficialMainlineInteractionArea', 1)[1].split('}', 1)[0]
    assert 'ClassId, Area' in area_schema and 'RefreshGroups, RefreshIntervals' in area_schema
    assert 'AreaTag' not in area_schema
    assert history['manifest'] == '884_156692'
    history_outputs = {row['path']: row['sha256'] for row in history['outputs']}
    selected = tuple(row for row in MAPS if selected_maps is None or row[0] in selected_maps)
    assert selected and (selected_maps is None or len(selected) == len(set(selected_maps)))
    originals = {}
    for map_id, _ in selected:
        path = f'unity/Assets/Game/Resources/Map{map_id}/interactions.json'
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == history_outputs[path] and sha(meta) == history_outputs[path + '.meta']
        original = json.loads(raw)
        assert original['manifest'] == history['manifest'] and original['mapClassId'] == map_id
        originals[map_id] = (path, raw, meta, original)
    version, templates, tables, fast, template_evidence, table_evidence = load_current_interaction_inputs()
    assert version == source.version
    pending = []
    for map_id, count in selected:
        path, raw, meta, old = originals[map_id]
        ids = {row['EntityClassId'] for row in old['parameters']}
        fast_ids = {(row['EntityClassId'], row['Component']) for row in old['stageFastTemplates']}
        selected_tables = dict(tables)
        selected_tables['Map/entity_extend_parameter'] = [row for row in tables['Map/entity_extend_parameter']
                                                          if row['EntityClassId'] in ids]
        selected_fast = [row for row in fast if (row['EntityClassId'], row['Component']) in fast_ids]
        hero_ids = old['heroTemplateIds'] if map_id == 16 else None
        current = interaction_payload(templates, selected_tables, map_id, count, version, hero_ids, selected_fast)
        # JSON object keys are strings even when the table decoder uses integer keys.
        current = json.loads(json.dumps(current, ensure_ascii=False))
        assert current.keys() == old.keys()
        for key in old.keys() - {'manifest', 'areas'}:
            assert current[key] == old[key], ('Current existing interaction data changed', map_id, key)
        assert len(current['areas']) == len(old['areas'])
        changes = []
        for previous, updated in zip(old['areas'], current['areas']):
            assert (previous['ClassId'], previous['Area']) == (updated['ClassId'], updated['Area'])
            assert previous.keys() == updated.keys()
            fields = [key for key in previous if previous[key] != updated[key]]
            assert not fields or (fields == ['AreaTag'] and previous['AreaTag'] == '' and updated['AreaTag'] is None)
            if fields:
                changes.append(dict(area=previous['Area'], field='AreaTag', previous='', current=None))
        assert changes
        payload = encode(current)
        pending.append(dict(path=path, mapClassId=map_id, previous_sha256=sha(raw), sha256=sha(payload),
                            meta_sha256=sha(meta), format_changed=False, changed_fields=changes,
                            staged='Map' + str(map_id) + '-interactions.json'))
        originals[map_id] = (path, raw, meta, payload)
    for path in ('official-source.json', 'scripts/prepare_mainline_interactions.py',
                 'scripts/prepare_unity_map14_interactions.py', 'scripts/official_apk.py',
                 'scripts/official_ec_codec.py', 'scripts/official_map_codec.py', 'scripts/official_tables.py',
                 'scripts/official_metadata.py', 'scripts/official_source.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    for row in pending:
        (folder / row['staged']).write_bytes(originals[row['mapClassId']][3])
    plan = dict(format=1, manifest=version, apk_sha256=source.apk_sha256, inputs=inputs,
                templates=template_evidence, tables=table_evidence, outputs=pending,
                validation_required=False, installed=False,
                operation='Stage only existing interaction identities in the same JSON format. Preserve unchanged existing rows and source order; the selected current areas encode empty labels as null, a source field not used by the runtime interaction-area schema.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current map interactions:', [(row['mapClassId'], len(row['changed_fields'])) for row in pending])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--map', action='append', type=int, choices=(12, 13, 14, 16))
    args = parser.parse_args()
    stage(args.work, args.map)
