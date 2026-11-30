"""Recover material-property references for a caller's verified actor source."""
from hashlib import sha256
from UnityPy.classes import PPtr


def recover(apk, schemas, entities):
    sources, actors, omitted = {}, [], []

    def record(obj):
        sources[obj.assets_file.name + ':' + str(obj.path_id)] = dict(
            source=apk.provenance(obj), payload_sha256=sha256(obj.get_raw_data()).hexdigest())
        return obj

    def location(obj):
        if isinstance(obj, PPtr): obj = obj.deref()
        go = obj if obj.type.name == 'GameObject' else obj.read(check_read=False).m_GameObject.deref()
        transform, = [ref.component.deref() for ref in go.read().m_Component if ref.component.type.name == 'Transform']
        value = record(transform).read()
        parent = location(value.m_Father.read().m_GameObject) + '/' if value.m_Father.path_id else ''
        return parent + record(go).read().m_Name

    for entity in entities:
        families = [family for family in ('fightcharacter', 'fightmonster', 'fightpet', 'fightnpc', 'fightother')
            if f'defaultpackage_assets_prefabs_ecentity_fight_{family}_{entity}.bundle' in apk.index]
        assert len(families) == 1, ('Original actor family is ambiguous', entity)
        properties = [obj for obj in apk.objects(f'prefabs_ecentity_fight_{families[0]}_{entity}')
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'MeshMaterialProperty']
        if not properties:
            omitted.append(dict(entityId=entity, reason='Original prefab has no material-property component.'))
            continue
        prop, = properties
        value = schemas.read(record(prop))
        assert location(prop) == str(entity), ('Original material-property root differs', entity)
        row = dict(entityId=entity, enabled=bool(value['m_Enabled']))
        for field, name in (('MeshRenderer', 'renderer'), ('mAppearanceRenderer', 'appearance'), ('mAppearanceRendererLite', 'appearanceLite')):
            row[name] = None
            if value[field]['m_PathID']:
                target = record(PPtr(**value[field], assetsfile=prop.assets_file).deref())
                path = location(target)
                assert path.startswith(str(entity) + '/')
                row[name] = path.split('/', 1)[1]
        # MeshMaterialProperty can collect materials from either original
        # appearance component without a direct MeshRenderer reference.
        if row['renderer'] is None and row['appearance'] is None and row['appearanceLite'] is None:
            raise ValueError('Original actor material collection is unbound: ' + str(entity))
        actors.append(row)
    return dict(manifest=apk.version, actors=actors), dict(manifest=apk.version, sources=sources,
        schemas=schemas.records, omitted=omitted)
