"""Replace existing task map metadata, rating colors and rank projections."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from refresh_current_existing_home_tables import project
from stage_current_npc_skeleton_data import schema_inputs

TARGET = 'unity/Assets/Game/Resources/Home/home-task-map-data.json'
HASH = 'unity/Assets/Game/Resources/Home/home-task-map-data-hash.json'
HISTORY = 'assets/reference/home-task-map-data-source-manifest.json'
RECEIPT = 'assets/reference/current-home-task-map-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent task map configuration edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before, old_hash = read(TARGET), read(HASH)
    for path in (TARGET, HASH): read(path + '.meta')
    old = json.loads(before)
    history = json.loads(read(HISTORY))
    assert history['outputs'][TARGET] == sha(before)
    assert json.loads(old_hash)['output_sha256'] == sha(before)
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    schemas_proof = schema_inputs(source)
    for row in schemas_proof: assert sha(read(row['path'])) == row['sha256']
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.exists(): managed = source.prepared_path / 'native-conversion/inputs/Managed'
    schemas = CurrentSchemas(managed)
    tables, originals = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name, bundle in (('map_region', 'defaultpackage_assets_config_luban_map.bundle'),
                             ('game_settings', 'defaultpackage_assets_config_luban.bundle')):
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            originals[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
        obj = apk.asset('defaultpackage_assets_scriptableconfig_modules_combatrating.bundle', '/CombatRatingConfig.asset')
        assert obj.read(check_read=False).m_Script.read().m_ClassName == 'CombatRatingConfig'
        colors = schemas.read(obj)
        originals['combat_colors'] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    code_paths = []
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists(): path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        code_paths.append(path)
    enum_paths = [code / 'common-source/Common' / (name + '.cs') for name in ('SubRank', 'Rank', 'EnumExt')]
    code_paths += enum_paths
    inputs.update(source.verify_code_files(code_paths))
    enums = {}
    for name, path in zip(('SubRank', 'Rank'), enum_paths):
        text = path.read_text('utf-8-sig')
        body = text[text.index('{') + 1:text.rindex('}')]
        values, value = {}, -1
        for entry in body.strip().split(','):
            entry = entry.strip()
            if not entry: continue
            parts = entry.split('=')
            value = int(parts[1]) if len(parts) > 1 else value + 1
            assert re.fullmatch(r'\w+', parts[0].strip()), entry
            values[parts[0].strip()] = value
        enums[name] = values
    text = enum_paths[2].read_text('utf-8-sig')
    start = text.index('public static Rank ToRank(this SubRank subRank)')
    brace = text.index('{', start)
    end, depth = brace + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    method = text[start:end]
    ranks, pending = {}, []
    for line in method.splitlines():
        match = re.search(r'case SubRank\.(\w+):', line)
        if match: pending.append(match[1])
        match = re.search(r'return Rank\.(\w+);', line)
        if match:
            for sub in pending: ranks[str(enums['SubRank'][sub])] = enums['Rank'][match[1]]
            pending = []
    assert len(ranks) == len(enums['SubRank']), 'Review current native rank branches'
    index = {(row['ClassId'], row['Region']): row for row in tables['map_region']}
    assert len(index) == len(tables['map_region'])
    after = dict(old, manifest=source.version,
        combatColors=project(old['combatColors'], colors),
        regions=[project(row, index[row['ClassId'], row['Region']], selected_fields=True) for row in old['regions']],
        recommendCombatRatingIndex=project(old['recommendCombatRatingIndex'], tables['game_settings']['RecommendCombatRatingIndex']),
        suppressUnlockRank=project(old['suppressUnlockRank'], tables['game_settings']['SuppressUnlockRank']),
        subRankToRank={key: project(value, ranks[key]) for key, value in old['subRankToRank'].items()})
    values_unchanged = after == dict(old, manifest=source.version)
    if values_unchanged:
        assert before.count(old['manifest'].encode()) == 1
        payload = before.replace(old['manifest'].encode(), source.version.encode())
    else:
        payload = (json.dumps(after, ensure_ascii=False, indent=2) + '\n').encode()
    assert json.loads(payload) == after
    checksum = (json.dumps(dict(manifest=source.version, output_sha256=sha(payload)), indent=2) + '\n').encode()
    for path in ('scripts/refresh_current_existing_home_tables.py', 'scripts/official_tables.py',
                 'scripts/current_component_schemas.py', Path(__file__).relative_to(ROOT).as_posix()):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest, path
    outputs = []
    for path, raw, previous in ((TARGET, payload, before), (HASH, checksum, old_hash)):
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(previous)
        assert sha(backup.read_bytes()) == sha(previous)
        outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw),
            meta_sha256=inputs[path + '.meta'], format_change=False))
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        sources=originals, schemas=schemas.records, values_unchanged=values_unchanged, outputs=outputs,
        selection=dict(regions=[[r['ClassId'], r['Region']] for r in old['regions']],
            sub_ranks=list(old['subRankToRank']), settings=['RecommendCombatRatingIndex', 'SuppressUnlockRank']),
        operation='Replace only existing task map JSON and its checksum. Preserve selected region identities, table field projection, native complete CombatRatingConfig fields and installed rank IDs. Decode current Luban and current native managed fields; derive rank mapping from the authenticated original EnumExt switch. Keep all current native color values and ordering. Preserve paths and metadata. No unused maps, ranks or graphics conversion. Same-format data requires no runtime validation; rule code retains separate provenance.')
    assert sha((ROOT / TARGET).read_bytes()) == sha(before) and sha((ROOT / HASH).read_bytes()) == sha(old_hash)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / HASH).write_bytes(checksum)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced current task map configuration; values unchanged:', values_unchanged, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work.resolve())
