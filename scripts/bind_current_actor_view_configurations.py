"""Bind existing actor material/visibility projections to equal current native fields."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource


PROFILES = {
    'materials': ('unity/Assets/Game/Resources/Combat/actor-material-bindings.json', 'actors',
        'assets/reference/battle-animation/current-actor-material-bindings-source-manifest.json'),
    'visibility': ('unity/Assets/Game/Resources/Combat/character-visibility-bindings.json', 'roles',
        'assets/reference/battle-scenes/current-character-visibility-source-manifest.json'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work, profile):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    target, field, receipt = PROFILES[profile]
    assert not (ROOT / receipt).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert target not in dirty and target + '.meta' not in dirty
    raw = (ROOT / target).read_bytes()
    old = json.loads(raw)
    source = OfficialSource()
    assert old['manifest'] != source.version and set(old) == {'manifest', field}
    code_path = source.prepared_path / 'code-manifest.json'
    code_raw = code_path.read_bytes()
    code = json.loads(code_raw)
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    inputs = {code_path.relative_to(ROOT).as_posix(): sha(code_raw)}
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        path = managed / name
        assert sha(path.read_bytes()) == row['decoded_sha256']
        inputs[path.relative_to(ROOT).as_posix()] = row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    rows, originals, objects = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            objects.setdefault(key, dict(source=apk.provenance(obj), type=obj.type.name,
                object_sha256=sha(obj.get_raw_data())))
            return key

        paths = {}

        def location(go):
            key = record(go)
            if key in paths:
                return paths[key]
            value = go.read()
            transform, = [ref.component.deref() for ref in value.m_Component
                if ref.component.deref().type.name in ('Transform', 'RectTransform')]
            record(transform)
            parent = transform.read().m_Father
            path = (location(parent.read().m_GameObject.deref()) + '/' if parent.path_id else '') + value.m_Name
            paths[key] = path
            return path

        for index, installed in enumerate(old[field], 1):
            if profile == 'materials':
                entity = installed['entityId']
                bundles = ['defaultpackage_assets_prefabs_ecentity_fight_' + family + '_' + str(entity) + '.bundle'
                    for family in ('fightcharacter', 'fightmonster', 'fightpet')]
                bundle, = [name for name in bundles if name in apk.index]
            else:
                entity = installed['prefab']
                bundles = ['defaultpackage_assets_prefabs_ecentity_fight_' + family + '_' + entity + '.bundle'
                    for family in ('fightcharacter', 'fightmonster')]
                bundle, = [name for name in bundles if name in apk.index]
            components = [(obj, obj.read(check_read=False).m_Script.read().m_ClassName)
                for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour']
            if profile == 'materials':
                component, = [obj for obj, name in components if name == 'MeshMaterialProperty'
                    and location(obj.read(check_read=False).m_GameObject.deref()) == str(entity)]
                record(component)
                data = schemas.read(component)
                result = dict(entityId=entity, enabled=bool(data['m_Enabled']))
                for native, key in [('MeshRenderer', 'renderer'), ('mAppearanceRenderer', 'appearance'),
                        ('mAppearanceRendererLite', 'appearanceLite')]:
                    value = data[native]
                    result[key] = None
                    if value['m_PathID']:
                        obj = PPtr(**value, assetsfile=component.assets_file).deref()
                        record(obj)
                        path = location(obj.read(check_read=False).m_GameObject.deref())
                        assert path.startswith(str(entity) + '/')
                        result[key] = path[len(str(entity)) + 1:]
                originals.append(dict(entity=entity, component=record(component), fields=data))
            else:
                found = []
                for component, name in components:
                    if name != 'ECViewDriver':
                        continue
                    data = schemas.read(component)
                    assert data['references']['version'] == 2
                    references = {row['rid']: row for row in data['references']['RefIds']}
                    for pointer in data['mECViews']:
                        reference = references.get(pointer['rid'])
                        if not reference or reference['type'] != dict(asm='Assembly-CSharp', ns='', **{'class': 'ECFightRoleCharacterView'}):
                            continue
                        parts = []
                        for value in reference['data']['mDelayVisibilityParts']:
                            parts.append(None if not value['m_PathID'] else
                                location(PPtr(**value, assetsfile=component.assets_file).deref()))
                        go = component.read(check_read=False).m_GameObject.deref()
                        record(go)
                        found.append(dict(prefab=entity, root=go.read().m_Name, parts=parts))
                        originals.append(dict(prefab=entity, driver=record(component), managed_reference=reference))
                result, = found
            rows.append(result)
            if index == 1 or index % 32 == 0:
                print('Read existing current actor views:', profile, index, '/', len(old[field]), flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    if canonical(rows) != canonical(old[field]):
        (work / (profile + '-current-fields.json')).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise ValueError('Current paths or field values changed; review paired installed prefab bindings: ' + profile)
    assert raw.count(old['manifest'].encode()) == 1
    payload = raw.replace(old['manifest'].encode(), source.version.encode())
    output = dict(path=target, previous_sha256=sha(raw), sha256=sha(payload),
        meta_sha256=sha((ROOT / (target + '.meta')).read_bytes()))
    loader_binding, loader_update = None, None
    if profile == 'visibility':
        name = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleSceneView.Visibility.cs'
        assert name not in dirty and name + '.meta' not in dirty
        before_loader = (ROOT / name).read_bytes()
        token = ('catalog?.manifest != "' + old['manifest'] + '"').encode()
        assert before_loader.count(token) == 1
        after_loader = before_loader.replace(token, ('catalog?.manifest != "' + source.version + '"').encode())
        loader_binding = dict(path=name, previous_sha256=sha(before_loader), sha256=sha(after_loader),
            meta_sha256=sha((ROOT / (name + '.meta')).read_bytes()), scope='Only the accepted visibility configuration source marker')
        loader_update = name, before_loader, after_loader
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / target).read_bytes() == raw
    assert sha((ROOT / (target + '.meta')).read_bytes()) == output['meta_sha256']
    (work / (profile + '-preimage.json')).write_bytes(raw)
    if loader_update:
        name, before_loader, after_loader = loader_update
        assert (ROOT / name).read_bytes() == before_loader
        (ROOT / name).write_bytes(after_loader)
    (ROOT / target).write_bytes(payload)
    (ROOT / receipt).write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=[output], loader_binding=loader_binding, objects=objects,
        original_views=originals, schemas=schemas.records,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read only installed actor rows from their actual current native components. Follow the active registered character views and real GameObject/Transform ancestry, preserving array order and null references. Require complete typed equality of existing configuration values before updating the source marker and matching loader guard. Preserve Unity paths, GUIDs, fields and format. Runtime implementation and prefab payload provenance remain separate; no unused conversion or same-format runtime validation.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound current actor view configuration:', profile, len(rows), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    args = parser.parse_args()
    bind(args.work, args.profile)
