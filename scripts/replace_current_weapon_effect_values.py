"""Apply current weapon effect values and consumer-selected existing texture payloads."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import struct

from UnityPy.classes import PPtr

from bind_current_material_fields import compare
from bind_current_materials import sha
from bind_current_weapon_effect_materials import RECEIPT, material
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout
from replace_current_native_images import serialization_format


TEXTURES = 'assets/reference/current-weapon-prefab-textures-source-manifest.json'


def number(value):
    assert math.isfinite(value)
    text = format(value, '.9g')
    if 'e' in text:
        mantissa, exponent = text.split('e')
        text = (mantissa if '.' in mantissa else mantissa + '.0') + 'e' + exponent
    elif '.' not in text:
        text += '.0'
    assert struct.pack('<f', float(text)) == struct.pack('<f', value)
    return text.encode()


def numeric_values(raw, native):
    before = material(raw)
    changes = []
    floats = dict(native['m_SavedProperties']['m_Floats'])
    installed = before['m_SavedProperties']['m_Floats']
    assert set(floats) == set(installed)
    for key, value in floats.items():
        if struct.pack('<f', value) == struct.pack('<f', installed[key]):
            continue
        pattern = rb'(?m)^(      ' + re.escape(key.encode()) + rb': )[^\r\n]*'
        raw, count = re.subn(pattern, lambda m: m[1] + number(value), raw)
        assert count == 1, key
        changes.append(dict(field='m_SavedProperties/m_Floats/' + key, previous=installed[key], value=value))
    for key, texture in native['m_SavedProperties']['m_TexEnvs']:
        old = before['m_SavedProperties']['m_TexEnvs'][key]
        for vector in ('m_Scale', 'm_Offset'):
            for coordinate in ('x', 'y'):
                value = texture[vector][coordinate]
                if struct.pack('<f', value) == struct.pack('<f', old[vector][coordinate]):
                    continue
                block = rb'(?ms)(^      ' + re.escape(key.encode()) + rb':\r?\n)(.*?)(?=^      \S|^    \S|\Z)'
                def replace_block(match):
                    vector_pattern = rb'(?m)^(        ' + vector.encode() + rb': \{)([^}\r\n]+)(\})'
                    def replace_vector(vector_match):
                        updated, count = re.subn(rb'(\b' + coordinate.encode() + rb': )[^,}]+',
                            lambda m: m[1] + number(value), vector_match[2])
                        assert count == 1
                        return vector_match[1] + updated + vector_match[3]
                    updated, count = re.subn(vector_pattern, replace_vector, match[2])
                    assert count == 1, vector
                    return match[1] + updated
                raw, count = re.subn(block, replace_block, raw)
                assert count == 1, key
                changes.append(dict(field=f'm_SavedProperties/m_TexEnvs/{key}/{vector}/{coordinate}',
                    previous=old[vector][coordinate], value=value))
    return raw, changes


def replace_values(work):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    fx_raw, textures_raw = (ROOT / RECEIPT).read_bytes(), (ROOT / TEXTURES).read_bytes()
    fx, texture_proof = json.loads(fx_raw), json.loads(textures_raw)
    assert fx['manifest'] == texture_proof['manifest'] == source.version
    assert fx['pending']
    conversion_path = cache / 'all-assets/windows-textures/source-manifest.json'
    conversion_raw = conversion_path.read_bytes()
    conversion = json.loads(conversion_raw)
    assert conversion['manifest'] == source.version and conversion['completed']
    bank = {(Path(r['source']['input']).name, str(r['source']['path_id'])): r for r in conversion['textures']
        if r['source']['input'].startswith('inputs/DefaultPackage/')}
    texture_rows, guids = {}, {}
    for row in texture_proof['outputs']:
        meta = (ROOT / (row['path'] + '.meta')).read_bytes()
        assert sha(meta) == row['meta_sha256']
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        texture_rows[guid] = row
        s = row['source']
        guids[guid] = dict(source=dict(bundle=Path(s['input']).name, path_id=str(s['path_id'])))
    for row in fx['outputs']:
        for match in row['sources']:
            for reference in match['references']:
                guids[reference['pointer']['guid']] = dict(source=reference['source'])
    materials, required = [], defaultdict(dict)
    staged_textures, staged_materials = {}, {}
    with CurrentNativeApk(cache, source.version) as apk:
        bundles = {}
        selections = [(r['path'], r['sources']) for r in fx['outputs']]
        selections += [(r['path'], r['candidates'] + r.get('matching_sources', [])) for r in fx['pending']]
        for path, descriptors in selections:
            raw = (ROOT / path).read_bytes()
            data = material(raw)
            entries = []
            for descriptor in descriptors:
                identity = descriptor['source']
                if identity['bundle'] not in bundles:
                    bundles[identity['bundle']] = {str(o.path_id): o for o in apk.objects(identity['bundle'])}
                obj = bundles[identity['bundle']][str(identity['path_id'])]
                assert obj.type.name == 'Material'
                fields = obj.read_typetree(check_read=True)
                entries.append((obj, fields, descriptor))
                for key, value in fields['m_SavedProperties']['m_TexEnvs']:
                    installed = data['m_SavedProperties']['m_TexEnvs'][key]['m_Texture']
                    guid = installed.get('guid')
                    if guid not in texture_rows or not value['m_Texture']['m_PathID']:
                        continue
                    target = PPtr(**value['m_Texture'], assetsfile=obj.assets_file).deref()
                    target_source = apk.provenance(target)
                    assert target.type.name == 'Texture2D'
                    identity_key = target_source['bundle'], str(target.path_id)
                    record = bank[identity_key]
                    assert sha(target.get_raw_data()) == record['source']['object_sha256']
                    assert target.assets_file.name.lower() == record['source']['cab'].lower()
                    required[guid][identity_key] = dict(source=target_source, record=record,
                        material_source=apk.provenance(obj), property=key)
            materials.append((path, raw, data, entries))
        aliases = {}
        for guid, identities in required.items():
            current_row = texture_rows[guid]
            previous_identity = (Path(current_row['source']['input']).name, str(current_row['source']['path_id']))
            if set(identities) == {previous_identity}:
                continue
            payloads = {}
            for identity, entry in identities.items():
                output, = [r for r in entry['record']['outputs'] if r['path'].endswith('.asset')]
                raw = (cache / 'all-assets/windows-textures' / output['path']).read_bytes()
                assert sha(raw) == output['sha256']
                payloads[identity] = (raw, output)
            assert len({sha(p[0]) for p in payloads.values()}) == 1, ('Existing shared texture requires split bindings', current_row['path'])
            canonical = min(identities, key=lambda k: (identities[k]['source'].get('origin') != 'official_cdn', k))
            entry = identities[canonical]
            raw, output = payloads[canonical]
            path = current_row['path']
            previous = (ROOT / path).read_bytes()
            assert sha(previous) == current_row['sha256']
            header = re.search(rb'(?m)^--- !u!28 &(-?\d+)', previous)[1]
            raw, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + header, raw)
            assert count == 1
            raw = retain_version_layout(previous, retain_editor_defaults(previous, raw))
            assert serialization_format(previous) == serialization_format(raw), ('Texture format changed', path)
            if b'\r\n' in previous:
                raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            updated = deepcopy(current_row)
            updated.update(sha256=sha(raw), source=entry['record']['source'],
                pixels_sha256=entry['record']['pixels_sha256'], cached_output=output)
            updated['consumer_selected_sources'] = [dict(source=e['source'], object_sha256=e['record']['source']['object_sha256'],
                cached_output=payloads[k][1], material_source=e['material_source'], property=e['property']) for k, e in identities.items()]
            updated['selection'] = 'Follow actual current Material Texture PPtrs. Supersede the retained APK copy; multiple current native copies may share this existing GUID only when their complete verified Windows Texture2D payloads are byte-identical.'
            aliases[guid] = set(identities)
            guids[guid] = dict(source=dict(bundle=canonical[0], path_id=canonical[1]))
            staged_textures[path] = dict(previous_sha256=sha(previous), raw=raw, row=updated)
        pending_paths = {r['path']: r for r in fx['pending']}
        promoted = []
        for path, raw, data, entries in materials:
            if path not in pending_paths:
                continue
            outputs, payloads = [], []
            for obj, fields, descriptor in entries:
                updated_raw, changes = numeric_values(raw, fields)
                installed = material(updated_raw)
                local_guids = dict(guids)
                for key, value in fields['m_SavedProperties']['m_TexEnvs']:
                    pointer = installed['m_SavedProperties']['m_TexEnvs'][key]['m_Texture']
                    guid = pointer.get('guid')
                    if guid not in aliases or not value['m_Texture']['m_PathID']:
                        continue
                    target = PPtr(**value['m_Texture'], assetsfile=obj.assets_file).deref()
                    identity = apk.provenance(target)
                    assert (identity['bundle'], identity['path_id']) in aliases[guid]
                    local_guids[guid] = dict(source=identity)
                references = []
                compare(fields, installed, obj, apk, local_guids, references, 'Material')
                outputs.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), references=references,
                    consumers=descriptor['consumers'], numeric_changes=changes,
                    **({'lookup': descriptor['lookup']} if 'lookup' in descriptor else {})))
                payloads.append(updated_raw)
            assert payloads and len({sha(p) for p in payloads}) == 1, ('Current material requires split bindings', path)
            meta = (ROOT / (path + '.meta')).read_bytes()
            promoted.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payloads[0]), meta_sha256=sha(meta), sources=outputs,
                operation='Replace only changed Float32 property/UV values in the existing material spelling; retain GUIDs, metadata, fields, versions and references. Full current native field and dependency comparison passes after consumer-selected texture rebinding.'))
            staged_materials[path] = dict(previous_sha256=sha(raw), raw=payloads[0])
        union = apk.native_union_identity
    assert len(promoted) == len(fx['pending'])
    for path, entry in {**staged_textures, **staged_materials}.items():
        staged = work / 'effect-resource-staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(entry['raw'])
        assert sha((ROOT / path).read_bytes()) == entry['previous_sha256'], path
    assert (ROOT / RECEIPT).read_bytes() == fx_raw and (ROOT / TEXTURES).read_bytes() == textures_raw
    for row in texture_proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in fx['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    generator = dict(path='scripts/replace_current_weapon_effect_values.py', sha256=sha(Path(__file__).read_bytes()))
    texture_proof['outputs'] = [staged_textures[r['path']]['row'] if r['path'] in staged_textures else r for r in texture_proof['outputs']]
    texture_proof['consumer_selection_generator'] = generator
    texture_proof['inputs'][union['path']] = union['sha256']
    texture_proof['inputs'][conversion_path.relative_to(ROOT).as_posix()] = sha(conversion_raw)
    fx['outputs'].extend(promoted)
    fx['outputs'].sort(key=lambda r: r['path'])
    fx['pending'] = []
    assert len({r['path'] for r in fx['outputs']}) == 424
    fx['value_update_generator'] = generator
    fx['scope'] += ' Current numeric changes retain the existing serialized spelling and versions. Texture identities follow actual current material references; byte-identical complete converted texture copies may share an existing local GUID with explicit current source aliases.'
    texture_payload = encode(texture_proof)
    fx['inputs'] = [r for r in fx['inputs'] if r['path'] != TEXTURES]
    fx['inputs'].append(dict(path=TEXTURES, sha256=sha(texture_payload)))
    for path, entry in {**staged_textures, **staged_materials}.items():
        if sha(entry['raw']) != entry['previous_sha256']:
            (ROOT / path).write_bytes(entry['raw'])
    (ROOT / TEXTURES).write_bytes(texture_payload)
    (ROOT / RECEIPT).write_bytes(encode(fx))
    print('Current weapon effect materials:', len(fx['outputs']), 'numeric files changed:',
        sum(sha(r['raw']) != r['previous_sha256'] for r in staged_materials.values()),
        'consumer-selected existing textures:', len(staged_textures), 'texture files changed:',
        sum(sha(r['raw']) != r['previous_sha256'] for r in staged_textures.values()), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    replace_values(work)
