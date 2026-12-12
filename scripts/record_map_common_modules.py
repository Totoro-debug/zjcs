"""Verify the public map-module fields against the selected official client."""
from official_source import current_version
import argparse
import hashlib
import json

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors

RECEIPT = ROOT / 'assets/reference/official-map/map-common-modules-source-manifest.json'
FIELDS = ('ClassId', 'Region', 'Level', 'SubRank', 'LimitLevel', 'AccessibleConditionId', 'Areas')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(write=False):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Public map modules require the selected official source')
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    with Apk.current() as apk:
        obj = apk.asset('config_luban_map', '/map_region.g.bytes')
        raw = obj.read().m_Script
        raw = raw if isinstance(raw, bytes) else raw.encode('utf8', 'surrogateescape')
        regions = constructors.table(raw, 'TbMapRegionInfo')
        selected = {(row['ClassId'], row['Region']): row for row in regions if 10 <= row['ClassId'] <= 16}
        bindings = []
        for map_id in range(10, 17):
            path = ROOT / f'unity/Assets/Official/World/Map/{map_id}/map{map_id}.json'
            rows = [json.loads(record['Json']) for record in json.loads(path.read_bytes())['Configs']
                    if record['TableName'] == 'TbMapRegionInfo']
            wanted = {identity for identity in selected if identity[0] == map_id}
            if {(row['ClassId'], row['Region']) for row in rows} != wanted:
                raise ValueError(f'Region identity differs: {map_id}')
            for row in rows:
                expected = selected[row['ClassId'], row['Region']]
                if any(row[field] != expected[field] for field in FIELDS):
                    raise ValueError(f'Public module fields differ: {map_id}:{row["Region"]}')
            chosen = [{field: row[field] for field in FIELDS} for row in rows]
            bindings.append(dict(path=path.relative_to(ROOT).as_posix(),
                fields_sha256=digest(json.dumps(chosen, sort_keys=True, separators=(',', ':')).encode())))
        official = [code / 'common-source/Common' / (name + '.cs') for name in
                    ('MapRegionInfo', 'MapEntityWorldStageType', 'WorldStageComponent')]
        official += [constructors.source_root / (name + '.cs') for name in constructors.sources
                     if (constructors.source_root / (name + '.cs')).is_file()]
        record = dict(manifest=source.version, apk_sha256=source.apk_sha256,
            inputs=[dict(asset='/map_region.g.bytes', **apk.provenance(obj), payload_sha256=digest(raw))],
            code=source.verify_code_files(sorted(set(official))), fields=list(FIELDS), bindings=bindings,
            adapters={str(path.relative_to(ROOT).as_posix()): digest(path.read_bytes()) for path in
                (ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline' / name for name in (
                    'IMapCommonModules.cs', 'MapModuleEntityKinds.cs', 'OfficialMainlineMapRuntime.CommonModules.cs',
                    'OfficialMainlineRegionPolicy.cs', 'OfficialMainlineRegionsModule.Regions.cs',
                    'MainlineMapMiniMapSnapshots.cs', 'MainlineMapEntityPresentation.cs',
                    'MainlineMapEntityRestore.cs', 'OfficialMainlineMapRuntime.Gathering.cs',
                    'OfficialMainlineMapRuntime.GatheringDisplays.cs'))},
            native_adapters={str(path.relative_to(ROOT).as_posix()): digest(path.read_bytes()) for path in
                (ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities' / name for name in (
                    'MainlineSharedWorld.cs', 'MainlineSharedWorld.Navigation.cs', 'MainlineSharedEntityCreation.cs'))},
            scope='Existing map definitions keep their original full payload and provenance. Only the listed public module fields '
                  'are certified against the current source. Personal LimitLevel and AccessibleConditionId remain distinct from '
                  'content Level/SubRank. Server-rank and release-time gates follow the existing offline policy. '
                  'Public interaction ports borrow the existing scene, navigation, native UI and save transactions; '
                  'this does not certify other historical runtime rules or complete unported maps.')
    if write:
        RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    elif json.loads(RECEIPT.read_bytes()) != record:
        raise ValueError('Public map module source receipt differs')
    print('Verified public region fields against current official source:', len(selected), 'regions')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
