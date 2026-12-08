"""Stage only installed Map16 raw interaction table identities from current inputs."""
import argparse
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from official_tables import Constructors
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    target = ROOT / 'unity/Assets/Official/World/Map/16/Source/interaction-tables.json'
    old = json.loads(target.read_bytes())
    definition_path = ROOT / 'assets/reference/official-map/current-map16-definition-source-manifest.json'
    definition = json.loads(definition_path.read_bytes())
    tables_path = target.parent / 'tables.json'
    assert sha(tables_path.read_bytes()) == next(row['sha256'] for row in definition['outputs'] if row['path'] == tables_path.relative_to(ROOT).as_posix())
    original = json.loads(tables_path.read_bytes())
    current = {name: original[kind] for name, kind in (
        ('Map/map_region', 'TbMapRegionInfo'), ('Map/map_area', 'TbMapAreaInfo'),
        ('Map/entity_extend_parameter', 'TbEntityExtendParameterInfo'))}
    constructors = Constructors(official.prepared_path / 'official-code')
    original_inputs = []
    with CurrentNativeApk(official.prepared_path / 'native-conversion', official.version) as apk:
        for name, kind in (('status_effect', 'TbStatusEffectInfo'),
                           ('Map/map_periodicity_random_award_interaction', 'TbMapPeriodicityRandomAwardInteractionInfo')):
            obj = apk.asset('config_luban_map' if name.startswith('Map/') else 'config_luban',
                            '/' + name.rsplit('/', 1)[-1] + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            current[name] = constructors.table(raw, kind)
            original_inputs.append(dict(apk.provenance(obj), asset=name + '.g.bytes', payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data())))
    keys = {'Map/map_region': ('ClassId', 'Region'), 'Map/map_area': ('ClassId', 'Area'),
            'Map/entity_extend_parameter': ('EntityClassId',), 'status_effect': ('ClassId',),
            'Map/map_periodicity_random_award_interaction': ('PeriodicityId',)}
    for name, identity_fields in keys.items():
        identity = lambda row: tuple(row[field] for field in identity_fields)
        selected = {identity(row): row for row in current[name]}
        assert len(selected) == len(current[name]), (name, 'ambiguous current identity')
        assert len({identity(row) for row in old[name]}) == len(old[name])
        assert all(identity(row) in selected for row in old[name]), (name, 'missing installed current identity')
        current[name] = [selected[identity(row)] for row in old[name]]
    # Decoder records may subclass dict; compare their serialized JSON types.
    current = json.loads(json.dumps(current, ensure_ascii=False))
    paths = [next(path for path in (official.prepared_path / 'official-code/common-source' / directory / (name + '.cs')
        for directory in ('Common', 'Common.LubanGen')) if path.is_file()) for name in constructors.sources]
    parameter_code = official.prepared_path / 'official-code/common-source/Common/EntityExtendParameterInfo.cs'
    assert 'public List<string> Tags;' in parameter_code.read_text(encoding='utf-8-sig')
    assert any(isinstance(row['Tags'], list) for row in old['Map/entity_extend_parameter'])
    paths.append(parameter_code)
    original_code = official.verify_code_files(sorted(paths))
    changes = []
    def compare(a, b, path):
        if type(a) != type(b):
            kind = 'type'
            if (a is None and isinstance(b, str)) or (b is None and isinstance(a, str)):
                kind = 'nullable_string'
            elif path.endswith('/Tags') and ((a is None and isinstance(b, list)) or (b is None and isinstance(a, list))):
                assert all(isinstance(value, str) for value in (a or b or []))
                kind = 'nullable_string_list'
            changes.append(dict(path=path, kind=kind, previous=a, current=b))
        elif isinstance(a, dict):
            for key in a.keys() - b.keys():
                changes.append(dict(path=path + '/' + key, kind='removed', previous=a[key]))
            for key in b.keys() - a.keys():
                changes.append(dict(path=path + '/' + key, kind='added', current=b[key]))
            for key in a.keys() & b.keys():
                compare(a[key], b[key], path + '/' + key)
        elif isinstance(a, list):
            if len(a) != len(b):
                changes.append(dict(path=path, kind='length', previous=len(a), current=len(b)))
            for index, (left, right) in enumerate(zip(a, b)):
                compare(left, right, path + '/' + str(index))
        elif a != b:
            changes.append(dict(path=path, kind='value', previous=a, current=b))
    compare(old, current, '')
    folder = work / 'map16-interaction-tables-current'
    folder.mkdir(exist_ok=True)
    raw = json_bytes(current)
    (folder / target.name).write_bytes(raw)
    plan = dict(manifest=official.version, apk_sha256=official.apk_sha256, mapClassId=16, installed=False,
        inputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (definition_path, tables_path, Path(__file__))},
        original_inputs=original_inputs, original_code=original_code, changes=changes,
        compatible_fields=dict(Tags='Existing optional List<string>; installed old rows already contain both null and arrays. Current original constructor retains that type and nullable branch.'),
        format_changed=any(row['kind'] in ('type', 'added', 'removed', 'length') for row in changes),
        output=dict(path=target.relative_to(ROOT).as_posix(), previous_sha256=sha(target.read_bytes()), sha256=sha(raw),
                    meta_sha256=sha(Path(str(target) + '.meta').read_bytes())),
        counts={name: len(rows) for name, rows in current.items()})
    (folder / 'plan.json').write_bytes(json_bytes(plan))
    print('Staged existing raw interaction tables:', plan['counts'], 'format_changed:', plan['format_changed'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
