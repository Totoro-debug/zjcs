"""Recover the selected client's common world UI for the initial island."""
from official_source import current_version
import argparse

from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas
from home_particle_schema import load as load_particle_schema
from map11_support_ui import load_support_ui
from prepare_unity_map13_sources import encode, meta, sha, source_path, write


def prepare_context():
    apk = Apk.current()
    if apk.version != current_version():
        raise ValueError('Initial island UI requires the selected official source')
    code = apk.source.prepared_path / 'official-code'
    schemas = ScriptSchemas(code_root=code)
    load_particle_schema(schemas)
    support = load_support_ui(apk, schemas, 10, code)
    trees, proofs, resources, _, _, _, _, exporter = support
    source, prefabs = dict(trees), dict(proofs)
    native, _ = exporter.object_tree('WorldCanvas', 'prefabs_ui_map_world')
    nodes = native['nodes']
    for node in nodes:
        node['children'] = []
    for node in nodes[1:]:
        nodes[node['parentIndex']]['children'].append(node)
    source['WorldCanvas'] = nodes[0]
    prefabs['WorldCanvas'] = dict(native['source'], path=native['source_path'])
    folder = ROOT / 'unity/Assets/Official/World/Map/10/Source'
    path = folder / 'ui-prefabs.json'
    receipt = folder / 'ui-prefabs-source-manifest.json'
    raw = encode(source)
    manifest = dict(manifest=apk.version, mapClassId=10,
        operation='Recover original island world UI hierarchy and component references. Native Windows bindings and runtime behavior require separate verification.',
        prefabs=prefabs, resources=dict(resources, **exporter.resources), output_sha256=sha(raw),
        assemblies={name: dict(path=source_path(code / 'managed/decoded' / name),
                              sha256=sha((code / 'managed/decoded' / name).read_bytes()))
                    for name in ('Assembly-CSharp.dll', 'Framework.dll', 'Console.dll')})
    write(path, raw)
    write(receipt, encode(manifest))
    meta(path)
    meta(receipt)
    print('Map10 current world UI:', len(source), 'prefab hierarchies', flush=True)
    return path, receipt, raw, manifest, source, apk, schemas, support


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources-only', action='store_true')
    if parser.parse_args().sources_only:
        prepare_context()
    else:
        from prepare_unity_map11_ui import build
        build(10)
