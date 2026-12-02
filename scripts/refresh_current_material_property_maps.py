"""Replace existing Material contents while retaining their native serialization format."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import struct
import traceback

import yaml

from bind_current_material_fields import compare
from bind_current_weapon_materials import material, EDITOR
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer, texture_equivalent
from prepare_unity_profession_reward_sprites import Dumper
from UnityPy.classes.PPtr import PPtr
from PIL import Image


MAPS = ('m_TexEnvs', 'm_Ints', 'm_Floats', 'm_Colors')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_key(source):
    return source.get('bundle', Path(source.get('input', '')).name), str(source['path_id'])


def walk(value, path=''):
    if isinstance(value, dict):
        yield value, path
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from walk(child, path + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk(child, path + '/' + str(index))


def container(value):
    if isinstance(value, dict):
        return 'map'
    if isinstance(value, list):
        return 'array'
    raise ValueError('Unexpected native material property container')


def map_value(values, previous):
    values = dict(values)
    if isinstance(previous, dict):
        return values
    assert isinstance(previous, list)
    return [{key: value} for key, value in values.items()]


def original_material(raw):
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    assert re.findall(r'(?m)^--- !u!21 &(\d+)$', text) == ['2100000']
    text = re.sub(r'(?m)^%[^\n]*\n|^--- !u!21 &2100000\n', '', text)
    return yaml.safe_load(text)['Material']


def normalized_material(raw):
    value = material(raw)
    tags = value['stringTagMap']
    if isinstance(tags, list):
        assert all(isinstance(row, dict) and len(row) == 1 for row in tags)
        value['stringTagMap'] = {key: child for row in tags for key, child in row.items()}
        assert len(value['stringTagMap']) == len(tags)
    return value


def normalize_values(source, value, field='Material'):
    if isinstance(source, dict) and isinstance(value, dict):
        return {k: normalize_values(source[k], v, field + '/' + k) if k in source else v for k, v in value.items()}
    if isinstance(source, (list, tuple)) and isinstance(value, dict):
        mapped = dict(source)
        return {k: normalize_values(mapped[k], v, field + '/' + k) if k in mapped else v for k, v in value.items()}
    if isinstance(source, float) and isinstance(value, str) and value in ('Infinity', '-Infinity', 'NaN'):
        return float(value)
    if isinstance(source, str) and isinstance(value, bool) and '/stringTagMap/' in field:
        return str(value).lower()
    return value


def finite(value):
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [finite(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return 'NaN' if math.isnan(value) else 'Infinity' if value > 0 else '-Infinity'
    return value


def material_format(raw):
    def shape(value, key=''):
        if key in (*MAPS, 'stringTagMap'):
            return container(value)
        if isinstance(value, dict):
            if 'fileID' in value and set(value).issubset({'fileID', 'guid', 'type'}):
                return 'pointer'
            return {k: shape(v, k) for k, v in value.items()}
        return 'array' if isinstance(value, list) else 'scalar'
    value = original_material(raw)
    return (value['serializedVersion'], value['m_SavedProperties'].get('serializedVersion'), shape(value))


def stage(work, selection_path=None, dependency_receipts=()):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    source = OfficialSource()
    selection = json.loads((selection_path or work / 'changed-material-field-differences.json').read_bytes())
    history = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, docs, checked, dependency_classes, raw_cache = {}, {}, {}, {}, {}
    owned_receipts = {path.resolve().relative_to(ROOT).as_posix() for path in dependency_receipts}
    assert all(path.startswith('assets/reference/') and path.endswith('-source-manifest.json') for path in owned_receipts)

    def read(name):
        assert name not in dirty or name in owned_receipts, ('Concurrent source edit', name)
        if name in raw_cache:
            return raw_cache[name]
        raw = (ROOT / name).read_bytes()
        digest = sha(raw)
        assert name not in inputs or inputs[name] == digest, ('Source changed while staging', name)
        inputs[name] = digest
        raw_cache[name] = raw
        return raw

    def document(name):
        if name not in docs:
            docs[name] = json.loads(read(name))
        return docs[name]

    texture_cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    texture_receipt = texture_cache / 'source-manifest.json'
    texture_inventory = document(texture_receipt.relative_to(ROOT).as_posix())
    assert texture_inventory['manifest'] == source.version and texture_inventory['completed']
    assert texture_inventory['inventory_sha256'] == sha(read((texture_cache.parent / 'inventory.json').relative_to(ROOT).as_posix()))
    texture_bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in texture_inventory['textures']}
    old_paths = json.loads((work / 'material-dependency-source-candidates.json').read_bytes())['paths']
    needed_guids = set()
    for row in selection:
        needed_guids.update(g.decode() for g in re.findall(rb'guid: ([a-f0-9]{32})', (ROOT / row['path']).read_bytes())
            if not g.startswith(b'0000000000000000') and g.decode() not in old_paths)
    if needed_guids:
        pattern = work / 'material-rebinding-meta-guids.txt'
        pattern.write_text('\n'.join('guid: ' + g for g in sorted(needed_guids)) + '\n', encoding='ascii')
        result = subprocess.run(['git', 'grep', '--cached', '-l', '-z', '-F', '-f', str(pattern), '--', ':(glob)unity/**/*.meta'],
            cwd=ROOT, capture_output=True)
        assert result.returncode in (0, 1)
        for name in result.stdout.decode().split('\0'):
            if name:
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / name).read_bytes())[1].decode()
                if guid in needed_guids:
                    old_paths.setdefault(guid, []).append(name.removesuffix('.meta'))
    aliases, alias_records = {}, {}

    def retained_texture(target, prior, apk):
        if not prior or 'guid' not in prior:
            return None
        key = (target.assets_file.name.lower(), str(target.path_id), prior['guid'])
        if key in aliases:
            return aliases[key]
        record = texture_bank[key[:2]]
        assert sha(target.get_raw_data()) == record['source']['object_sha256']
        output, = [r for r in record['outputs'] if r['path'].endswith('.asset')]
        payload = read((texture_cache / output['path']).relative_to(ROOT).as_posix())
        assert sha(payload) == output['sha256']
        for path in old_paths.get(prior['guid'], []):
            if path in dirty or path + '.meta' in dirty:
                continue
            raw, meta = read(path), read(path + '.meta')
            if path.endswith('.png'):
                texture = target.read()
                importer = yaml.safe_load(meta)['TextureImporter']
                settings, original = importer['textureSettings'], texture.m_TextureSettings
                sampler = (settings['filterMode'] == original.m_FilterMode and settings['aniso'] == original.m_Aniso
                    and struct.pack('<f', float(settings['mipBias'])) == struct.pack('<f', original.m_MipBias)
                    and all(settings['wrap' + axis] == getattr(original, 'm_Wrap' + axis) for axis in 'UVW')
                    and importer['mipmaps']['enableMipMap'] == 0 and importer['mipmaps']['sRGBTexture'] == texture.m_ColorSpace)
                match = re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', payload)
                native_format = int(re.search(rb'(?m)^  m_TextureFormat: (\d+)', payload)[1])
                pixels = bytes.fromhex(match[1].decode()) if match else b''
                if native_format == 1:
                    pixels = b''.join(bytes((255, 255, 255, a)) for a in pixels)
                image = Image.open(io.BytesIO(raw)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                equivalent = (texture.m_MipCount == 1 and sampler and image.size == (texture.m_Width, texture.m_Height)
                    and image.tobytes() == pixels)
            else:
                headers = re.findall(rb'(?m)^--- !u!\d+ &[^\r\n]+', raw)
                standalone = len(headers) == 1 and re.match(rb'--- !u!28 &\d+$', headers[0])
                equivalent = bool(standalone) and texture_equivalent(raw, payload)
            if not equivalent:
                continue
            entry = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(target),
                cab=target.assets_file.name, object_sha256=sha(target.get_raw_data()), cached_output=output,
                pixels_sha256=record['pixels_sha256'], method='Retain identical complete current texture data and existing loading identity',
                alias=True)
            alias_records[(path, key[:2])] = entry
            aliases[key] = entry
            return entry
        aliases[key] = None
        return None

    # Installed current dependency receipts supply real object identities. A
    # dependency is used only after checking its installed payload and metadata.
    bank = {}
    receipts = [p for p in subprocess.check_output(['git', 'ls-files', '-z', 'assets/reference']).decode().split('\0')
        if p.endswith('source-manifest.json') and '/current-' in p and p not in dirty]
    receipts = sorted(set(receipts) | owned_receipts)
    for name in receipts:
        raw = (ROOT / name).read_bytes()
        try:
            doc = json.loads(raw)
        except ValueError:
            continue
        if doc.get('manifest') != source.version:
            continue
        receipt_digest = sha(raw)
        for row, ptr in walk(doc):
            identity, path = row.get('source'), row.get('path')
            if not isinstance(identity, dict) or not isinstance(path, str) or not path.startswith('unity/'):
                continue
            if 'path_id' not in identity or not (identity.get('bundle') or identity.get('input')):
                continue
            digest = row.get('sha256', doc.get('inputs', {}).get(path) if isinstance(doc.get('inputs'), dict) else None)
            meta = row.get('meta_sha256', doc.get('inputs', {}).get(path + '.meta') if isinstance(doc.get('inputs'), dict) else None)
            if not digest or not meta:
                continue
            bank.setdefault(source_key(identity), []).append(dict(path=path, sha256=digest, meta_sha256=meta,
                receipt=name, receipt_sha256=receipt_digest, pointer=ptr, source=identity,
                file_id=row.get('file_id'), embedded=row.get('embedded', False),
                local_cache=row.get('local_cache')))

    def installed(entry, expected_class):
        path = entry['path']
        key = (path, entry.get('file_id'))
        if key not in checked:
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == entry['sha256'] and sha(meta) == entry['meta_sha256'], path
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
            if entry.get('embedded'):
                assert expected_class == 28 and isinstance(entry.get('file_id'), int)
                selected = [header for header in headers if int(header[1]) == entry['file_id']]
                assert len(selected) == 1 and int(selected[0][0]) == 28, ('Embedded Texture2D identity differs', path)
                header = selected[0]
            else:
                assert len(headers) <= 1, ('Embedded dependency requires a separate object binding', path)
                header = headers[0] if headers else None
            file_id = int(header[1]) if header else 4800000 if path.endswith(('.shader', '.shadergraph')) else 2800000 if path.endswith('.png') else None
            assert file_id is not None, ('Unmapped dependency format', path)
            dependency_classes[key] = int(header[0]) if header else 48 if path.endswith(('.shader', '.shadergraph')) else 28
            checked[key] = dict(fileID=file_id, guid=guid, type=3 if path.endswith(('.shader', '.shadergraph', '.png')) else 2)
        assert dependency_classes[key] == expected_class, ('Dependency class differs from current object', path)
        if not entry.get('alias'):
            receipt = entry['receipt']
            assert sha(read(receipt)) == entry['receipt_sha256']
            assert pointer(document(receipt), entry['pointer'])['source'] == entry['source']
        return checked[key]

    outputs, pending = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in selection:
            path = row['path']
            if path not in history or path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Historical installation or concurrent edit requires recovery'))
                continue
            previous = history[path]
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            assert sha(raw) == previous['previous_sha256'] and sha(meta) == previous['meta_sha256']
            for original in previous['historical']:
                assert pointer(document(original['receipt']), original['pointer']) == original['sha256']
                if original['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                    transition = previous['transition']
                    binding = pointer(document(transition['receipt']), transition['pointer'])
                    assert binding == transition['record']
                    assert binding['after'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
                    for revision, field in ((transition['git_parent'], 'before'), (transition['git_commit'], 'after')):
                        snapshot = subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)
                        assert sha(snapshot) == transition['git_' + field + '_sha256']
                        mode = transition['snapshot_newlines'][field]
                        if mode in ('LF', 'CRLF'):
                            snapshot = snapshot.replace(b'\r\n', b'\n')
                            if mode == 'CRLF':
                                snapshot = snapshot.replace(b'\n', b'\r\n')
                        else:
                            assert mode == 'original'
                        assert sha(snapshot) == binding[field]
                        if field == 'before':
                            assert original['sha256'] in (sha(snapshot), sha(snapshot.replace(b'\r\n', b'\n')))
                    generator = transition['generator']
                    assert sha(read(generator['path'])) == generator['sha256']
            old = material(raw)
            old_layout = original_material(raw)
            candidates = row['candidates']
            online = [r for r in candidates if r['current']['source'].get('origin') == 'official_cdn']
            candidates = online or candidates
            payloads, proofs = [], []
            for candidate in candidates:
                current = candidate['current']
                try:
                    apk.load(canonical_bundle_name(apk.cabs[current['cab']], apk.index))
                    obj = apk.env.get_cab(current['cab']).objects[int(current['path_id'])]
                    assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == current['object_sha256']
                    native = obj.read_typetree(check_read=True)
                    native_name = native['m_Name']
                    identity_alias = row.get('identity_alias')
                    if identity_alias:
                        original = pointer(document(identity_alias['receipt']), identity_alias['pointer'])
                        loading_name = pointer(document(identity_alias['configuration']), identity_alias['configuration_pointer'])
                        assert source_key(original) == source_key(apk.provenance(obj))
                        assert original['fields']['m_Name'] == native_name
                        assert loading_name == old['m_Name']
                        # A recorded generated loading name is not an official
                        # material-name search or a change to its native rules.
                        native['m_Name'] = loading_name
                    else:
                        assert native_name == old['m_Name']
                    bound, guids = [], {}

                    def relocate(value, prior=None, field='Material'):
                        if isinstance(value, dict):
                            if set(value) == {'m_FileID', 'm_PathID'}:
                                if not value['m_PathID']:
                                    return dict(fileID=0)
                                target = PPtr(**value, assetsfile=obj.assets_file).deref()
                                origin = apk.provenance(target)
                                choices = sorted(bank.get(source_key(origin), []), key=lambda r: r['path'] != (prior or {}).get('_path'))
                                if prior and prior.get('guid'):
                                    choices.sort(key=lambda r: re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (r['path'] + '.meta')).read_bytes())[1].decode() != prior['guid'])
                                if target.type.name == 'Texture2D':
                                    alias = retained_texture(target, prior, apk)
                                    if alias is not None:
                                        choices.insert(0, alias)
                                assert choices, ('Current dependency has no installed binding', field, origin)
                                entry = choices[0]
                                result = installed(entry, int(target.type))
                                guids[result['guid']] = dict(source=origin)
                                bound.append(dict(field=field, pointer=result, path=entry['path'], source=origin,
                                    receipt=entry.get('receipt'), record_pointer=entry.get('pointer'),
                                    retained_texture=bool(entry.get('alias')), class_id=int(target.type),
                                    local_cache=entry.get('local_cache')))
                                return result
                            return {k: relocate(c, prior.get(k) if isinstance(prior, dict) else None, field + '/' + k) for k, c in value.items()}
                        if isinstance(value, (list, tuple)):
                            if field.rsplit('/', 1)[-1] in (*MAPS, 'stringTagMap'):
                                previous_map = prior if isinstance(prior, dict) else {k: v for r in (prior or []) for k, v in r.items()}
                                mapped = [(k, relocate(v, previous_map.get(k), field + '/' + k)) for k, v in value]
                                return map_value(mapped, prior)
                            return [relocate(c, None, field + '/' + str(i)) for i, c in enumerate(value)]
                        return int(value) if isinstance(value, bool) else value

                    updated = relocate(native, old_layout)
                    for key, value in EDITOR.items():
                        assert old[key] == value
                        if key in old_layout:
                            updated[key] = deepcopy(value)
                    if 'serializedVersion' in old_layout['m_SavedProperties']:
                        updated['m_SavedProperties']['serializedVersion'] = old_layout['m_SavedProperties']['serializedVersion']
                    assert set(updated) == set(old_layout), 'Material root field layout changes'
                    for key in MAPS:
                        assert container(updated['m_SavedProperties'][key]) == container(old_layout['m_SavedProperties'][key])
                    assert container(updated['stringTagMap']) == container(old_layout['stringTagMap'])
                    body = yaml.dump(dict(Material=updated), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)
                    body = re.sub(r"(?<![\w'\"])\.inf(?![\w'\"])", 'Infinity', body)
                    body = re.sub(r"(?<![\w'\"])\.nan(?![\w'\"])", 'NaN', body)
                    payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode()
                    if b'\r\n' in raw:
                        payload = payload.replace(b'\n', b'\r\n')
                    assert material_format(raw) == material_format(payload), 'Material serialization format changes'
                    compare(native, normalize_values(native, normalized_material(payload)), obj, apk, guids, [], 'Material')
                    try:
                        compare(native, normalize_values(native, normalized_material(raw)), obj, apk, guids, [], 'Material')
                        payload = raw
                    except (ValueError, AssertionError, KeyError):
                        pass
                    payloads.append(payload)
                    proofs.append(dict(source=apk.provenance(obj), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                        references=bound, content_changes=candidate['changes'], native_name=native_name,
                        identity_alias=identity_alias))
                except (AssertionError, ValueError, KeyError, FileNotFoundError) as error:
                    location = traceback.extract_tb(error.__traceback__)[-1]
                    pending.append(dict(path=path, reason=type(error).__name__ + ': ' + str(error),
                        location=dict(file=Path(location.filename).name, line=location.lineno)))
                    payloads.clear()
                    break
            if not payloads:
                continue
            assert len({sha(p) for p in payloads}) == 1, ('Ambiguous current material', path)
            output = work / 'material-properties-staged' / path
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(payloads[0])
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payloads[0]), meta_sha256=sha(meta),
                historical=previous['historical'], history_transition=previous.get('transition'), sources=proofs,
                format='Material class 21, version 8; existing property-map/array containers and version 3 retained'))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name in ('scripts/refresh_current_material_property_maps.py', 'scripts/bind_current_material_fields.py',
                 'scripts/bind_current_weapon_materials.py', 'scripts/current_native_apk.py', 'scripts/prepare_unity_profession_reward_sprites.py',
                 'scripts/refresh_current_existing_sprites.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    used_aliases = {(r['path'], source_key(r['source'])) for row in outputs for src in row['sources']
        for r in src['references'] if r['retained_texture']}
    retained = [entry for entry in alias_records.values() if (entry['path'], source_key(entry['source'])) in used_aliases]
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, pending=pending, textures=retained,
        operation='Replace only existing Material contents from verified current native objects. Resolve actual current Shader/Texture pointers to already installed current dependencies. Keep Material class/version, root field layout, property-container spelling, GUIDs and metadata. Shader parameter names and keyword array lengths are resource contents, not new serialization formats. No unused resource conversion or same-format runtime validation. Unresolved dependencies and actual format changes remain pending.')
    (work / 'material-properties-plan.json').write_bytes((json.dumps(finite(plan), ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8'))
    print('Staged current Material property maps:', len(outputs), 'pending', len(pending), flush=True)


def install(work, destination):
    work, destination = work.resolve(), destination.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert destination.is_relative_to((ROOT / 'assets/reference').resolve()) and not destination.exists()
    raw = (work / 'material-properties-plan.json').read_bytes()
    plan = json.loads(raw)
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    payloads = []
    for row in plan['outputs']:
        path = ROOT / row['path']
        previous, payload = path.read_bytes(), (work / 'material-properties-staged' / row['path']).read_bytes()
        assert sha(previous) == row['previous_sha256'] and sha(payload) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert material_format(previous) == material_format(payload), row['path']
        payloads.append((path, previous, payload))
    for path, previous, payload in payloads:
        if previous != payload:
            temporary = Path(str(path) + '.current.tmp')
            assert not temporary.exists()
            temporary.write_bytes(payload)
            temporary.replace(path)
    assert not destination.exists()
    destination.write_bytes(raw)
    print('Installed current Material property maps:', len(payloads), 'changed', sum(a != b for _, a, b in payloads), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', type=Path)
    parser.add_argument('--selection', type=Path, help='JSON array of existing material/current-object selections')
    parser.add_argument('--dependency-receipt', action='append', type=Path, default=[], help='Explicit current dependency receipt prepared by this resource transaction')
    args = parser.parse_args()
    install(args.work, args.install) if args.install else stage(args.work, args.selection, args.dependency_receipt)
