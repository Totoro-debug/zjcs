"""Bind the existing roadblock display catalog to its current resources and tables."""
import argparse
import json
from pathlib import Path

from bind_current_existing_font_copies import pointer
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors

CATALOG = 'unity/Assets/Game/Resources/Map14/Native/roadblock-display-catalog.asset'
HISTORY = 'assets/reference/npc-assistance/roadblock-source-manifest.json'
NATIVE = 'assets/reference/npc-assistance/current-roadblock-native-prefabs-source-manifest.json'
ICONS = 'assets/reference/npc-assistance/current-roadblock-dialog-icons-source-manifest.json'
RECEIPT = 'assets/reference/npc-assistance/current-roadblock-display-catalog-source-manifest.json'


def bind(selection_work):
    assert selection_work.parent == ROOT / 'output/validation'
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(selection_work, source)
    for name in (NATIVE, ICONS):
        installed.add_receipt(name)
    output = installed.historical(CATALOG, HISTORY)
    data = installed.body(CATALOG)
    # YAML 1.1 treats this unquoted Unity string as an underscored decimal.
    assert data['manifest'] == 884156692
    assert b'  manifest: 884_156692\n' in installed.read(CATALOG).replace(b'\r\n', b'\n')
    assert [r['classId'] for r in data['entries']] == [8625, 8626, 8634, 8637, 8633]
    code_root = source.prepared_path / 'official-code'
    constructors = Constructors(code_root)
    tables, bindings = {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def table(name, constructor):
            obj = apk.asset('config_luban_map', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            rows = constructors.table(raw, constructor)
            tables[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=constructor)
            return rows

        areas = [dict(area=r['Area'], areaTag=r['AreaTag']) for r in table('map_area', 'TbMapAreaInfo') if r['ClassId'] == 14]
        assert data['areas'] == areas
        backgrounds = [r for r in table('map_ui_display', 'TbMapUIDisplayInfo') if r['MapClassId'] == 14]
        assert [r['areaTag'] for r in data['backgrounds']] == [r['AreaTag'] for r in backgrounds]
        for entry in data['entries']:
            for field, receipt in (('prefab', NATIVE), ('dialogIcon', ICONS)):
                name = installed.dependency(entry[field])
                proof = installed.dependencies[name]['proof']
                assert proof['receipt'] == receipt
                document, _ = installed.owner(receipt)
                value = pointer(document, proof['pointer'])
                assert value['path'] == name
                original = value['source']
                obj, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
                assert apk.provenance(obj) == original
                assert sha(obj.get_raw_data()) == value['object_sha256']
                expected = str(entry['classId']) + ('_14_view' if field == 'prefab' else '_14_DialogIcon')
                assert obj.read().m_Name == expected
                bindings.append(dict(classId=entry['classId'], field=field, path=name, source=original,
                    object_sha256=sha(obj.get_raw_data()), reference=entry[field]))
        for local, official in zip(data['backgrounds'], backgrounds):
            name = installed.dependency(local['sprite'])
            proof = installed.dependencies[name]['proof']
            document, _ = installed.owner(proof['receipt'])
            value = pointer(document, proof['pointer'])
            sprite_name = official['MapBgPath'].rsplit('/', 1)[-1]
            obj, = [o for o in apk.objects('defaultpackage_assets_image_ui_itemnotes.bundle')
                if o.type.name == 'Sprite' and o.read().m_Name == sprite_name]
            actual = apk.provenance(obj)
            consumers = value['native_consumers']
            assert any(c['row'] == official and any(s['source'] == actual
                and s['object_sha256'] == sha(obj.get_raw_data()) for s in c['sources'])
                for c in consumers), (name, sprite_name)
            bindings.append(dict(areaTag=local['areaTag'], official=official, path=name,
                source=actual, object_sha256=sha(obj.get_raw_data()), reference=local['sprite']))
        audio = installed.dependency(data['activationSound'])
    script = installed.path(data['m_Script'])
    assert script == 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialRoadblockDisplayCatalog.cs'
    installed.read(script)
    installed.read(script + '.meta')
    # Source version checks in existing consumers keep this historical label;
    # actual current inputs are recorded separately from that compatibility field.
    installed.read('unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.RoadblockDisplays.cs')
    code_paths = [next(p for p in (code_root / 'common-source' / folder / (name + '.cs')
        for folder in ('Common', 'Common.LubanGen')) if p.is_file()) for name in constructors.sources]
    official_code = source.verify_code_files(sorted(set(code_paths)))
    proof_tool = 'scripts/current_installed_output_proofs.py'
    installed.inputs[proof_tool] = sha((ROOT / proof_tool).read_bytes())
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/official_tables.py',
                 'scripts/current_native_apk.py', 'scripts/inventory_resource_source_versions.py',
                 'scripts/bind_current_existing_font_copies.py', 'scripts/prepare_current_partner_native.py'):
        installed.read(name)
    installed.verify()
    for name, digest in official_code.items():
        assert sha((ROOT / name).read_bytes()) == digest
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs,
        official_code=official_code, outputs=[output], tables=tables, current_bindings=bindings,
        dependencies=list(installed.dependencies.values()), activation_audio=audio,
        retained_consumer_tag='884_156692', format_changed=False,
        operation='Bind only the existing roadblock catalog. All five display/icon pairs match actual current native names and complete current output receipts; all 115 ordered area labels and five background mappings match current tables. Backgrounds resolve to the exact current Sprite objects, and activation audio uses its complete current output receipt. Preserve ordered references, payload, GUID and historical consumer compatibility tag; actual current source identity is separate. No new resources or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound roadblock display catalog: five display/icon pairs, 115 areas, five backgrounds and activation audio.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
