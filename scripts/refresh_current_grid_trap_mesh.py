"""Replace the existing trap Mesh through its current native particle consumer."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents, same_native_fields, same_format
from bind_current_existing_mesh_payloads import self_contained


HISTORICAL = 'assets/reference/battle-animation/grid-entity-assets-source-manifest.json'
DEST = 'unity/Assets/Official/Combat/GridEntities/Resources/Combat/GridEntities/'
MESH = DEST + 'Effect/models/SM_Common_Zhh_002.asset'
PREFAB = DEST + 'Prefabs/EcEntity/Fight/FightSkill/62300/playable62303_trap.prefab'
RECEIPT = 'assets/reference/battle-animation/current-grid-trap-mesh-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, name
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    historical = json.loads(read(HISTORICAL))
    old, meta, prefab_raw = read(MESH), read(MESH + '.meta'), read(PREFAB)
    expected = {r['path']: r['sha256'] for r in historical['outputs']}
    assert expected[MESH] in (sha(old), sha(old.replace(b'\r\n', b'\n')))
    assert expected[PREFAB] in (sha(prefab_raw), sha(prefab_raw.replace(b'\r\n', b'\n')))
    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
    graph = documents(prefab_raw)
    consumers = []
    for document in graph.values():
        renderer = document.get('ParticleSystemRenderer', {})
        if renderer.get('m_Mesh', {}).get('guid') != guid:
            continue
        go = graph[renderer['m_GameObject']['fileID']]['GameObject']
        transform = next(graph[r['component']['fileID']]['Transform'] for r in go['m_Component']
            if graph[r['component']['fileID']]['__class__'] == 4)
        names = [go['m_Name']]
        while transform['m_Father']['fileID']:
            transform = graph[transform['m_Father']['fileID']]['Transform']
            names.insert(0, graph[transform['m_GameObject']['fileID']]['GameObject']['m_Name'])
        consumers.append(tuple(names))
    assert len(consumers) == 1
    cache = source.prepared_path / 'native-conversion'
    export_path = cache / 'native-export/ExportedProject/Assets/Effect/models/SM_Common_Zhh_002.asset'
    export_name = export_path.relative_to(ROOT).as_posix()
    native_receipt_name = (cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    native_receipt = json.loads(read(native_receipt_name))
    assert native_receipt['manifest'] == source.version
    exported = read(export_name)
    assert sha(exported) == next(r['sha256'] for r in native_receipt['outputs']
        if r['path'] == export_path.relative_to(cache / 'native-export').as_posix())
    before, after = next(iter(documents(old).values())), next(iter(documents(exported).values()))
    assert before['__class__'] == after['__class__'] == 43
    assert before['__id__'] == after['__id__'] == 4300000
    same_format(before['Mesh'], after['Mesh'])
    assert not re.search(rb'guid: [a-f0-9]{32}', exported)
    current = []
    with CurrentNativeApk(cache, source.version) as apk:
        root = apk.asset('prefabs_ecentity_fight_fightskill_62300', '/playable62303_trap.prefab')

        def visit(obj, names=()):
            go = obj.read()
            names = names + (go.m_Name,)
            for entry in go.m_Component:
                component = entry.component.deref()
                if component.type.name == 'ParticleSystemRenderer' and names in consumers:
                    mesh = component.read().m_Mesh.deref()
                    assert mesh.type.name == 'Mesh'
                    fields = mesh.read_typetree(check_read=True)
                    self_contained(fields)
                    same_native_fields(fields, after['Mesh'])
                    current.append(dict(hierarchy=list(names), consumer=apk.provenance(component),
                        source=apk.provenance(mesh), object_sha256=sha(mesh.get_raw_data())))
                elif component.type.name == 'Transform':
                    for child in component.read().m_Children:
                        visit(child.read().m_GameObject.deref(), names)

        visit(root)
        assert len(current) == 1
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    raw = exported.replace(b'\r\n', b'\n')
    if b'\r\n' in old:
        raw = raw.replace(b'\n', b'\r\n')
    staged = work / 'current-grid-trap.asset'
    staged.write_bytes(raw)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    (ROOT / MESH).write_bytes(raw)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/refresh_current_grid_trap_mesh.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=[dict(path=p, sha256=s) for p, s in sorted(inputs.items()) if p != MESH],
        outputs=[dict(path=MESH, previous_sha256=sha(old), sha256=sha(raw), meta_sha256=sha(meta), sources=current,
            previous_vertex_channels=before['Mesh']['m_VertexData']['m_Channels'],
            current_vertex_channels=after['Mesh']['m_VertexData']['m_Channels'])],
        validation=dict(required=True, status='pending', reason='Native vertex attribute layout changes: restore normal channel and the actual UV offset.'),
        operation='Replace only the existing Mesh with the hash-verified current export, independently comparing all current native fields through its actual 62303 trap particle consumer. Preserve local path, GUID, local fileID and YAML schema. The changed vertex attribute layout requires Unity import and actual particle playback/render validation. The incomplete global exporter and other trap assets are not certified. No unused resources are installed.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Replaced existing current trap Mesh:', MESH, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    replace(parser.parse_args().work)
