"""Reinstall only existing flag data carriers from current skeletons and curves."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml

from convert_official_skeletons import reader_type
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from inventory_resource_source_versions import records
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper
from install_current_weapon_prefabs import schemas as serialized_schemas


ANIMATIONS = 'assets/reference/official-map/current-map13-flag-animations-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map13-flag-data-source-manifest.json'
DEST = 'unity/Assets/Official/World/Map/13/NativeFlags/'
CATALOG = 'unity/Assets/Game/Resources/Map13/Native/native-flag-catalog.asset'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13/NativeMap13FlagData.cs'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def clean_yaml(raw):
    return b'\n'.join(line.rstrip() for line in raw.splitlines()) + b'\n'


def stage(work, removal_path, selection_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    selection = json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    inputs, staged, outputs, dependencies = {}, {}, [], []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    animation = json.loads(read(ANIMATIONS))
    assert animation['manifest'] == source.version and animation['apk_sha256'] == source.apk_sha256
    current = {r['path']: r for r in animation['outputs']}
    covered = {r['path']: r for r in selection['covered']}

    def dependency(path):
        raw, meta = read(path), read(path + '.meta')
        if path in current:
            row = current[path]
            assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
            proof = dict(receipt=ANIMATIONS)
        else:
            row = covered[path]
            candidates = [p for p in row['proofs'] if p['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))]
            assert candidates, path
            prior = candidates[0]
            receipt_raw = historical(selection['head'], prior['receipt'])
            doc = json.loads(receipt_raw)
            assert doc['manifest'] == source.version
            assert (path, prior['sha256'], source.version) in {(p, h, v) for p, h, v, _, _ in records(doc)}
            assert prior.get('meta_sha256') in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
            proof = dict(receipt=prior['receipt'], revision=selection['head'], receipt_sha256=sha(receipt_raw), pointer=prior['pointer'])
        dependencies.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), proof=proof))
        return raw, guid(meta)

    def previous(path):
        assert deleted[path]['kind'] == 'obsolete_payload'
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        raw = historical(removal['head'], path)
        if sha(raw) != deleted[path]['sha256']:
            raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(raw) == deleted[path]['sha256'], path
        return raw, clean_yaml(historical(removal['head'], path + '.meta'))

    read(SCRIPT)
    script_guid = guid(read(SCRIPT + '.meta'))
    reader_class, _ = reader_type()
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        for name, model in animation['models'].items():
            path = DEST + name + '-data.asset'
            old, meta = previous(path)
            local_id, = documents(old.decode('utf-8-sig'))
            value = next(iter(documents(old.decode('utf-8-sig')).values()))['MonoBehaviour']
            assert value['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
            objects = list(apk.objects(model['bundle']))
            by_id = {str(obj.path_id): obj for obj in objects}
            sources = []
            for row in model['objects']:
                obj = by_id[row['source']['path_id']]
                assert sha(obj.get_raw_data()) == row['object_sha256']
                assert apk.provenance(obj) == row['source']
                sources.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=obj.type.name))
            skeleton_obj, = [o for o in objects if o.type.name == 'TextAsset' and o.peek_name() == name + '.skel']
            atlas_obj, = [o for o in objects if o.type.name == 'TextAsset' and o.peek_name() == name + '.atlas']
            raw = skeleton_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            reader = reader_class()
            skeleton = reader.convert(raw)
            assert reader.inp.index == len(raw)
            assert set(skeleton) == {'skeleton', 'bones', 'slots', 'skins', 'animations'}
            assert len(skeleton['slots']) == len(skeleton['skins']) == 1 and set(skeleton['animations']) == {'loop'}
            slot = skeleton['slots'][0]
            attachment = skeleton['skins'][0]['attachments'][slot['name']][slot['attachment']]
            assert attachment['type'] == 'mesh'
            names = {b['name']: i for i, b in enumerate(skeleton['bones'])}
            value['Bones'] = [dict(Name=b['name'], Parent=names[b['parent']] if 'parent' in b else -1,
                Position=dict(x=f32(b.get('x', 0)), y=f32(b.get('y', 0))), Rotation=f32(b.get('rotation', 0))) for b in skeleton['bones']]
            carrier, = [o for o in objects if o.type.name == 'MonoBehaviour' and o.peek_name() == name + '_SkeletonData']
            fields = schemas.read(carrier)
            assert not any(fields[k] for k in ('skeletonDataModifiers', 'fromAnimation', 'toAnimation', 'duration', 'zSlots'))
            value['Scale'] = fields['scale']
            sources.append(dict(source=apk.provenance(carrier), object_sha256=sha(carrier.get_raw_data())))
            vertices, influences, cursor = [], [], 0
            weights = attachment['vertices']
            for _ in range(len(attachment['uvs']) // 2):
                count = int(weights[cursor]); cursor += 1
                vertices.append(dict(First=len(influences), Count=count))
                for _ in range(count):
                    bone, x, y, weight = weights[cursor:cursor + 4]; cursor += 4
                    assert bone == int(bone) and 0 <= bone < len(names)
                    influences.append(dict(Bone=int(bone), Position=dict(x=f32(x), y=f32(y)), Weight=f32(weight)))
            assert cursor == len(weights)
            value['Vertices'], value['Influences'] = vertices, influences
            atlas = atlas_obj.read().m_Script
            match = re.fullmatch(re.escape(name) + r'\.png\s+size: (\d+), (\d+)\s+filter: Linear, Linear\s+' + re.escape(slot['attachment']) + r'\s+bounds: (\d+), (\d+), (\d+), (\d+)\s*', atlas)
            assert match, name
            width, height, left, top, region_width, region_height = map(int, match.groups())
            value['UV'] = [dict(x=f32((left + attachment['uvs'][i] * region_width) / width),
                y=f32(1 - (top + attachment['uvs'][i + 1] * region_height) / height)) for i in range(0, len(attachment['uvs']), 2)]
            value['Triangles'] = struct.pack('<' + str(len(attachment['triangles'])) + 'i', *attachment['triangles']).hex()
            for field, suffix, file_id in [('Material', '.mat', 2100000), ('Controller', '.controller', 9100000), ('Clip', '-loop.anim', 7400000)]:
                dependency_raw, dependency_guid = dependency(DEST + name + suffix)
                value[field] = dict(fileID=file_id, guid=dependency_guid, type=2)
                if field == 'Clip':
                    clip = next(iter(documents(dependency_raw.decode('utf-8-sig')).values()))['AnimationClip']
            value['Duration'] = clip['m_AnimationClipSettings']['m_StopTime']
            curves = {r['path']: r['curve'] for r in clip['m_EditorCurves'] if r['attribute'] == 'localEulerAnglesRaw.z'}
            tracks = []
            for bone in skeleton['animations']['loop']['bones']:
                assert set(skeleton['animations']['loop']['bones'][bone]) == {'rotate'}
                index = names[bone]
                hierarchy, parent = [bone], index
                while 'parent' in skeleton['bones'][parent]:
                    hierarchy.insert(0, skeleton['bones'][parent]['parent']); parent = names[hierarchy[0]]
                curve = deepcopy(curves['NativeMap13FlagBones/' + '/'.join(hierarchy)])
                tracks.append(dict(Bone=index, Curve=curve))
            value['RotationTracks'] = tracks
            payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' + yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            assert serialized_schemas(old) == serialized_schemas(payload), path
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), sources=sources,
                format='Same local data carrier fields; current skeleton geometry, atlas UVs and existing current animation curves'))

    old, meta = previous(CATALOG)
    docs = documents(old.decode('utf-8-sig'))
    value = next(iter(docs.values()))['MonoBehaviour']
    assert len(value['Bindings']) == len(animation['models'])
    for row in value['Bindings']:
        assert row['OfficialPath'] in animation['models']
        path = DEST + row['OfficialPath'] + '-data.asset'
        assert row['Asset'] == dict(fileID=11400000, guid=guid(staged[path + '.meta']), type=2)
    script = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13/NativeMap13AssetCatalog.cs'
    read(script)
    assert value['m_Script']['guid'] == guid(read(script + '.meta'))
    # This local catalog is only a list of the unchanged loading identities.
    staged[CATALOG], staged[CATALOG + '.meta'] = clean_yaml(old), meta
    outputs.append(dict(path=CATALOG, sha256=sha(staged[CATALOG]), meta_sha256=sha(meta), format='Same current three-data loading bindings'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], dependencies=dependencies, outputs=outputs,
        operation='Rebuild only the three previously used local flag data carriers from authenticated current skeleton, atlas and native settings; reuse current loop curves and dependencies; preserve local GUIDs and catalog loading identity'))
    for path, raw in staged.items():
        dest = work / 'staged' / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(outputs=len(outputs), files=len(staged), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
