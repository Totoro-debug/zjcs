"""Stage the existing minimap marker projection and preserve current nullable fields."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_mainline_minimap_marker_catalog import method

DATA = 'unity/Assets/Game/Resources/MainlineMiniMap/current-marker-data.json'
READER = 'unity/Assets/Game/Runtime/Offline/World/MainlineMiniMap/MainlineMiniMapMarkerCatalog.cs'
RECEIPT = 'assets/reference/official-map/current-minimap-marker-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')
    assert DATA not in dirty and READER not in dirty
    before = (ROOT / DATA).read_bytes()
    old = json.loads(before)
    source = OfficialSource()
    constructors = Constructors(source.prepared_path / 'official-code')
    inputs, native, tables = {}, [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name, kind in (('entity_extend_parameter', 'TbEntityExtendParameterInfo'),
                ('entity_map_ui_display', 'TbEntityMapUIDisplayInfo'), ('map', 'TbMapInfo')):
            obj = apk.asset('config_luban_map', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, kind)
            native.append(dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=kind))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert old['Manifest'] != source.version
    maps = {r['ClassId']: r for r in tables['map']}
    assert all(maps[r['MapClassId']]['MapGroupId'] == r['MapGroupId'] for r in old['Maps'])
    classes = {v for r in old['Maps'] for v in r['EntityClasses']}
    extensions = [{k: r[k] for k in old['Extensions'][0]} for r in tables['entity_extend_parameter'] if r['EntityClassId'] in classes]
    displays = [r for r in tables['entity_map_ui_display'] if any(r['EntityClassId'] in m['EntityClasses']
        and r['GroupId'] in (0, m['MapGroupId']) and r['MapClassId'] in (0, m['MapClassId']) for m in old['Maps'])]
    assert extensions == old['Extensions']
    identity = lambda r: tuple(r[k] for k in ('EntityClassId', 'GroupId', 'MapClassId', 'AreaTag', 'Tag'))
    previous, current = ({identity(r): r for r in rows} for rows in (old['Displays'], displays))
    assert len(previous) == len(old['Displays']) and len(current) == len(displays) and previous.keys() == current.keys()
    nulls = []
    for key in previous:
        assert previous[key].keys() == current[key].keys()
        for field in previous[key]:
            left, right = previous[key][field], current[key][field]
            if left != right:
                assert field in ('DialogIconPrefab', 'IconHeadPrefab') and left == '' and right is None
                nulls.append(dict(identity=list(key), field=field))
    # Verify the installed selector against current official implementation too.
    parser_path = ROOT / 'unity/Assets/Game/Runtime/Official/World/Map13Entities/EntityMapUIDisplayInfoParser.cs'
    official = source.prepared_path / 'official-code/common-source/Common/EntityMapUIDisplayInfoParser.cs'
    original, installed = official.read_text('utf8'), parser_path.read_text('utf-8-sig')
    assert method(original, 'public EntityMapUIDisplayInfo Get(') == method(installed, 'public EntityMapUIDisplayInfo Get(')
    expected_load = method(original, 'public override void PostParse()').replace('\n\t\t((ParserBase)this).PostParse();', '')
    assert expected_load == method(installed, 'public void Load(')
    source.verify_code_files([official])
    inputs[official.relative_to(ROOT).as_posix()] = sha(official.read_bytes())
    inputs[parser_path.relative_to(ROOT).as_posix()] = sha(parser_path.read_bytes())
    code_paths = []
    for name in constructors.sources:
        paths = [p for folder in ('Common', 'Common.LubanGen') if (p := source.prepared_path / 'official-code/common-source' / folder / (name + '.cs')).is_file()]
        code_paths.extend(paths)
        for p in paths: inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
    source.verify_code_files(code_paths)
    raw_reader = (ROOT / READER).read_bytes()
    assert raw_reader.count(b'"884_156692"') == 1
    reader = raw_reader.replace(b'"884_156692"', ('"' + source.version + '"').encode())
    assert reader.count(b'JsonUtility.FromJson<Data>(configuration.text)') == 1
    reader = reader.replace(b'JsonUtility.FromJson<Data>(configuration.text)', b'Newtonsoft.Json.JsonConvert.DeserializeObject<Data>(configuration.text)')
    assembly = Path(READER).with_name('Zjcs.Offline.World.MainlineMiniMap.asmdef').as_posix()
    assert 'Unity.Newtonsoft.Json' in json.loads((ROOT / assembly).read_bytes())['references']
    inputs[assembly] = sha((ROOT / assembly).read_bytes())
    payload = (json.dumps(dict(Manifest=source.version, Maps=old['Maps'], Extensions=extensions, Displays=displays), ensure_ascii=False, indent=2) + '\n').encode()
    outputs = []
    for path, before, after in ((DATA, before, payload), (READER, raw_reader, reader)):
        destination = work / 'staged' / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(after)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha((ROOT / (path + '.meta')).read_bytes())))
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, native_tables=native,
        outputs=outputs, nullable_fields=nulls, selection=dict(maps=[r['MapClassId'] for r in old['Maps']], extensions=len(extensions), displays=len(displays)),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace the existing marker configuration only: retain installed map/class selection and all existing nonempty prefab references. Preserve complete current display rows and their native order. Current nullable icon fields require an actual typed-reader and selector run before installation. No unused asset conversion.')
    (work / 'marker-configuration-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged current minimap marker data:', len(nulls), 'native nullable fields; no new prefab references.', flush=True)


def prepare_validation(work):
    project = work / 'award-unity'
    assert (work / '.zjcs-validation.json').exists() and (project / 'ProjectSettings/ProjectVersion.txt').exists()
    processes = subprocess.check_output(['powershell', '-NoProfile', '-Command',
        'Get-CimInstance Win32_Process -Filter "Name = \'Unity.exe\'" | Select-Object -ExpandProperty CommandLine'], text=True).lower().replace('/', '\\')
    assert str(project).lower() not in processes, 'Stop the owned editor before staging validation inputs'
    proof = json.loads((work / 'marker-configuration-plan.json').read_bytes())
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    for row in proof['outputs']:
        source = work / 'staged' / row['path']
        assert sha(source.read_bytes()) == row['sha256']
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        shutil.copyfile(ROOT / (row['path'] + '.meta'), Path(str(target) + '.meta'))
    (work / 'marker-before.json').write_bytes((ROOT / DATA).read_bytes())
    fixture = ROOT / 'scripts/fixtures/current_minimap_marker_data_validation.cs'
    folder = project / 'Assets/CurrentMarkerDataValidation'
    folder.mkdir(exist_ok=True)
    shutil.copyfile(fixture, folder / 'CurrentMinimapMarkerDataValidation.cs')
    (folder / 'Zjcs.CurrentMarkerDataValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.CurrentMarkerDataValidation', references=['Unity.Newtonsoft.Json',
            'Zjcs.Offline.World.MainlineMiniMap', 'Zjcs.Offline.World.NativeMap13', 'Zjcs.Official.World.Map13Entities'],
        includePlatforms=['Editor']), indent=2) + '\n', encoding='utf8')
    print('Prepared actual marker catalog and original selector format validation.', flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    proof = json.loads((work / 'marker-configuration-plan.json').read_bytes())
    assert proof['manifest'] == OfficialSource().version
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = json.loads((work / 'current-marker-data-result.json').read_bytes())
    assert result['passed'] and result['maps'] == 6 and result['nativeNulls'] == len(proof['nullable_fields']) == 149
    assert result['observedNulls'] > 0 and result['queries'] > 1000
    assert (work / 'marker-unity-exit-code.txt').read_text().strip() == '0'
    fixture = ROOT / 'scripts/fixtures/current_minimap_marker_data_validation.cs'
    project = work / 'award-unity'
    assert sha(fixture.read_bytes()) == sha((project / 'Assets/CurrentMarkerDataValidation/CurrentMinimapMarkerDataValidation.cs').read_bytes())
    dirty = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
        assert sha((project / Path(path).relative_to('unity')).read_bytes()) == row['sha256']
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes((ROOT / path).read_bytes())
    proof['format_validation'] = dict(fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=sha(fixture.read_bytes())),
        result=result, scope='Actual installed catalog class and original selector: current nullable fields, existing selected rows, all installed map/class contexts, missing tags and unchanged marker fallback. Prefab payloads are unchanged.')
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current minimap marker configuration after', result['queries'], 'actual selector queries.', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    actions = p.add_mutually_exclusive_group()
    actions.add_argument('--install', action='store_true')
    actions.add_argument('--prepare-validation', action='store_true')
    args = p.parse_args()
    (install if args.install else prepare_validation if args.prepare_validation else stage)(args.work.resolve())
