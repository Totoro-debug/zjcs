"""Stage the two installed display tables with changed Luban fields for Unity validation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from refresh_current_battle_bgm_assets import sha, encode
from validation_assemblies import stage_runtime_modules
from stage_committed_asset_closure import stage as asset_closure

FOLDER = 'unity/Assets/Official/World/Map/14/NativeDisplayData/Resources/Map14/DisplayData/'
HISTORY = 'assets/reference/official-map/map14-native-display-data-source-manifest.json'


class NativeStrings(Constructors):
    def expression(self, expression):
        result = super().expression(expression)
        # Official Luban ReadString returns null for a zero length, while
        # ReadNonNullString explicitly returns String.Empty.
        if '_buf.ReadString()' in expression:
            result = result.replace('_buf.string()', '(_buf.string() or None)')
        return result


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))['repository']).resolve() == ROOT
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, expected = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    catalog_raw = read(FOLDER + 'catalog.json')
    catalog = json.loads(catalog_raw)
    constructors = NativeStrings(source.prepared_path / 'official-code')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for name, typ in (('map', 'MapInfo'), ('map_area', 'MapAreaInfo')):
            path = FOLDER + name + '.g.bytes'
            before, meta = read(path), read(path + '.meta')
            old, = [r for r in history['outputs'] if r['path'] == path]
            assert sha(before) == old['sha256']
            origin, = [r for r in history['payloads'] if r['asset'] == '/Map/' + name + '.g.bytes']
            obj = apk.asset(origin['bundle'], origin['asset'])
            value = obj.read().m_Script
            after = value if isinstance(value, bytes) else value.encode('utf8', 'surrogateescape')
            expected[typ] = constructors.table(after, 'Tb' + typ)
            assert expected[typ]
            entry, = [r for r in catalog['Entries'] if r['Config'] == typ]
            assert entry['Sha256'] == sha(before)
            entry.update(Sha256=sha(after), SourceManifest=source.version)
            target = work / 'staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(after)
            outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha(meta),
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), config=typ))
    # All three entries now carry current-source provenance.
    assert all(e.get('SourceManifest') == source.version for e in catalog['Entries'])
    catalog['Manifest'] = source.version
    raw = encode(catalog)
    if b'\r\n' in catalog_raw:
        raw = raw.replace(b'\n', b'\r\n')
    (work / 'staged' / (FOLDER + 'catalog.json')).write_bytes(raw)
    outputs.append(dict(path=FOLDER + 'catalog.json', previous_sha256=sha(catalog_raw), sha256=sha(raw),
        meta_sha256=sha(read(FOLDER + 'catalog.json.meta'))))
    inputs.update(source.verify_code_files([constructors.source_root / (n + '.cs') for n in constructors.sources]))
    inputs.update(source.verify_code_files([source.prepared_path / 'official-code/luban-source/Luban/ByteBuf.cs']))
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        generator_sha256=sha(Path(__file__).read_bytes()), requires_validation=True)
    (work / 'display-tables-plan.json').write_bytes(encode(plan))
    (work / 'display-tables-expected.json').write_bytes(encode(expected))
    project = work / 'world-unity'
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', {'Zjcs.Offline.World.NativeMap14SharedEntities'})
    roots = ['unity/Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset',
        'unity/Assets/Official/World/Map/14/SharedConfig/Resources/Map14/SharedConfig/game_settings.g.bytes']
    roots.extend(FOLDER + p.name for p in (ROOT / FOLDER).iterdir() if p.is_file() and not p.name.endswith('.meta'))
    asset_closure(work, 'HEAD', roots)
    for row in outputs:
        (project / row['path'].removeprefix('unity/')).write_bytes((work / 'staged' / row['path']).read_bytes())
    for folder in ('Packages', 'ProjectSettings'):
        shutil.copytree(ROOT / 'unity' / folder, project / folder, dirs_exist_ok=True)
    fixture = project / 'Assets/Editor/CurrentDisplayTables'
    fixture.mkdir(parents=True, exist_ok=True)
    (fixture / 'CurrentDisplayTables.asmdef').write_bytes(encode(dict(name='CurrentDisplayTables', includePlatforms=['Editor'],
        references=sorted(modules | {'Unity.Newtonsoft.Json'}))))
    for name, path in {
        'NativeMap14DisplayData.cs': 'unity/Assets/Game/Runtime/Offline/World/NativeMap14DisplayData/NativeMap14DisplayData.cs',
        'OfficialMapEntityTagQuery.cs': 'unity/Assets/Game/Runtime/Official/World/Map14DisplayTags/OfficialMapEntityTagQuery.cs',
        'CurrentDisplayTablesValidation.cs': 'scripts/fixtures/current_map14_display_tables_validation.cs',
    }.items():
        (fixture / name).write_bytes(read(path))
    plan['validation_inputs'] = inputs
    (work / 'display-tables-plan.json').write_bytes(encode(plan))
    print('Staged changed-format display tables and original query/decoder validation:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
