"""Stage exact current map terrain data while retaining installed import formats and GUIDs."""
from official_source import current_version
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml
from PIL import Image

from current_native_terrain_bindings import match
from home_native_assets import write_staged_assets
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import UnityYamlLoader
from prepare_unity_map12_native_terrain import decode_texture, texture_meta


class TerrainLoader(yaml.CSafeLoader):
    yaml_implicit_resolvers = copy.deepcopy(UnityYamlLoader.yaml_implicit_resolvers)
    yaml_constructors = dict(UnityYamlLoader.yaml_constructors)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw):
    headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
    assert len(headers) == 1, headers
    text = re.sub(rb'(?m)^%TAG[^\n]*\n', b'', raw)
    text = re.sub(rb'(?m)^--- !u!\d+ &-?\d+[^\n]*', b'---', text)
    text = re.sub(rb'(?m)^(\s*(?:m_IndexBuffer|_typelessdata|MatrixIndexes): )([0-9a-f]+)\r?$',
                  rb'\1"\2"', text)
    return int(headers[0][1]), yaml.load(text, Loader=TerrainLoader)


def guid(path):
    return re.search(rb'(?m)^guid: ([0-9a-f]{32})', Path(str(path) + '.meta').read_bytes())[1].decode()


def sprite_key(fields):
    words, second = fields['m_RenderDataKey']
    return ''.join(f'{words[f"data[{index}]"]:08x}'[::-1] for index in range(4)), str(second)


def raw_bytes(value):
    if isinstance(value, dict):
        return bytes.fromhex(value['$bytes'])
    return bytes(value)


def stage(work):
    work = work.resolve()
    source = OfficialSource()
    graph_path = work / 'current-terrain-original-graph.json'
    graph = json.loads(graph_path.read_bytes())
    assert graph['manifest'] == source.version == current_version()
    assert graph['apk_sha256'] == source.apk_sha256
    extractor = ROOT / 'scripts/extract_current_native_terrain_graph.py'
    assert graph['extractor_sha256'] == sha(extractor.read_bytes())
    identities = match(work)
    objects = graph['objects']
    cache = source.prepared_path / 'native-conversion'
    native = cache / 'native-export/ExportedProject/Assets'
    export_path = cache / 'native-export-source-manifest.json'
    exported = json.loads(export_path.read_bytes())
    assert exported['manifest'] == source.version
    assert exported['input_manifest_sha256'] == sha((cache / 'source-manifest.json').read_bytes())
    checked = {entry['path']: entry['sha256'] for entry in exported['outputs']}
    native_inputs = {}
    def read_native(relative):
        path = native / relative
        for selected in (path, Path(str(path) + '.meta')):
            name = selected.relative_to(cache / 'native-export').as_posix()
            raw = selected.read_bytes()
            assert sha(raw) == checked[name], name
            native_inputs[selected.relative_to(ROOT).as_posix()] = sha(raw)
        return path.read_bytes()
    with Apk.current() as apk:
        for number, binding in identities.items():
            assert not binding['errors'] and not binding['ambiguous'] and not binding['native_missing'], number
            receipt = ROOT / f'assets/reference/official-map/map{number}-native-terrain-source-manifest.json'
            previous_raw = (work / f'previous-map{number}-native-terrain-source-manifest.json').read_bytes()
            assert receipt.read_bytes() == previous_raw, 'Installed terrain source changed'
            previous = json.loads(previous_raw)
            destination = ROOT / f'unity/Assets/Official/World/Map/{number}/NativeTerrain'
            baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()
            dirty = subprocess.check_output(['git', 'diff', '--name-only', '--no-renames', '--',
                destination.relative_to(ROOT).as_posix()], cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
            assert not dirty, 'Preserve concurrent terrain edits: ' + dirty.decode()
            previous_outputs = {}
            baseline_differences = {}
            for output in previous['outputs']:
                for path, expected in ((output['path'], output['sha256']), (output['path'] + '.meta', output['meta_sha256'])):
                    raw = (ROOT / path).read_bytes()
                    if sha(raw) != expected:
                        baseline_differences[path] = dict(previous_receipt_sha256=expected, committed_working_sha256=sha(raw))
                    previous_outputs[path] = sha(raw)
            pointers = {}
            for key, path in binding['matches'].items():
                target = ROOT / path
                file_id = 2800000 if objects[key]['type'] == 'Texture2D' else document(target.read_bytes())[0]
                pointers[key] = dict(fileID=file_id, guid=guid(target), type=3 if target.suffix == '.png' else 2)
            def linked(owner, pointer):
                if not pointer['m_PathID']:
                    return dict(fileID=0)
                matches = [key for key in objects[owner]['dependencies'] if int(key.rsplit(':', 1)[1]) == pointer['m_PathID']]
                assert len(matches) == 1, (owner, pointer, matches)
                return pointers[matches[0]]
            def convert(owner, value):
                if isinstance(value, dict):
                    if 'm_FileID' in value and 'm_PathID' in value:
                        return linked(owner, value)
                    matrix = {f'm{row}{column}' for row in range(4) for column in range(4)}
                    if set(value) == matrix:
                        return {'e' + key[1:]: item for key, item in value.items()}
                    return {key: struct.pack('<' + 'h' * len(item), *item).hex()
                            if key == 'MatrixIndexes' else convert(owner, item) for key, item in value.items()}
                if isinstance(value, list):
                    return [convert(owner, item) for item in value]
                return int(value) if isinstance(value, bool) else value
            scripts = {entry['original_type']: dict(fileID=entry['script_file_id'], guid=entry['script_guid'], type=3)
                       for entry in previous['script_bindings']}
            scripts['UnityEngine.Tilemaps.Tile'] = dict(fileID=13312, guid='0000000000000000e000000000000000', type=0)
            sprite_exports = {}
            for entry in previous['exported_inputs']:
                if not entry['path'].endswith('.asset'):
                    continue
                path = native / entry['path']
                raw = path.read_bytes()
                if b'--- !u!213 ' in raw:
                    key = re.search(rb'm_RenderDataKey:\r?\n    ([0-9a-f]{32}): (-?\d+)', raw)
                    token = tuple(part.decode() for part in key.groups())
                    assert token not in sprite_exports, token
                    sprite_exports[token] = entry['path']
            queue = []
            textures = []
            for ordinal, (key, path) in enumerate(binding['matches'].items(), 1):
                entry = objects[key]
                target = ROOT / path
                relative = target.relative_to(destination)
                if entry['type'] == 'Texture2D':
                    obj, = [obj for obj in apk.objects(entry['source']['bundle']) if obj.path_id == int(entry['source']['path_id'])]
                    assert sha(obj.get_raw_data()) == entry['original_sha256'], key
                    texture = obj.read(check_read=False)
                    raw, pixels, profile = decode_texture(texture)
                    assert Image.open(io.BytesIO(raw)).size == Image.open(target).size, path
                    metadata = texture_meta(Path(str(target) + '.meta').read_text('utf-8-sig'), texture).encode()
                    textures.append(dict(path=path, source=entry['source'], object_sha256=entry['original_sha256'],
                        rgba_sha256=pixels, profile=profile, width=entry['width'], height=entry['height'],
                        mip_count=entry['mip_count'], sRGB=entry['color_space'] == 1, sampler=entry['sampler'],
                        metadata_sha256=sha(metadata)))
                    queue.append((relative, pointers[key]['guid'], raw))
                elif entry['type'] == 'Sprite':
                    file_id, data = document(read_native(sprite_exports[sprite_key(entry['fields'])]))
                    sprite = data['Sprite']
                    fields = entry['fields']
                    assert bytes.fromhex(str(sprite['m_RD']['m_IndexBuffer'])) == raw_bytes(fields['m_RD']['m_IndexBuffer']), path
                    assert sprite['m_RD']['m_VertexData']['m_VertexCount'] == fields['m_RD']['m_VertexData']['m_VertexCount'], path
                    vertex_bytes = fields['m_RD']['m_VertexData']['m_DataSize']
                    assert bytes.fromhex(sprite['m_RD']['m_VertexData']['_typelessdata']) == raw_bytes(vertex_bytes), path
                    render_fields = entry.get('packed_atlas', {}).get('fields', fields['m_RD'])
                    for name in ('texture', 'alphaTexture'):
                        sprite['m_RD'][name] = linked(key, render_fields[name])
                    assert not sprite['m_RD']['secondaryTextures'] and not render_fields['secondaryTextures'], path
                    queue.append((relative, pointers[key]['guid'], {file_id: data}))
                else:
                    file_id, data = document(target.read_bytes())
                    fields = entry['fields']
                    data['MonoBehaviour'].update({name: scripts[entry['original_class']] if name == 'm_Script' else convert(key, value)
                                                 for name, value in fields.items()})
                    queue.append((relative, pointers[key]['guid'], {file_id: data}))
                if ordinal % 256 == 0:
                    print('Staged original terrain assets:', number, ordinal, '/', len(binding['matches']), flush=True)
            folder = work / ('map' + number + '-assets')
            outputs = write_staged_assets(queue, folder)
            # Existing metadata preserves every imported identity and PNG importer setting.
            for key, path in binding['matches'].items():
                original = ROOT / path
                relative = original.relative_to(destination).as_posix() + '.meta'
                raw = Path(str(original) + '.meta').read_bytes()
                if objects[key]['type'] == 'Texture2D':
                    texture = next(item for item in textures if item['path'] == path)
                    obj, = [obj for obj in apk.objects(texture['source']['bundle']) if obj.path_id == int(texture['source']['path_id'])]
                    raw = texture_meta(raw.decode('utf-8-sig'), obj.read(check_read=False)).encode()
                (folder / relative).write_bytes(raw)
                outputs[relative] = sha(raw)
            assert len(outputs) == len(previous_outputs), (number, len(outputs), len(previous_outputs))
            result = dict(manifest=source.version, mapClassId=int(number), apk_sha256=source.apk_sha256,
                asset_manifest_sha256=graph['asset_manifest_sha256'], previous_receipt_sha256=sha(previous_raw),
                previous_outputs=previous_outputs, destination=destination.relative_to(ROOT).as_posix(),
                staged_folder=folder.relative_to(ROOT).as_posix(), outputs=outputs, bindings=binding['matches'],
                sources={key: {name: value for name, value in objects[key].items() if name not in ('fields', 'packed_atlas')}
                         for key in binding['matches']}, textures=textures, script_bindings=previous['script_bindings'],
                native_inputs=native_inputs, graph_sha256=sha(graph_path.read_bytes()),
                baseline_commit=baseline, committed_baseline_differences=baseline_differences,
                inputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (
                    Path(__file__), extractor, ROOT / 'scripts/current_native_terrain_bindings.py',
                    ROOT / 'scripts/prepare_unity_map12_native_terrain.py', export_path)},
                operation='Restore current original MonoBehaviour and built-in Tile fields directly; retain source-native Sprite geometry and packed textures, RGBA PNG imports, existing GUIDs and paths.')
            (work / ('map' + number + '-bound-source-manifest.json')).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
            print('Prepared complete current terrain:', number, len(binding['matches']), 'assets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
