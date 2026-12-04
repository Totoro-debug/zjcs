"""Compare staged grid graphs, reusing identical installed dependency payloads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import yaml

from official_source import ROOT, OfficialSource
from prepare_current_grid_entity_assets import DESTINATION, CATALOG
from current_native_apk import CurrentNativeApk


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guid(path):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', Path(str(path) + '.meta').read_bytes())[1].decode()


def documents(path):
    raw = path.read_text(encoding='utf-8-sig')
    # Binary vertex/image buffers remain strings for layout comparison; avoid
    # parsing multi-megabyte hexadecimal scalars as Python integers.
    raw = re.sub(r'(?m)^([ \t]*(?:_typelessdata|m_IndexBuffer|m_DataSize):)[ \t]*[^\n]*$', r'\1 ZJCS_BINARY', raw)
    return {int(match[2]): (int(match[1]), yaml.safe_load(match[3])) for match in
        re.finditer(r'(?ms)^--- !u!(\d+) &(-?\d+)\n(.*?)(?=^--- !u!|\Z)', raw)}


def layout(value, field=None):
    if isinstance(value, dict):
        # Sprite render keys are Hash128/value pairs, not field declarations.
        if (field == 'm_RenderDataKey' and len(value) == 1
                and all(isinstance(k, str) and re.fullmatch(r'[a-fA-F0-9]{32}', k)
                        and type(v) is int for k, v in value.items())):
            return 'SpriteRenderDataKey'
        # Unity omits guid/type for null and local PPtrs. Filling the same
        # serialized object field does not change its format.
        if ('fileID' in value and set(value) <= {'fileID', 'guid', 'type'}
                and type(value['fileID']) is int
                and ('guid' not in value or isinstance(value['guid'], str)
                     and re.fullmatch(r'[a-fA-F0-9]{32}', value['guid']))
                and ('type' not in value or type(value['type']) is int)):
            return {'MonoScript': value} if field == 'm_Script' else 'UnityObjectReference'
        if set(value) == {'class', 'ns', 'asm'} and all(isinstance(v, str) for v in value.values()):
            return {'ManagedReferenceType': value}
        return {key: layout(item, key) for key, item in value.items()}
    if isinstance(value, list):
        if field == 'm_AtlasTags' and all(isinstance(v, str) for v in value):
            return 'SpriteAtlasTags'
        if (field == 'm_PhysicsShape' and all(isinstance(poly, list) and all(
                isinstance(v, dict) and set(v) == {'x', 'y'} and all(type(n) in (int, float) for n in v.values())
                for v in poly) for poly in value)):
            return 'SpritePhysicsShape'
        if field == 'm_Channels' and all(isinstance(v, dict) and set(v) == {'stream', 'offset', 'format', 'dimension'} for v in value):
            return {'MeshVertexChannels': value}
        return sorted({json.dumps(layout(item), sort_keys=True) for item in value})
    if field in ('serializedVersion', 'm_IndexFormat', 'm_TextureFormat', 'm_MipCount'):
        return {field: value}
    return 'number' if isinstance(value, (int, float)) else type(value).__name__


def file_layout(path):
    return sorted(json.dumps((kind, layout(data)), sort_keys=True) for kind, data in documents(path).values())


def finalize(work, destination=DESTINATION, catalog=CATALOG, family='grid', catalog_sections=('graphs',)):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    stage = work / 'staged'
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    outputs = {(ROOT / row['path']).relative_to(stage).as_posix(): row for row in conversion['outputs']}
    inputs = json.loads((work / 'inputs.json').read_bytes())
    for name, expected in inputs.items():
        assert sha(ROOT / name) == expected, ('Concurrent grid input change', name)
    sprite_receipt = 'assets/reference/current-existing-sprites-source-manifest.json'
    sprites = json.loads((ROOT / sprite_receipt).read_bytes())
    assert sprites['manifest'] == OfficialSource().version
    inputs[sprite_receipt] = sha(ROOT / sprite_receipt)
    retained_sprites = []
    source = OfficialSource()
    export = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets'
    staged_guids = {guid(stage / name): stage / name for name in outputs
        if name.endswith('.asset') and (stage / (name + '.meta')).is_file()}
    installed_guids = {guid(path): path for path in (ROOT / destination).rglob('*.asset')}

    def installed_texture(identity):
        if identity not in installed_guids:
            matches = subprocess.check_output(['rg', '-l', '--fixed-strings', 'guid: ' + identity,
                'unity/Assets', '--glob', '*.meta'], cwd=ROOT).decode().splitlines()
            match, = matches
            installed_guids[identity] = ROOT / Path(match).with_suffix('')
        path = installed_guids[identity]
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        inputs[Path(str(path) + '.meta').relative_to(ROOT).as_posix()] = sha(Path(str(path) + '.meta'))
        return path
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for index, row in enumerate(sprites['sprites']):
            name = row['path']
            if name not in outputs or sha(ROOT / name) == sha(stage / name):
                continue
            assert sha(ROOT / name) == row['sha256'] and sha(ROOT / (name + '.meta')) == row['meta_sha256']
            native_path = export / Path(name).relative_to(destination)
            body = next(iter(documents(native_path).values()))[1]['Sprite']
            metadata = re.search(r'(?m)^  assetBundleName: (.+)$', Path(str(native_path) + '.meta').read_text(encoding='utf-8-sig'))
            bundle = metadata[1].strip() + '.bundle' if metadata else row['source']['bundle']
            assert bundle == row['source']['bundle'] and list(body['m_RenderDataKey']) == [row['render_key']]
            candidates = [obj for obj in apk.objects(bundle) if obj.type.name == 'Sprite' and obj.peek_name() == body['m_Name']]
            obj, = candidates
            assert str(obj.path_id) == row['source']['path_id'] and hashlib.sha256(obj.get_raw_data()).hexdigest() == row['object_sha256']
            assert apk.provenance(obj) == row['source']
            staged_sprite = next(iter(documents(stage / name).values()))[1]['Sprite']
            installed_sprite = next(iter(documents(ROOT / name).values()))[1]['Sprite']
            current_texture = staged_guids[staged_sprite['m_RD']['texture']['guid']]
            original_texture = installed_texture(installed_sprite['m_RD']['texture']['guid'])
            assert sha(current_texture) == sha(original_texture), 'Current Sprite texture binding changed'
            shutil.copy2(ROOT / name, stage / name)
            retained_sprites.append(dict(path=name, sha256=row['sha256'], receipt=sprite_receipt,
                pointer='/sprites/' + str(index), object_sha256=row['object_sha256'], source=row['source']))
    aliases, reuse = {}, []
    for extension in ('.asset', '.mat'):
        existing = {}
        for path in sorted((ROOT / destination).rglob('*' + extension)):
            existing.setdefault(sha(path), path)
        for name in sorted(list(outputs)):
            if not name.endswith(extension) or (ROOT / name).exists():
                continue
            path = stage / name
            previous = existing.get(sha(path))
            if previous is None:
                continue
            before, after = guid(path), guid(previous)
            aliases[before] = after
            reuse.append(dict(native_converted_path=name, path=previous.relative_to(ROOT).as_posix(),
                sha256=sha(previous), meta_sha256=sha(Path(str(previous) + '.meta')),
                converted_guid=before, installed_guid=after))
            outputs.pop(name)
            outputs.pop(name + '.meta')
        if aliases:
            for name in outputs:
                path = stage / name
                if path.suffix not in ('.prefab', '.asset', '.mat'):
                    continue
                raw = path.read_bytes()
                updated = re.sub(rb'guid: ([a-f0-9]{32})',
                    lambda m: b'guid: ' + aliases.get(m[1].decode(), m[1].decode()).encode(), raw)
                if raw != updated:
                    path.write_bytes(updated)
    rows = []
    for name in sorted(outputs):
        original, path = ROOT / name, stage / name
        before = sha(original) if original.exists() else None
        after = sha(path)
        changed_format = False
        if before and before != after and path.suffix in ('.prefab', '.asset', '.mat'):
            changed_format = file_layout(original) != file_layout(path)
        rows.append(dict(path=name, previous_sha256=before, sha256=after,
            format_changed=changed_format, required_dependency=before is None))
    assert catalog in {row['path'] for row in rows}
    selected = json.loads((ROOT / catalog).read_bytes())
    current = json.loads((stage / catalog).read_bytes())
    assert all(selected[key] == current[key] for key in catalog_sections) and current['manifest'] == OfficialSource().version
    result = dict(manifest=OfficialSource().version, apk_sha256=OfficialSource().apk_sha256,
        inputs=inputs, conversion_sha256=sha(work / 'current-native-conversion.json'),
        outputs=rows, reused_dependencies=reuse, retained_current_sprites=retained_sprites, guid_aliases=aliases,
        operation='Replace only existing native graph resources and required dependencies. Reuse byte-identical installed dependency payloads, preserve source subtrees and managed records, retain existing catalog entries, paths and GUIDs. Validate changed layouts before installation.')
    (work / (family + '-installation-plan.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native graph outputs:', len(rows), 'changed:', sum(row['previous_sha256'] != row['sha256'] for row in rows),
        'changed layouts:', sum(row['format_changed'] for row in rows), 'reused dependencies:', len(reuse), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    finalize(parser.parse_args().work)
