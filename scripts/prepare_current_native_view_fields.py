"""Install the view switches recovered from the complete current native skill conversion."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_battle_entity_views import current_battle_schemas
from prepare_battle_scene_appearance_runtime import identity, write_changed


def current_role_filters():
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    original = source.prepared_path / 'official-code/client-source/CustomDamageUITypeFilter.cs'
    code = source.verify_code_files([original])
    fields = re.findall(r'(?m)^\s*public bool (\w+);$', original.read_text('utf-8-sig'))
    assert fields == ['IsCrit', 'IsBlock', 'IsDodge', 'IsBlinding', 'IsImmunity', 'IsBreakResilience', 'IsTrueDamage']
    schemas, schema_inputs, schema_tools = current_battle_schemas()
    rows, inputs = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        bundles = [(name, re.search(r'_fight(monster|npc|character|pet)_([^/]+)\.bundle$', name))
                   for name in sorted(apk.index)]
        for bundle, role in bundles:
            if role is None:
                continue
            roots = [(match, pointer.deref()) for path, pointer in apk.container(bundle)
                     if (match := re.search(r'/prefabs/ecentity/fight/fight(monster|npc|character|pet)/([^/]+)\.prefab$', path, re.I))]
            roots = [(match, root) for match, root in roots if root.type.name == 'GameObject' and any(
                (component := reference.component.deref()).type.name == 'MonoBehaviour'
                and component.read(check_read=False).m_Script.read().m_ClassName == 'MyEntity'
                for reference in root.read().m_Component)]
            if not roots:
                continue  # A folder bundle can contain only animation/model assets.
            filters = { (root.assets_file.name, root.path_id): [] for _, root in roots }
            evidence = {key: [] for key in filters}
            for obj in apk.objects(bundle):
                if obj.type.name != 'MonoBehaviour':
                    continue
                native = obj.read(check_read=False)
                if native.m_Script.read().m_ClassName != 'CustomDamageUITypeFilter':
                    continue
                owner = native.m_GameObject.deref()
                key = owner.assets_file.name, owner.path_id
                assert key in filters, ('Role filter moved off its root', bundle)
                component = schemas.read(obj)
                assert all(type(component[name]) in (bool, int) and component[name] in (0, 1) for name in fields)
                filters[key].append({name: bool(component[name]) for name in fields})
                evidence[key].append(dict(source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), fields=component))
            for role, root in roots:
                key = root.assets_file.name, root.path_id
                values = filters[key]
                assert len(values) <= 1, ('Multiple role filters require ordered binding', bundle)
                rows.append(dict(kind=role[1].lower(), entity=role[2], has_filter=bool(values), filter=values[0] if values else None))
                inputs.append(dict(source=apk.provenance(root), filters=evidence[key]))
    assert len({(row['kind'], row['entity']) for row in rows}) == len(rows), 'Duplicate current role identity'
    assert rows
    return rows, dict(input_union=identity(cache / 'source-manifest.json'), sources=code, inputs=inputs,
        fields=fields, schema_inputs=schema_inputs, schema_tools=schema_tools,
        reader=identity(ROOT / 'scripts/current_native_apk.py'),
        schema_readers=[identity(ROOT / 'scripts' / name) for name in
                        ('current_battle_entity_views.py', 'current_component_schemas.py', 'official_unity_schema.py')],
        format_changed=False)


def build():
    receipt = ROOT / 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json'
    native = json.loads(receipt.read_bytes())
    assert native['manifest'] == current_version()
    fields = native['verified_reused_view_fields']
    skill_rows = [row for row in fields if 'skillEntityId' in row]
    damage_rows = [row for row in fields if 'damage_entity_id' in row]
    catalog_path = ROOT / 'unity/Assets/Game/Resources/Combat/skill-native-graphs.json'
    assert identity(catalog_path) in native['outputs']
    catalog = json.loads(catalog_path.read_bytes())
    assert {row['skillEntityId'] for row in skill_rows} == {row['skill_entity_id'] for row in catalog['skills']}
    assert {row['damage_entity_id'] for row in damage_rows} == {row['damage_entity_id'] for row in catalog['damages']}
    selected = {row['skillEntityId'] for row in skill_rows} | {row['damage_entity_id'] for row in damage_rows}
    selected_keys = {f'skills:{row["skillEntityId"]}' for row in skill_rows} | {f'damages:{row["damage_entity_id"]}' for row in damage_rows}
    bindings = [row for row in native['current_native_bindings'] if row['entity_id'] in selected]
    for row in bindings:
        assert identity(ROOT / row['converted']['path']) == row['converted']
    folder = ROOT / 'unity/Assets/Game/Resources/Combat'
    skills = folder / 'skill-entity-views.json'
    visibility = folder / 'damage-visibility.json'
    previous = json.loads(visibility.read_bytes())
    roles, role_sources = current_role_filters()
    existing = ROOT / 'assets/reference/battle-animation/current-native-view-fields-source-manifest.json'
    write_changed(skills, json.dumps(dict(manifest=native['manifest'], skills=skill_rows), indent=2) + '\n')
    previous['manifest'] = native['manifest']
    previous['damage'] = damage_rows
    previous['roles'] = roles
    write_changed(visibility, json.dumps(previous, ensure_ascii=False, indent=2) + '\n')
    outputs = []
    for path in (skills, visibility):
        metadata = Path(str(path) + '.meta')
        metadata.write_bytes(metadata.read_bytes().replace(b'\r\n', b'\n'))
        outputs.extend([identity(path), identity(metadata)])
    # Copy the native evidence instead of referring back to the mutable graph
    # receipt: future graph conversions consume these two configuration files.
    proof = dict(manifest=native['manifest'], generator=identity(Path(__file__)),
        native_export_receipt=native['native_export_receipt'],
        original_entities=[row for row in native['originals'] if row['id'] in selected_keys],
        native_bindings=bindings,
        managed_sources=[row for row in native['current_managed_views']['registrations'] if row['entity_id'] in selected],
        schema_inputs=native['current_managed_views']['schema_inputs'],
        recovered_fields=fields, current_role_fields=role_sources, outputs=outputs,
        operation='Copy current native skill replay/position and damage hide/zero switches in the installed formats. '
                  'Extract the existing seven boolean role filter fields from current verified native role prefabs; retain their JSON format.')
    write_changed(existing, json.dumps(proof, ensure_ascii=False, indent=2) + '\n')
    print('Current native view switches installed:', len(skill_rows), len(damage_rows))


if __name__ == '__main__':
    build()
