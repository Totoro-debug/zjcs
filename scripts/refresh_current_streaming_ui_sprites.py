"""Refresh installed UI PNGs through current prefab Image component pointers."""
import argparse
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

from PIL import Image
from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_minimap_prefab_graphs import sha


def same_layout(before, after):
    if isinstance(before, dict):
        assert isinstance(after, dict) and before.keys() == after.keys(), 'UI JSON field layout changed'
        for key in before:
            same_layout(before[key], after[key])
    elif isinstance(before, list):
        assert isinstance(after, list) and len(before) == len(after), 'UI JSON array layout changed'
        for a, b in zip(before, after):
            same_layout(a, b)


def refresh(work, config_path, history_path, selection, receipt_path, install, config_basis=None, ancestor_aliases=None):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert receipt_path.startswith('assets/reference/') and not (ROOT / receipt_path).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, writes = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version
    history = json.loads(read(history_path))
    config_raw, config_meta = read(config_path), read(config_path + '.meta')
    expected_config = history['outputs'][config_path]
    if config_basis:
        basis = json.loads(read(config_basis))
        assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
        record, = [r for r in basis['outputs'] if r['path'] == config_path]
        assert record['previous_sha256'] == expected_config
        expected_config = record['sha256']
        assert sha(config_meta) == record['meta_sha256']
    assert sha(config_raw) == expected_config, 'Existing UI configuration has independent changes'
    config = json.loads(config_raw)
    original_config = deepcopy(config)
    aliases = dict(item.split('=', 1) for item in (ancestor_aliases or []))
    assert all(a and b and '/' not in a + b for a, b in aliases.items())
    node_records = defaultdict(list)
    for panel in config['panels']:
        for node in [panel['root'], *panel['nodes']]:
            node_records[node['path']].append(node)
    prefix = str(Path(config_path).parent.as_posix()) + '/sprites/'
    selected = {p for p in json.loads(selection.read_bytes()) if p.startswith(prefix) and p.endswith('.png')}
    assert selected and selected <= history['outputs'].keys()
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    jobs, roots, locations, native_images = defaultdict(list), {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        catalogs = [read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive)),
            read_asset_manifest(apk.archive.read(f'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_{source.apk_version}.v3.bytes'))]

        def locate(path):
            pieces = tuple(p for p in path.split('/') if p)
            if pieces in locations:
                return locations[pieces]
            root_name = pieces[0]
            if root_name not in roots:
                matches = []
                for catalog in catalogs:
                    matches = [r for r in catalog if r['path'].endswith('/' + root_name + '.prefab') and r['bundle'] in apk.index]
                    if matches:
                        break
                assert len(matches) == 1, ('Unique actual prefab address required', root_name, [r['path'] for r in matches])
                route, = matches
                root = apk.asset(route['bundle'], route['path'])
                assert root.type.name == 'GameObject' and root.peek_name() == root_name
                roots[root_name] = (root, route)
                locations[(root_name,)] = root
            go = roots[root_name][0]
            for i, name in enumerate(pieces[1:], 2):
                key = pieces[:i]
                if key not in locations:
                    transform, = [p.component.deref() for p in go.read().m_Component if p.component.type.name in ('Transform', 'RectTransform')]
                    children = [p.read().m_GameObject.deref() for p in transform.read().m_Children]
                    matches = [c for c in children if c.peek_name() == name]
                    assert len(matches) == 1, ('Unique actual hierarchy child required', path, name)
                    locations[key] = matches[0]
                go = locations[key]
            return go

        def image_record(node):
            parts = node['path'].strip('/').split('/')
            attempts = [(node['path'], None)] + [('/' + '/'.join(parts[i:]), None) for i in range(len(parts) - 1, 0, -1)]
            for i, part in enumerate(parts):
                instance = re.sub(r'\s*\(\d+\)$', '', part).rstrip()
                if instance in aliases:
                    path = '/' + '/'.join([aliases[instance], *parts[i + 1:]])
                    attempts.append((path, '/' + '/'.join(parts[:i + 1])))
            failures = []
            alias_proof = None
            for resolved_path, old_ancestor in attempts:
                try:
                    go = locate(resolved_path)
                    if old_ancestor:
                        prior_types = [set(n.get('scripts', [])) for n in node_records[old_ancestor]]
                        assert prior_types, 'Ancestor alias has no installed component declaration'
                        declared = set.intersection(*prior_types)
                        root = roots[resolved_path.split('/')[1]][0]
                        current_types = {p.component.deref().read(check_read=False).m_Script.read().m_ClassName
                            for p in root.read().m_Component if p.component.type.name == 'MonoBehaviour'}
                        shared = declared & current_types
                        assert shared, 'Ancestor alias has no matching current root component type'
                        alias_proof = dict(installed_ancestor_path=old_ancestor, installed_component_types=sorted(declared),
                            current_root_component_types=sorted(current_types), shared_component_types=sorted(shared))
                    matches = []
                    for pointer in go.read().m_Component:
                        obj = pointer.component.deref()
                        if obj.type.name != 'MonoBehaviour':
                            continue
                        script = obj.read(check_read=False).m_Script.read()
                        standard_image = (script.m_Namespace, script.m_ClassName) == ('UnityEngine.UI', 'Image')
                        known_derived = script.m_ClassName in node.get('scripts', []) and 'Image' in script.m_ClassName
                        if not standard_image and not known_derived:
                            continue
                        fields = schemas.read(obj)
                        graphic_fields = {'m_Sprite', 'm_Color', 'm_Material', 'm_RaycastTarget', 'm_Type'}
                        if graphic_fields <= fields.keys():
                            matches.append((obj, fields))
                    assert len(matches) == 1, 'Image component selection changed'
                    component, fields = matches[0]
                    assert fields['m_Sprite']['m_PathID'], 'Current Image no longer has a serialized Sprite'
                    sprite = PPtr(**fields['m_Sprite'], assetsfile=component.assets_file).deref()
                    assert sprite.type.name == 'Sprite'
                    if resolved_path != node['path']:
                        assert sprite.peek_name() == node['image']['sprite']['name'], 'Standalone component Sprite identity changed'
                    break
                except (AssertionError, KeyError, ValueError) as error:
                    failures.append(dict(path=resolved_path, reason=str(error)))
            else:
                raise AssertionError(failures)
            key = sprite.assets_file.name.lower() + ':' + str(sprite.path_id)
            if key not in native_images:
                value = sprite.read()
                atlas = value.m_SpriteAtlas.deref() if value.m_SpriteAtlas.path_id else None
                packed = dict(atlas.read().m_RenderDataMap)[value.m_RenderDataKey] if atlas else value.m_RD
                assert not ((packed.settingsRaw >> 2) & 15) and not packed.alphaTexture.path_id, 'Sprite packing format changed'
                texture = packed.texture.deref()
                image = value.image
                geometry = dict(name=value.m_Name, width=image.width, height=image.height,
                    border=[getattr(value.m_Border, k) for k in ('x', 'y', 'z', 'w')], ppu=value.m_PixelsToUnits,
                    rect_size=[value.m_Rect.width, value.m_Rect.height],
                    trim_offset=[packed.textureRectOffset.x, packed.textureRectOffset.y],
                    trim_size=[packed.textureRect.width, packed.textureRect.height],
                    pivot=[value.m_Pivot.x * value.m_Rect.width - packed.textureRectOffset.x,
                        value.m_Pivot.y * value.m_Rect.height - packed.textureRectOffset.y])
                native_images[key] = dict(image=image, geometry=geometry, source=apk.provenance(sprite),
                    object_sha256=sha(sprite.get_raw_data()),
                    sources=[dict(source=apk.provenance(o), object_sha256=sha(o.get_raw_data())) for o in (sprite, atlas, texture) if o is not None])
            root, route = roots[resolved_path.split('/')[1]]
            return native_images[key], dict(node_path=node['path'], current_component_path=resolved_path,
                binding='Recorded hierarchy' if resolved_path == node['path'] else 'Unique standalone prefab for an existing component ancestor; complete child path, Image fields and original Sprite name matched',
                ancestor_instance_alias=alias_proof,
                component=apk.provenance(component),
                component_sha256=sha(component.get_raw_data()), prefab_address=route['path'],
                prefab=apk.provenance(root), prefab_object_sha256=sha(root.get_raw_data()))

        for panel_index, panel in enumerate(config['panels']):
            for node_index, node in [(-1, panel['root']), *enumerate(panel['nodes'])]:
                image = node.get('image') or {}
                sprite = image.get('sprite') or {}
                filename = sprite.get('file')
                if not filename:
                    continue
                target = prefix + Path(filename).name
                if target not in selected:
                    continue
                pointer = f'/panels/{panel_index}/' + ('root' if node_index < 0 else f'nodes/{node_index}') + '/image/sprite'
                job = dict(target=target, pointer=pointer, local=sprite)
                try:
                    native, proof = image_record(node)
                    job.update(native=native, proof=proof)
                except (AssertionError, KeyError, ValueError) as error:
                    job['error'] = str(error)
                jobs[target].append(job)
            print('Located installed UI images:', panel['key'], 'files', len(jobs), flush=True)
        updates = []
        for path in sorted(selected):
            try:
                users = jobs[path]
                assert users, 'No serialized Image consumer in this installed UI configuration'
                assert all('error' not in u for u in users), [dict(pointer=u['pointer'], error=u['error']) for u in users if 'error' in u]
                raw, meta = read(path), read(path + '.meta')
                assert sha(raw) == history['outputs'][path], 'Installed PNG differs from its historical output'
                with Image.open(BytesIO(raw)) as previous:
                    assert previous.format == 'PNG' and previous.mode in ('RGB', 'RGBA')
                    size, mode, before_pixels = previous.size, previous.mode, previous.tobytes()
                pixels, proofs = set(), []
                for user in users:
                    native = user['native']
                    image = native['image']
                    assert image.size == size, 'PNG pixel dimensions require separate adaptation'
                    if mode == 'RGB':
                        assert image.convert('RGBA').getchannel('A').getextrema() == (255, 255), 'PNG alpha channel format changed'
                    image = image.convert(mode)
                    pixels.add(image.tobytes())
                    proofs.append(dict(config_pointer=user['pointer'], **user['proof'], **{k: v for k, v in native.items() if k != 'image'}))
                assert len(pixels) == 1, 'Current Image consumers split this formerly shared PNG'
                rgba, = pixels
                stream = BytesIO()
                image.save(stream, format='PNG')
                payload = raw if rgba == before_pixels else stream.getvalue()
                for user in users:
                    before = deepcopy(user['local'])
                    for key, value in user['native']['geometry'].items():
                        if key in user['local']:
                            user['local'][key] = value
                    same_layout(before, user['local'])
                    if before != user['local']:
                        updates.append(dict(pointer=user['pointer'], previous=before, current=deepcopy(user['local'])))
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                    width=size[0], height=size[1], mode=mode, pixels_sha256=sha(rgba), native_consumers=proofs,
                    historical=dict(receipt=history_path, output_sha256=history['outputs'][path]),
                    format='Existing PNG dimensions, channels, filename, importer and GUID retained; actual current prefab Image/Sprite/atlas/texture pointers bind the pixels'))
                if payload != raw:
                    writes[path] = payload
                inputs.pop(path)
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(path=path, reason=str(error)))
        same_layout(original_config, config)
        if config != original_config:
            # These UI files are compact JSON. Retain the established encoding
            # and root version; other UI fields keep independent provenance.
            updated = json.dumps(config, ensure_ascii=False, separators=(',', ':')).encode()
            if config_raw.endswith(b'\n'):
                updated += b'\r\n' if config_raw.endswith(b'\r\n') else b'\n'
            writes[config_path] = updated
        else:
            updated = config_raw
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('refresh_current_streaming_ui_sprites.py', 'current_component_schemas.py', 'official_unity_schema.py',
                 'current_native_apk.py', 'official_apk.py', 'official_manifest.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert (ROOT / config_path).read_bytes() == config_raw
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        pending=pending, schemas=schemas.records, ancestor_aliases=aliases,
        component_installation=dict(installed_path=config_path, previous_sha256=sha(config_raw), installed_sha256=sha(updated),
            meta_sha256=sha(config_meta), updates=updates,
            scope='Only listed image/sprite geometry fields; other UI hierarchy, animation, text and audio fields retain independent provenance'),
        operation='Replace only selected, already-installed PNGs through actual current prefab addresses, unique hierarchy paths and Image component Sprite pointers. Reuse latest APK retained inputs where needed. Preserve PNG and JSON layouts, update existing crop/pivot/border fields, and retain unrelated UI fields and overall UI version. Same format requires no runtime validation; no unused Sprite or prefab is converted.')
    work.mkdir(parents=True, exist_ok=True)
    for path, payload in writes.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    (work / 'streaming-ui-sprite-replacement.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if install and outputs:
        for path, payload in writes.items():
            assert sha((work / 'staged' / path).read_bytes()) == sha(payload)
            (ROOT / path).write_bytes(payload)
        (ROOT / receipt_path).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('UI sprites bound:', len(outputs), 'changed files:', len(writes), 'pending:', len(pending), 'installed:', install, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--history', required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--config-basis', help='Prior recorded configuration edit to preserve as the preimage')
    parser.add_argument('--ancestor-alias', action='append', help='Installed instance name=current prefab root; requires matching declared component type and Sprite name')
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    refresh(args.work.resolve(), args.config, args.history, args.selection.resolve(), args.receipt, args.install, args.config_basis, args.ancestor_alias)
