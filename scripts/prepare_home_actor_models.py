"""Recover Home models and their formal world counterpart through current native schemas."""
import argparse
import hashlib
import json
from pathlib import Path

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from prepare_unity_map13_sources import encode, meta


MODELS = {
    'PlayerModel_Home': 'Assets/Prefabs/Appearance/Player/PlayerModel_Home.prefab',
    'HomeNpcModel_8402': 'Assets/Prefabs/Appearance/Npc/8402/HomeNpcModel_8402.prefab',
    'WorldNpc_8402': 'Assets/Prefabs/Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/8402_view.prefab',
}
DESTINATION = ROOT / 'unity/Assets/Official/Home/Source'
RECEIPT = ROOT / 'assets/reference/character-creation/home-actor-models-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    schemas = CurrentSchemas()
    with Apk.current() as apk:
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage'))
        proofs, outputs, application = {}, {}, set()

        def identity(obj):
            return dict(source=apk.provenance(obj), payload_sha256=sha(obj.get_raw_data()))

        for name, path in MODELS.items():
            row, = [row for row in assets if row['path'] == path]
            root, = [ptr.deref() for asset_path, ptr in apk.container(row['bundle'])
                if asset_path == path and ptr.deref().type.name == 'GameObject']
            nodes, objects, references = [], {}, []

            def visit(obj, parent):
                game_object = obj.read()
                objects[obj.path_id] = obj
                components, children = [], []
                for entry in game_object.m_Component:
                    component = entry.component.deref()
                    objects[component.path_id] = component
                    kind = component.type.name
                    if kind == 'MonoBehaviour':
                        script = component.read(check_read=False).m_Script.read()
                        kind = (script.m_Namespace + '.' if script.m_Namespace else '') + script.m_ClassName
                        fields = schemas.read(component)
                        source = apk.source.prepared_path / 'official-code/client-source' / (
                            (script.m_Namespace + '/' if script.m_Namespace else '') + script.m_ClassName + '.cs')
                        if source.is_file():
                            application.add(source)
                    else:
                        fields = component.read_typetree()
                    components.append(dict(type=kind, fields=fields, **identity(component)))
                    references.append((component, fields))
                    if component.type.name == 'Transform':
                        children.extend(component.read().m_Children)
                nodes.append(dict(parent=parent, name=game_object.m_Name,
                    game_object=dict(fields=obj.read_typetree(), **identity(obj)), components=components))
                for child in children:
                    visit(child.read().m_GameObject.deref(), str(obj.path_id))

            visit(root, None)
            dependencies = {}

            def external(owner, value, field=''):
                if isinstance(value, dict):
                    if set(value) == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID'] or field == 'm_Script':
                            return
                        if value['m_FileID'] == 0 and value['m_PathID'] in objects:
                            return
                        target = PPtr(**value, assetsfile=owner.assets_file).deref()
                        key = target.assets_file.name + ':' + str(target.path_id)
                        record = dependencies.setdefault(key, dict(type=target.type.name, **identity(target), bindings=[]))
                        record['bindings'].append(dict(owner=str(owner.path_id), field=field))
                        return
                    for key, item in value.items():
                        external(owner, item, key if not field else field + '/' + key)
                elif isinstance(value, list):
                    for index, item in enumerate(value):
                        external(owner, item, field + '/' + str(index))

            for owner, fields in references:
                external(owner, fields)
            raw = encode(dict(path=path, nodes=nodes))
            output = DESTINATION / (name + '-source.json')
            outputs[output.relative_to(ROOT).as_posix()] = sha(raw)
            (work / output.name).write_bytes(raw)
            proofs[name] = dict(asset=row, root=identity(root), external_references=dependencies)
            print('Recovered', name, len(nodes), 'native nodes;', len(dependencies), 'external bindings', flush=True)
        sources = apk.source.verify_code_files(sorted(application))
        for path in (Path(__file__), ROOT / 'scripts/current_component_schemas.py', ROOT / 'scripts/official_unity_schema.py'):
            sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=apk.version, sources=sources, models=proofs, schema_records=schemas.records,
            outputs=outputs, scope='Original complete model hierarchies and immediate external reference identities; resource conversion and runtime binding are separate.')
        (work / RECEIPT.name).write_bytes(encode(receipt))


def install(work):
    from official_source import OfficialSource
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    if receipt['manifest'] != OfficialSource().version:
        raise ValueError('Staged Home model source differs from the selected input')
    for relative, digest in receipt['sources'].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('Home model extraction input changed: ' + relative)
    for relative, digest in receipt['outputs'].items():
        path = ROOT / relative
        raw = (work / path.name).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Staged Home model changed: ' + relative)
        path.write_bytes(raw)
        meta(path)
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
