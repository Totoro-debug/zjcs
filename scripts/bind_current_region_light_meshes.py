"""Retain existing region light meshes when their complete generation inputs match."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_mainline_fog import decode_light
from prepare_unity_map10_entities import json_bytes


RECEIPT = 'assets/reference/official-map/current-region-light-meshes-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    source = OfficialSource()
    target = ROOT / RECEIPT
    assert not target.exists(), target
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    outputs, maps = [], []

    def read(name):
        assert name not in dirty, name
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    for name in ('scripts/prepare_mainline_fog.py', 'scripts/prepare_unity_map10_entities.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py'):
        read(name)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (11, 12):
            previous_path = f'assets/reference/official-map/map{map_id}-light-meshes-source-manifest.json'
            previous = json.loads(read(previous_path))
            folder = f'unity/Assets/Official/World/Map/{map_id}/Resources/Map{map_id}/Fog/'
            data = json.loads(read(folder + 'region-lights.json'))
            generated = []
            for region in data['regions']:
                for light in region.get('lights', [region['light']]):
                    row = dict(region=region['region'], shape=light['shape'], falloff=light['falloff'])
                    if map_id == 12:
                        row['assetName'] = 'LightRegion' + str(region['region']) + ('_' + str(light['node']) if light['day'] else '')
                    generated.append(row)
            # Recover the exact historical input, rather than merely assuming
            # unchanged shape JSON generated the existing installed buffers.
            assert sha(json_bytes(dict(regions=generated))) == previous['meshInputSha256'], map_id
            expected = {r['path']: r['sha256'] for r in previous['outputs']}
            installed = set()
            roots = {int(path.rsplit('LightRegion', 1)[-1].split('.')[0]): ptr.deref()
                for path, ptr in apk.container(f'partition_mapground_{map_id}_extensions')
                if '/LightRegion' in path and path.endswith('.prefab')}
            for region in data['regions']:
                lights = {}

                def visit(obj, path=()):
                    go = obj.read()
                    path = path + (go.m_Name,)
                    transform = None
                    for ref in go.m_Component:
                        component = ref.component.deref()
                        if component.type.name in ('Transform', 'RectTransform'):
                            transform = component.read()
                        elif component.type.name == 'MonoBehaviour':
                            kind = component.read(check_read=False).m_Script.read().m_ClassName
                            if kind == 'Light2D':
                                assert path not in lights
                                lights[path] = component
                    assert transform is not None
                    for child in transform.m_Children:
                        visit(child.read().m_GameObject.deref(), path)

                visit(roots[region['region']])
                for light in region.get('lights', [region['light']]):
                    node = light['node']
                    names = []
                    while node >= 0:
                        names.insert(0, region['nodes'][node]['name'])
                        node = region['nodes'][node]['parent']
                    component = lights[tuple(names)]
                    native = decode_light(component.get_raw_data())
                    assert json_bytes(native) == json_bytes({key: light[key] for key in native}), (map_id, region['region'])
                    asset = 'LightRegion' + str(region['region']) + ('_' + str(light['node']) if light.get('day') else '')
                    name = folder + 'Meshes/' + asset + '.asset'
                    raw = read(name)
                    assert expected[name] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), name
                    meta = read(name + '.meta')
                    installed.add(name)
                    outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta),
                        map_class_id=map_id, region=region['region'], light_path=list(names),
                        source=apk.provenance(component), object_sha256=sha(component.get_raw_data()),
                        generation_input_sha256=sha(json_bytes(dict(shape=native['shape'], falloff=native['falloff']))),
                        previous_receipt=previous_path, format='Existing generated Unity Mesh bytes and metadata retained'))
            assert installed == expected.keys(), map_id
            maps.append(dict(map_class_id=map_id, generation_input_sha256=previous['meshInputSha256'],
                original_generation_pipeline=dict(editor=previous['editor'], unity_graphics=previous['unityGraphics'],
                    mathematics=previous['mathematics'], converter=previous['converter'], editor_tool=previous['editorTool'])))
            print('Bound existing current region light meshes:', map_id, len(installed), flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_region_light_meshes.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=[dict(path=p, sha256=s) for p, s in sorted(inputs.items()) if '/Meshes/' not in p],
        maps=maps, outputs=outputs,
        operation='Existing region light Mesh outputs equal their historical generation receipts, and reconstructed complete generation inputs equal the recorded input SHA256. Current official Light2D objects are resolved through their actual prefab hierarchy; every decoded light field, including shape and falloff, equals the retained input. Preserve generated buffers, format and metadata without regeneration or runtime validation. This binds Mesh generation only; the rest of region-lights JSON, animation, renderer data and runtime module remain separately scoped. No new meshes or unused resources are installed.')
    assert not target.exists(), target
    target.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


if __name__ == '__main__':
    bind()
