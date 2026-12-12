"""Refresh installed Map12 static model geometry through actual current renderers."""
from official_source import current_version
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import struct
import subprocess

import numpy as np
from UnityPy.helpers.MeshHelper import MeshHandler

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from prepare_unity_map12_coordinates import transform, geometry_bytes
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha


PREFIX = 'unity/Assets/Official/World/Map/12/'
RECEIPT = 'assets/reference/official-map/current-map12-static-model-geometry-source-manifest.json'
REMAINING_RECEIPT = 'assets/reference/official-map/current-map12-remaining-static-geometry-source-manifest.json'
CATALOGS = [PREFIX + n for n in ('map12-entities.json', 'map12-native-entities.json',
    'Resources/Map12/Entities/catalog.json', 'Resources/Map12/Entities/native-catalog.json')]


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


class Projection:
    def __init__(self, apk, pngs, read):
        self.apk, self.pngs, self.read = apk, pngs, read
        self.objects, self.used_pngs, self.cached_pngs = {}, {}, {}

    def record(self, obj):
        key = obj.assets_file.name + ':' + str(obj.path_id)
        if key not in self.objects:
            self.objects[key] = dict(source=self.apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=obj.type.name)
        return key

    def png(self, obj, selected):
        key = self.record(obj)
        if key not in self.cached_pngs:
            matches = []
            source = self.objects[key]
            for row in self.pngs:
                if row.get('original_sha256') != source['object_sha256'] or row.get('name') != obj.peek_name():
                    continue
                origin = row.get('source', {})
                if str(origin.get('path_id')) != str(obj.path_id):
                    continue
                raw = self.read(row['path'])
                assert sha(raw) == row['sha256'], row['path']
                assert sha(self.read(row['path'] + '.meta')) == row['meta_sha256']
                matches.append(row)
            self.cached_pngs[key] = matches
        matches = self.cached_pngs[key]
        preferred = [r for r in matches if 'res://assets/official/sprites/' + Path(r['path']).name in selected]
        if preferred:
            matches = preferred
        assert len(matches) == 1, ('Resolve current renderer image within installed PNG bindings', obj.type.name, obj.peek_name(), len(matches))
        row, = matches
        self.used_pngs[row['path']] = dict(current_native=key, receipt=row['receipt'], sha256=row['sha256'], meta_sha256=row['meta_sha256'])
        return 'res://assets/official/sprites/' + Path(row['path']).name, row

    def model(self, model_path, selected, include_spine, active_overrides=None):
        active_overrides = active_overrides or {}
        parts = ('Prefabs/' + model_path).split('/')
        names = ['defaultpackage_assets_' + '_'.join(parts[:n]).lower() + '.bundle' for n in range(len(parts) - 1, 0, -1)]
        bundle = next(name for name in names if name in self.apk.index)
        address = 'Assets/Prefabs/' + model_path + '.prefab'
        root = self.apk.asset(bundle, address)
        self.record(root)
        batches = []

        def batch(points, uv, colors, indices, renderer, sources, spine, origin_z):
            assert len(points) == len(uv) == len(colors) and len(indices) % 3 == 0
            assert points.shape[1] == 3 and uv.shape[1] == 2
            assert np.isfinite(points).all() and np.isfinite(uv).all() and np.isfinite(colors).all()
            assert spine or np.all(points[:, 2].astype(np.float32) == np.float32(points[0, 2])), 'Resolve nonplanar geometry depth projection'
            low, high = points[:, :2].min(axis=0), points[:, :2].max(axis=0)
            texture = sources.pop('texture')
            metadata = dict(texture=texture, layer=renderer.m_SortingLayer, order=renderer.m_SortingOrder,
                depth=float(origin_z), bounds=[*low.tolist(), *(high - low).tolist()])
            batches.append(dict(metadata=metadata, positions=points[:, :2].flatten().tolist(), uvs=uv.flatten().tolist(),
                colors=colors.flatten().tolist(), indices=list(indices), spine=spine, sources=sources))

        def visit(obj, parent, parent_active):
            go = obj.read()
            go_key = self.record(obj)
            components = [p.component.deref() for p in go.m_Component]
            transform_obj, = [c for c in components if c.type.name in ('Transform', 'RectTransform')]
            transform_key = self.record(transform_obj)
            value = transform_obj.read()
            matrix = parent @ transform(value)
            active = parent_active and bool(active_overrides.get(go_key, go.m_IsActive))
            if active:
                kinds = []
                for c in components:
                    if c.type.name == 'MonoBehaviour':
                        self.record(c)
                        script = c.read(check_read=False).m_Script.deref()
                        self.record(script)
                        kinds.append(script.read().m_ClassName)
                spine = any(k in ('SkeletonAnimation', 'SkeletonMecanim', 'SkeletonRenderer') for k in kinds)
                for component in components:
                    if component.type.name != 'SpriteRenderer':
                        continue
                    renderer = component.read()
                    renderer_key = self.record(component)
                    if not renderer.m_Enabled or not renderer.m_Sprite.path_id:
                        continue
                    assert renderer.m_DrawMode == 0, 'Restore sliced/tiled SpriteRenderer geometry explicitly'
                    sprite = renderer.m_Sprite.deref()
                    sprite_key = self.record(sprite)
                    sprite_value = sprite.read()
                    texture, png = self.png(sprite, selected)
                    rd = sprite_value.m_RD
                    vertex = rd.m_VertexData
                    channel = vertex.m_Channels[0]
                    assert (channel.stream, channel.offset, channel.format, channel.dimension) == (0, 0, 0, 3)
                    assert all(c.stream != 0 or c.dimension == 0 for c in vertex.m_Channels[1:])
                    local = np.array(struct.unpack_from('<' + str(vertex.m_VertexCount * 3) + 'f', bytes(vertex.m_DataSize))).reshape(-1, 3)
                    atlas = sprite_value.m_SpriteAtlas.deref() if sprite_value.m_SpriteAtlas.path_id else None
                    packed = dict(atlas.read().m_RenderDataMap)[sprite_value.m_RenderDataKey] if atlas else rd
                    if atlas:
                        self.record(atlas)
                    self.record(packed.texture.deref())
                    assert not packed.alphaTexture.path_id, 'Resolve split-alpha PNG binding'
                    assert not ((packed.settingsRaw >> 2) & 15), 'Restore packed Sprite UV rotation explicitly'
                    # Match the installed PNG decoder's Pillow crop: its float
                    # crop edges are rounded to actual pixel boundaries. The
                    # native packed UV transform includes atlas scale/offset.
                    crop = packed.textureRect
                    left, bottom = round(crop.x), round(crop.y)
                    right, top = round(crop.x + crop.width), round(crop.y + crop.height)
                    assert (right - left, top - bottom) == (png['width'], png['height'])
                    uv_transform = packed.uvTransform
                    uv = np.array([[(p[0] * uv_transform.x + uv_transform.y - left) / png['width'],
                        (p[1] * uv_transform.z + uv_transform.w - bottom) / png['height']] for p in local])
                    sprite_mesh = MeshHandler(rd, sprite_value.object_reader.version)
                    sprite_mesh.process()
                    assert not sprite_mesh.m_UV0 or not any(u or v for u, v in sprite_mesh.m_UV0), 'Restore resampled Sprite mesh PNG coordinates explicitly'
                    if renderer.m_FlipX:
                        local[:, 0] *= -1
                    if renderer.m_FlipY:
                        local[:, 1] *= -1
                    points = (matrix @ np.c_[local, np.ones(len(local))].T).T[:, :3]
                    raw_indices = bytes(rd.m_IndexBuffer)
                    indices = struct.unpack('<' + str(len(raw_indices) // 2) + 'H', raw_indices)
                    assert len(rd.m_SubMeshes) == 1 and rd.m_SubMeshes[0].topology == 0
                    assert rd.m_SubMeshes[0].firstByte == 0 and rd.m_SubMeshes[0].baseVertex == 0
                    assert rd.m_SubMeshes[0].indexCount == len(indices)
                    color = renderer.m_Color
                    colors = np.tile([color.r, color.g, color.b, color.a], (len(local), 1))
                    batch(points, uv, colors, indices, renderer,
                        dict(texture=texture, game_object=go_key, transform=transform_key, renderer=renderer_key, sprite=sprite_key), False, matrix[2, 3])
                filters = [c for c in components if c.type.name == 'MeshFilter' and c.read().m_Mesh.path_id]
                renderers = [c for c in components if c.type.name == 'MeshRenderer']
                if filters and (include_spine or not spine):
                    assert len(filters) == len(renderers) == 1
                    mesh_filter, renderer_obj = filters[0], renderers[0]
                    self.record(mesh_filter)
                    renderer_key = self.record(renderer_obj)
                    renderer = renderer_obj.read()
                    if renderer.m_Enabled or spine:
                        mesh_obj = mesh_filter.read().m_Mesh.deref()
                        mesh_key = self.record(mesh_obj)
                        mesh = mesh_obj.read()
                        helper = MeshHandler(mesh)
                        helper.process()
                        local = np.array([v[:3] for v in helper.m_Vertices])
                        points = (matrix @ np.c_[local, np.ones(len(local))].T).T[:, :3]
                        uv = np.array(helper.m_UV0)
                        assert len(uv) == len(points), 'Resolve geometry without UV0'
                        colors = np.array(helper.m_Colors) if helper.m_Colors else np.ones((len(points), 4))
                        assert colors.shape == (len(points), 4)
                        for index, triangles in enumerate(helper.get_triangles()):
                            if not triangles:
                                continue
                            material = renderer.m_Materials[index].deref()
                            material_key = self.record(material)
                            props = dict(material.read().m_SavedProperties.m_TexEnvs)
                            native_texture = props['_MainTex'].m_Texture.deref()
                            texture, _ = self.png(native_texture, selected)
                            base = mesh.m_SubMeshes[index].baseVertex
                            indices = [i + base for t in triangles for i in t]
                            batch(points, uv, colors, indices, renderer,
                                dict(texture=texture, game_object=go_key, transform=transform_key, renderer=renderer_key,
                                    mesh=mesh_key, material=material_key, unorm8=mesh.m_VertexData.m_Channels[3].format == 2), spine, matrix[2, 3])
            for child in value.m_Children:
                visit(child.read().m_GameObject.deref(), matrix, active)

        visit(root, np.eye(4), True)
        return dict(root=self.record(root), address=address, batches=batches)


def projected_batches(rows, native):
    batches = []
    for row in rows:
        if native and row['spine']:
            continue
        item = {k: deepcopy(row[k]) for k in ('metadata', 'positions', 'uvs', 'colors', 'indices')}
        if row['sources'].get('unorm8'):
            item['colors'] = [x / 255 for x in item['colors']]
        if not native:
            item['positions'] = [v if i % 2 == 0 else -v for i, v in enumerate(item['positions'])]
            item['uvs'] = [v if i % 2 == 0 else 1 - v for i, v in enumerate(item['uvs'])]
            x, y, w, h = item['metadata']['bounds']
            item['metadata']['bounds'] = [x, -y - h, w, h]
        batches.append(item)
    return batches


def stage(work, remaining_selection=None):
    receipt_name = REMAINING_RECEIPT if remaining_selection is not None else RECEIPT
    assert not (ROOT / receipt_name).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, models = {}, [], [], []

    def read(path):
        assert path not in dirty, ('Concurrent geometry input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version == current_version()
    history = json.loads(read('assets/reference/official-map/map12-unity-source-manifest.json'))
    coordinates = json.loads(read('assets/reference/official-map/map12-coordinate-source-manifest.json'))
    known = {r['path']: r['sha256'] for r in history['outputs']}
    known.update(coordinates['outputs'])
    remaining = None
    if remaining_selection is not None:
        selection = json.loads(remaining_selection.read_bytes())
        assert selection['manifest'] == source.version
        remaining = {r['path']: r['sha256'] for r in selection['remaining']}
    catalogs, originals = {}, {}
    for path in CATALOGS:
        originals[path] = read(path)
        catalogs[path] = json.loads(originals[path])
    pngs = []
    png_receipts = ['assets/reference/current-png-sprites-source-manifest.json', 'assets/reference/current-ui-png-images-source-manifest.json']
    if remaining_selection is not None:
        png_receipts.append('assets/reference/current-png-textures-source-manifest.json')
    for path in png_receipts:
        proof = json.loads(read(path))
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        pngs.extend(dict(r, receipt=path) for r in proof['outputs'] if r['path'].startswith(PREFIX + 'Resources/Map12/Textures/') and r['path'].endswith('.png'))
    by_png_path = {}
    for row in pngs:
        previous = by_png_path.setdefault(row['path'], row)
        assert previous['sha256'] == row['sha256'] and previous['meta_sha256'] == row['meta_sha256'], row['path']
    pngs = list(by_png_path.values())
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        projection = Projection(apk, pngs, read)
        for model in catalogs[CATALOGS[0]]['models']:
            try:
                assert not model.get('states'), 'Stage-state render activation requires its actual current native state component'
                stem = model['modelId']
                paths = [(PREFIX + 'Resources/Map12/EntityGeometry/' + stem + '.geom.bytes', False),
                    (PREFIX + 'Resources/Map12/NativeGeometry/' + stem + '.geom.bytes', True)]
                paths = [(p, n) for p, n in paths if p in known and (ROOT / p).is_file()]
                if remaining is not None:
                    paths = [(p, n) for p, n in paths if p in remaining]
                    if not paths:
                        continue
                assert paths, 'No existing installed geometry selection'
                previous, selected = {}, set()
                for path, _ in paths:
                    raw = read(path)
                    assert sha(raw) == known[path], ('Geometry preimage changed', path)
                    if remaining is not None:
                        assert sha(raw) == remaining[path], ('Selected geometry changed', path)
                    previous[path] = raw
                    batches = decode(raw, version(raw)) if len(raw) > 12 else []
                    selected.update(r['metadata']['texture'] for r in batches)
                staged_model = False
                for path, native in paths:
                    try:
                        current = projection.model(model['modelPath'], selected, include_spine=not native)
                        batches = projected_batches(current['batches'], native)
                        assert batches, 'Handle current empty render selection with the model catalog'
                        payload = geometry_bytes(batches)
                        decoded = decode(payload, version(payload))
                        assert len(decoded) == len(batches)
                        meta = read(path + '.meta')
                        target = work / 'staged' / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(payload)
                        outputs.append(dict(path=path, previous_sha256=sha(previous[path]), sha256=sha(payload), meta_sha256=sha(meta),
                            model_id=stem, model_path=model['modelPath'], native_coordinates=native, batches=len(batches),
                            format='Existing ZJMAP001 metadata/float32 positions, UVs, colors and uint32 triangle indices; current active renderers and existing Unity/canvas coordinate adapters'))
                        inputs.pop(path)
                        models.append(dict(model_id=stem, model_path=model['modelPath'], native_coordinates=native,
                            root=current['root'], address=current['address'], batches=[r['sources'] for r in current['batches']]))
                        staged_model = True
                    except (AssertionError, KeyError, ValueError, StopIteration, NotImplementedError) as error:
                        pending.append(dict(path=path, model_id=stem, model_path=model['modelPath'], reason=str(error)))
                if staged_model:
                    print('Staged model geometry:', model['modelPath'], flush=True)
            except (AssertionError, KeyError, ValueError, StopIteration, NotImplementedError) as error:
                pending.append(dict(model_id=model['modelId'], model_path=model['modelPath'], reason=str(error)))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        native_objects, png_bindings = projection.objects, projection.used_pngs
    for name in ('refresh_current_map12_existing_geometry.py', 'prepare_unity_map12_coordinates.py', 'map10_geometry.py',
                 'current_native_apk.py', 'official_apk.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    consumers = []
    by_model = defaultdict(dict)
    for row in outputs:
        by_model[row['model_id']][row['native_coordinates']] = row
    for path, catalog in catalogs.items():
        original = json.loads(originals[path])
        updated = []
        native = 'native-' in Path(path).name or Path(path).name == 'native-catalog.json'
        for index, model in enumerate(catalog['models']):
            rows = by_model.get(model['modelId'], {})
            row = rows.get(native)
            if row:
                assert not model.get('states')
                assert model['geometryResource'] == row['path'].removeprefix(PREFIX + 'Resources/').removesuffix('.bytes')
                model['geometryBatchCount'] = row['batches']
                updated.append('/models/' + str(index) + '/geometryBatchCount')
            legacy = rows.get(False)
            if legacy:
                record = catalog['geometryFiles'][model['modelId']]
                assert record['path'] == legacy['path'].removeprefix(PREFIX)
                record.update(sha256=legacy['sha256'], batchCount=legacy['batches'],
                    source='Assets/Prefabs/' + model['modelPath'] + '.prefab')
                updated.append('/geometryFiles/' + model['modelId'])
        required = {row['metadata']['texture'] for model in models if model['native_coordinates'] == native
            for row in decode((work / 'staged' / by_model[model['model_id']][native]['path']).read_bytes(), by_model[model['model_id']][native]['batches'])}
        if required - set(catalog['textureUris']):
            catalog['textureUris'] = sorted(set(catalog['textureUris']) | required)
            updated.append('/textureUris')
        payload = originals[path] if catalog == original else encode(catalog)
        if b'\r\n' in originals[path] and payload != originals[path]:
            payload = payload.replace(b'\n', b'\r\n')
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        consumers.append(dict(installed_path=path, previous_sha256=sha(originals[path]), installed_sha256=sha(payload),
            meta_sha256=sha(read(path + '.meta')), fields=updated,
            scope='Only listed existing model geometry counts, projected file identities/current prefab source addresses and required installed image URI entries. Entity rules, story data, state variants and Spine frames retain separate provenance.'))
        inputs.pop(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + consumers:
        path = row.get('path', row.get('installed_path'))
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        target_receipt=receipt_name,
        partial_consumers=consumers,
        models=models, native_objects=native_objects, png_bindings=png_bindings, pending=pending,
        operation='Replace complete current active static render geometry for existing model selections. Resolve current actual SpriteRenderer/MeshRenderer, transform chains, Sprite/mesh data and installed current PNG bindings. Preserve existing coordinate conventions and packet field formats; canvas snapshots retain serialized Spine meshes while native static geometry excludes meshes replaced by the native Spine renderer. PNG UVs follow actual rounded decoder crop edges and native packed UV transforms. No uninstalled model or image is converted. Stage-state selection remains separate. Same formats require no runtime validation; affected geometry catalog fields are synchronized with independent source ownership.')
    (work / 'map12-geometry-plan.json').write_bytes(encode(result))
    print('Staged existing geometry:', len(outputs), 'pending models:', len(pending), flush=True)


def install(work):
    raw = (work / 'map12-geometry-plan.json').read_bytes()
    plan = json.loads(raw)
    receipt_name = plan.get('target_receipt', RECEIPT)
    assert receipt_name in (RECEIPT, REMAINING_RECEIPT) and not (ROOT / receipt_name).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row.get('sha256', row.get('installed_sha256')), path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] != row.get('sha256', row.get('installed_sha256')):
            (ROOT / path).write_bytes((work / 'staged' / path).read_bytes())
    (ROOT / receipt_name).write_bytes(raw)
    print('Installed current model geometry:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--remaining-selection', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work, args.remaining_selection)
