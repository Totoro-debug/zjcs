"""Extract actual ground, house-exterior and bed bindings for isolated checks."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from official_apk import Apk
from current_component_schemas import CurrentSchemas
from validation_workspace import validation_root


def prepare(stage):
    stage = Path(stage).resolve()
    if not stage.is_relative_to(validation_root()) or stage == validation_root() or not stage.is_dir():
        raise ValueError('Select an existing isolated validation session')
    schemas = CurrentSchemas()
    values = []
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Use the selected current home navigation assets')
        selected = []
        groups = [('Ground', 'defaultpackage_assets_prefabs_home_dynamic_theme_ground.bundle', '/ground.prefab')]
        groups += [('HouseOutside','defaultpackage_assets_prefabs_home_dynamic_theme_houseoutside.bundle','/houseoutside.prefab')]
        groups += [(name, 'defaultpackage_assets_prefabs_home_dynamic_furniture_bed.bundle', '/' + name.lower() + '.prefab')
            for name in ('Bed', 'Bed1stAnniversary', 'BedChineseOdyssey', 'BedChineseStyle', 'BedChristmas', 'BedHalloween', 'BedNon_Human')]
        for group, bundle, suffix in groups:
            candidates = { (obj.deref().assets_file.name, obj.path_id): obj.deref()
                for path, obj in apk.container(bundle) if path.lower().endswith(suffix)
                and obj.type.name == 'GameObject' and obj.read().m_Name == group }
            root, = candidates.values()
            pending = [root]
            while pending:
                game_object = pending.pop().read()
                for entry in game_object.m_Component:
                    obj = entry.component.deref()
                    if obj.type.name == 'Transform':
                        pending.extend(child.read().m_GameObject.deref() for child in obj.read().m_Children)
                    elif obj.type.name == 'MonoBehaviour':
                        selected.append((group, obj))
        for group, obj in selected:
            if obj.type.name != 'MonoBehaviour':
                continue
            mono = obj.read(check_read=False)
            kind = mono.m_Script.read().m_ClassName
            if kind not in ('HomeBindingAuthoring', 'HomeUnitSpaceOverrideData'):
                continue
            fields = schemas.read(obj)
            def normalize(value):
                if isinstance(value, dict):
                    return {key: bool(item) if key == 'IsRouteNode' else normalize(item) for key, item in value.items()}
                if isinstance(value, list):
                    return [normalize(item) for item in value]
                return value
            fields = normalize(fields)
            transform, = [entry.component.read() for entry in mono.m_GameObject.read().m_Component
                if entry.component.type.name == 'Transform']
            chain = []
            while transform:
                chain.append(dict(position={key: getattr(transform.m_LocalPosition, key) for key in 'xyz'},
                    rotation={key: getattr(transform.m_LocalRotation, key) for key in 'xyzw'},
                    scale={key: getattr(transform.m_LocalScale, key) for key in 'xyz'}))
                transform = transform.m_Father.read() if transform.m_Father.path_id else None
            values.append(dict(group=group, kind=kind, fields=json.dumps(fields, ensure_ascii=False), chain=chain,
                source=apk.provenance(obj)))
    if not values:
        raise ValueError('The actual default ground has no home binding authoring')
    target = stage / 'native-bindings.json'
    target.write_text(json.dumps(dict(items=values), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Current ground/exterior/bed binding components:', len(values))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', required=True)
    prepare(parser.parse_args().stage)
