"""Refresh installed native textures, including renamed generated atlas aliases."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

import yaml

from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout

RECEIPT = 'assets/reference/current-remaining-native-textures-source-manifest.json'
EMPTY_FONT_ATLAS = 'unity/Assets/Official/ProfessionUI/Native/TextMesh Pro/Assets/Fonts & Materials/MPLUSRounded1c-Medium Atlas.asset'
ATLAS = re.compile(r'^sactx-(\d+)-(\d+)x(\d+)-(ASTC \d+x\d+)-(.+)_Atlas-[0-9a-f]{8}$')


def atlas_family(name):
    match = ATLAS.fullmatch(name)
    return (match[1], match[4], match[5]) if match else None


def native_records(value, location=''):
    if isinstance(value, dict):
        source = value.get('source')
        if isinstance(source, dict) and not source.get('bundle'):
            source = source.get('retained', source)
        digest = value.get('original_sha256', value.get('raw_sha256', value.get('object_sha256', value.get('payload_sha256'))))
        if isinstance(source, dict):
            digest = digest or source.get('object_sha256', source.get('objectSha256'))
        paths = []
        for key in ('path', 'output', 'converted', 'native_path', 'native_source'):
            path = value.get(key)
            if isinstance(path, dict):
                path = path.get('path')
            if isinstance(path, str):
                paths.append(path.replace('\\', '/'))
        if isinstance(source, dict) and source.get('bundle') and source.get('path_id') and digest and (
                value.get('type') == 'Texture2D' or value.get('rgba_sha256') or value.get('pixel_sha256')
                or any(p.endswith('.asset') for p in paths)):
            yield dict(record=dict(value, source=source), pointer=location, paths=paths, sha256=digest)
        for key, child in value.items():
            if isinstance(child, (dict, list)) and key not in ('source', 'validation', 'schemas') and (key != 'inputs' or isinstance(child, list)):
                yield from native_records(child, location + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from native_records(child, location + '/' + str(index))


def pixel_buffer(raw):
    match = re.search(rb'(?m)^  _typelessdata: [\'\"]?([a-fA-F0-9]*)[\'\"]?\r?$', raw)
    assert match, 'Require one complete inline native pixel buffer'
    return bytes.fromhex(match[1].decode())


def mip_layout(raw):
    header = raw[:16384]
    fields = (b'm_MipCount', b'm_ImageCount', b'm_TextureDimension', b'm_MipsStripped')
    matches = [re.search(rb'(?m)^  ' + field + rb': (\d+)\r?$', header) for field in fields]
    assert all(matches), 'Require complete native mip/topology descriptors'
    return tuple(int(match[1]) for match in matches)


def check_mips(texture, row, payload):
    if texture.m_CompleteImageSize == 0:
        assert texture.m_Width == texture.m_Height == 0 and texture.image_data == b''
        assert texture.m_StreamData.size == 0 and not texture.m_StreamData.path
        encoded = b''
    else:
        encoded = texture.get_image_data()
    assert len(encoded) == texture.m_CompleteImageSize * texture.m_ImageCount
    pixels = pixel_buffer(payload)
    assert len(pixels) == row['pixel_bytes'] and sha(pixels) == row['pixels_sha256']
    source_ranges, target_ranges = [], []
    for mip in row['mips']:
        if 'astc_offset' in mip:
            offset = mip['source_face_offset'] + mip['astc_offset']
            size, digest = mip['astc_size'], mip['astc_sha256']
            output_size, output_digest = mip['rgba_size'], mip['rgba_sha256']
        else:
            offset, size, digest = mip['source_offset'], mip['source_size'], mip['source_sha256']
            output_size, output_digest = mip['native_size'], mip['native_sha256']
        assert sha(encoded[offset:offset + size]) == digest
        native_offset = mip['native_offset']
        assert sha(pixels[native_offset:native_offset + output_size]) == output_digest
        source_ranges.append((offset, offset + size))
        target_ranges.append((native_offset, native_offset + output_size))
    for ranges, size in ((source_ranges, len(encoded)), (target_ranges, len(pixels))):
        cursor = 0
        for begin, end in sorted(ranges):
            assert begin == cursor and end > begin, 'Complete ordered mip coverage'
            cursor = end
        assert cursor == size
    return sha(encoded)


def stage(work, selection_path, receipt=RECEIPT):
    generator_sha256 = sha(Path(__file__).read_bytes())
    source = OfficialSource()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert receipt.startswith('assets/reference/current-') and receipt.endswith('-source-manifest.json')
    assert not (ROOT / receipt).exists()
    os.utime(work, None)
    selected_raw = selection_path.read_bytes()
    selected = json.loads(selected_raw)
    assert selected['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    pending_basis = None
    if receipt != RECEIPT:
        assert RECEIPT not in dirty
        parent_raw = (ROOT / RECEIPT).read_bytes()
        parent = json.loads(parent_raw)
        assert {r['path'] for r in selected['remaining']} == {r['path'] for r in parent['pending']}
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
        committed = subprocess.check_output(['git', 'show', head + ':' + RECEIPT], cwd=ROOT)
        assert sha(committed) == sha(parent_raw)
        pending_basis = dict(path=RECEIPT, sha256=sha(parent_raw), commit=head)

    def read(path):
        assert path not in dirty, ('Concurrent texture input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion'
    union_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    inventory_path = (cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()
    converted = cache / 'all-assets/windows-textures'
    conversion_path = (converted / 'source-manifest.json').relative_to(ROOT).as_posix()
    union, inventory, conversion = [json.loads(read(path)) for path in (union_path, inventory_path, conversion_path)]
    shared = json.loads(read('assets/reference/shared-textures-source-manifest.json'))
    assert union['manifest'] == inventory['manifest'] == conversion['manifest'] == source.version
    assert union['apk_sha256'] == source.apk_sha256 and conversion['completed']
    assert inventory['input_manifest_sha256'] == inputs[union_path]
    assert conversion['inventory_sha256'] == inputs[inventory_path]
    bank = {}
    source_inputs = {row['output']: row for row in union['inputs']}
    for row in conversion['textures']:
        native = row['source']
        if native['input'].startswith('inputs/DefaultPackage/'):
            key = Path(native['input']).name, str(native['path_id'])
            assert key not in bank
            bank[key] = row
        elif (source_inputs[native['input']]['format'] == 'builtin'
                and native['cab'].lower() == 'globalgamemanagers.assets'):
            key = source_inputs[native['input']]['source']['apk_entry'], str(native['path_id'])
            assert key not in bank
            bank[key] = row
    targets = []
    for row in selected['remaining']:
        path = row['path']
        if path.endswith('.asset') and (ROOT / path).exists() and b'\nTexture2D:' in (ROOT / path).open('rb').read(600):
            targets.append(row)
    targets.sort(key=lambda r: (not any(h['manifest'] == '884_156692' for h in r['historical']), r['path']))
    history, bundles, verified, outputs, pending = {}, {}, {}, [], []
    with CurrentNativeApk(cache, source.version) as apk:

        def original(origin, current):
            bundle = origin['bundle']
            if bundle.startswith('assets/bin/Data/'):
                record = source_inputs[current['source']['input']]
                assert record['format'] == 'builtin' and record['source']['apk_entry'] == bundle
                assert sha(apk.archive.read(bundle)) == record['raw_sha256']
                prepared = read((cache / record['output']).relative_to(ROOT).as_posix())
                assert sha(prepared) == record['decoded_sha256']
                apk.load_builtin(bundle)
                return next(o for o in apk.env.objects if o.assets_file.name.lower() == current['source']['cab'].lower()
                    and str(o.path_id) == str(origin['path_id']))
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            return bundles[bundle][str(origin['path_id'])]

        for target in targets:
            path = target['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent texture or metadata edit'))
                continue
            before, meta = read(path), read(path + '.meta')
            assert sha(before) == target['sha256'], ('Refresh texture selection', path)
            roots = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)\r?$', before)
            assert len(roots) == 1 and roots[0][0] == b'28'
            name_match = re.search(rb'(?m)^  m_Name: (.*?)\r?$', before)
            name = str(yaml.safe_load(name_match[1].decode()))
            if path != EMPTY_FONT_ATLAS and re.search(r'SDF|FZY|MPLUS|GenJyuu|Font', name, re.I):
                pending.append(dict(path=path, reason='Derived font atlas belongs to its existing font closure'))
                continue
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            previous_pixels_sha256 = sha(pixel_buffer(before))
            aliases = {Path(path).name}
            alias_evidence = []
            for index, pair in enumerate(shared['textures']):
                canonical, duplicate = pair['canonical'], pair['source']
                if canonical['path'] != path:
                    continue
                assert canonical['sha256'] == duplicate['sha256'] == sha(before)
                assert canonical['guid'] == guid and canonical['meta_sha256'] == sha(meta)
                aliases.add(Path(duplicate['path']).name)
                alias_evidence.append('/textures/' + str(index))
            candidates = []
            font_owner = None
            for old in target['historical']:
                receipt_path = old['receipt']
                if receipt_path in dirty:
                    continue
                if receipt_path not in history:
                    document = json.loads(read(receipt_path))
                    history[receipt_path] = document, list(native_records(document))
                document, native = history[receipt_path]
                installed = [r for r in records(document) if r[0] == path
                    and r[1] in {sha(before), sha(before.replace(b'\r\n', b'\n'))}]
                if not installed:
                    continue
                if path == EMPTY_FONT_ATLAS:
                    from current_component_schemas import CurrentSchemas
                    from UnityPy.classes.PPtr import PPtr
                    from refresh_current_weapon_meshes import documents as unity_documents
                    for helper in ('scripts/current_component_schemas.py', 'scripts/refresh_current_weapon_meshes.py', 'scripts/official_apk.py'):
                        read(helper)
                    font_path = str(Path(path).with_name('MPLUSRounded1c-Medium SDF.asset')).replace('\\', '/')
                    font_fields = unity_documents(read(font_path))[11400000]['MonoBehaviour']
                    font_meta = read(font_path + '.meta')
                    local_atlas, = font_fields['m_AtlasTextures']
                    assert local_atlas['guid'] == guid and int(local_atlas['fileID']) == int(roots[0][1])
                    native_font = apk.asset('textmesh_pro_assets_fonts_&_materials', '/MPLUSRounded1c-Medium SDF.asset')
                    fields = CurrentSchemas().read(native_font)
                    assert fields['m_Name'] == font_fields['m_Name']
                    native_pointer, = fields['m_AtlasTextures']
                    native_atlas = PPtr(**native_pointer, assetsfile=native_font.assets_file).deref()
                    texture = native_atlas.read(check_read=True)
                    assert texture.m_Name == name and texture.m_Width == texture.m_Height == 0
                    assert texture.m_TextureFormat == 1 and texture.m_IsReadable and texture.image_data == b''
                    assert texture.m_StreamData.size == 0 and not texture.m_StreamData.path
                    assert not pixel_buffer(before)
                    font_owner = dict(path=font_path, sha256=sha(read(font_path)), meta_sha256=sha(font_meta),
                        source=apk.provenance(native_font), object_sha256=sha(native_font.get_raw_data()),
                        atlas_pointer=native_pointer, installed_atlas_pointer=local_atlas,
                        operation='Bind the existing empty dynamic atlas through its current native font owner and installed font GUID; no historical object identity is inferred.')
                    candidates.append(dict(record=dict(source=apk.provenance(native_atlas)), sha256=None,
                        pointer=None, receipt=receipt_path, installed_output_pointers=[r[3] for r in installed]))
                    break
                matches = [r for r in native if r['record'].get('guid') == guid]
                matches = matches or [r for r in native if any(Path(p).name in aliases for p in r['paths'])]
                # Some early atlas receipts identify the decoded full pixel
                # buffer rather than recording a converted output filename.
                # The same receipt must still authenticate this installed file.
                matches = matches or [r for r in native if r['record'].get('rgba_sha256', r['record'].get('pixel_sha256')) == previous_pixels_sha256]
                if not matches and receipt_path == 'assets/reference/battle-rules/summon-models-source-manifest.json':
                    # The summon exporter names auxiliary material textures
                    # using the native name and original object SHA256 prefix.
                    # This projection is specific to that recorded exporter;
                    # do not interpret arbitrary texture filenames this way.
                    read('scripts/prepare_battle_summon_models.py')
                    for index, origin in enumerate(document['inputs']):
                        digest = origin['object_sha256']
                        if Path(path).name == name + '-' + digest[:12] + '.asset':
                            matches.append(dict(record=dict(source=origin), pointer='/inputs/' + str(index),
                                paths=[path], sha256=digest))
                for row in matches:
                    candidates.append(dict(row, receipt=receipt_path, installed_output_pointers=[r[3] for r in installed]))
            unique = {(r['record']['source']['bundle'], str(r['record']['source']['path_id'])): r for r in candidates}
            if len(unique) != 1:
                pending.append(dict(path=path, reason='Recover unique historical native texture projection', candidate_count=len(unique)))
                continue
            key, candidate = next(iter(unique.items()))
            try:
                current = bank[key]
                obj = original(candidate['record']['source'], current)
                assert obj.type.name == 'Texture2D'
                assert obj.assets_file.name.lower() == current['source']['cab'].lower()
                assert sha(obj.get_raw_data()) == current['source']['object_sha256']
                texture = obj.read(check_read=True)
                native_name = texture.m_Name
                assert native_name == current['source']['name']
                assert name == native_name or atlas_family(name) is not None and atlas_family(name) == atlas_family(native_name), 'Recover changed native texture family'
                output, = [r for r in current['outputs'] if r['path'].endswith('.asset')]
                cache_name = (converted / output['path']).relative_to(ROOT).as_posix()
                payload = read(cache_name)
                assert sha(payload) == output['sha256']
                if key not in verified:
                    verified[key] = check_mips(texture, current, payload)
                payload, count = re.subn(rb'(?m)^(--- !u!28 &)-?\d+', lambda m: m[1] + roots[0][1], payload)
                assert count == 1
                # Keep the existing generated atlas loading alias. The source
                # name and complete current pixels/settings remain recorded.
                if name != native_name:
                    payload, count = re.subn(rb'(?m)^  m_Name: .*$', lambda _: b'  m_Name: ' + name_match[1], payload)
                    assert count == 1
                payload = retain_version_layout(before, retain_editor_defaults(before, payload))
                if serialization_format(before) != serialization_format(payload) or mip_layout(before) != mip_layout(payload):
                    pending.append(dict(path=path, reason='Changed texture serialization format requires validation', source=apk.provenance(obj)))
                    continue
                if b'\r\n' in before:
                    payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                assert sha(pixel_buffer(payload)) == current['pixels_sha256']
                staged = work / 'staged' / path
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(payload)
                outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                    source=apk.provenance(obj), object_sha256=current['source']['object_sha256'],
                    historical_receipt=candidate['receipt'], historical_object_pointer=candidate['pointer'],
                    historical_installed_output_pointers=candidate['installed_output_pointers'],
                    historical_object_sha256=candidate['sha256'], native_name=native_name, installed_loading_alias=name,
                    previous_pixels_sha256=previous_pixels_sha256,
                    historical_shared_texture_pointers=alias_evidence,
                    source_proofs=dict(font_owner=font_owner) if font_owner is not None else {},
                    encoded_sha256=verified[key], pixels_sha256=current['pixels_sha256'], mips=current['mips'],
                    cached_output=dict(path=cache_name, sha256=output['sha256']), format_change=False,
                    local_file_id=int(roots[0][1]), native_format=current['native_format'], mip_layout=mip_layout(payload)))
                inputs.pop(path)
                print('Staged current native texture:', path, flush=True)
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(path=path, reason=str(error)))
                print('Pending native texture:', path, str(error), flush=True)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/replace_current_texture_assets.py',
                 'scripts/replace_current_native_images.py', 'scripts/inventory_resource_source_versions.py',
                 'scripts/refresh_current_home_tip_source_objects.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert sha(Path(__file__).read_bytes()) == generator_sha256, 'Texture generator changed during staging'
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        receipt=receipt,
        historical=dict(pending_receipt=pending_basis),
        selection_sha256=sha(selected_raw), outputs=outputs, pending=pending,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=generator_sha256),
        operation='Replace only installed historical native Texture2D files. Require an authenticated historical output and a unique recorded bundle/Path ID, identified by GUID, recorded output filename or complete historical decoded pixel SHA256; keep that exact current bundle/object and verify its complete native bytes, encoded mip blocks and complete cached Windows mip/pixel payload. Generated atlas packing-name changes retain the existing loading alias while recording the actual current official name. Preserve installed local IDs, GUID/importer bytes, known zero editor defaults and serialization layout/texture format. Reuse existing current conversions only; no unused conversion or same-format runtime validation. Derived font atlases and unresolved/changed formats remain pending.')
    (work / 'remaining-native-texture-plan.json').write_bytes(encode(result))
    print('Current native textures:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'remaining-native-texture-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    receipt = proof['receipt']
    assert receipt.startswith('assets/reference/current-') and receipt.endswith('-source-manifest.json')
    assert not (ROOT / receipt).exists() and proof['outputs']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
    basis = proof['historical']['pending_receipt']
    parent = None
    if basis is not None:
        assert basis['path'] == RECEIPT and RECEIPT not in dirty
        assert sha((ROOT / RECEIPT).read_bytes()) == basis['sha256']
        parent = json.loads((ROOT / RECEIPT).read_bytes())
        assert {r['path'] for r in parent['pending']} == {r['path'] for r in proof['outputs'] + proof['pending']}
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    receipt_raw = encode(proof)
    (ROOT / receipt).write_bytes(receipt_raw)
    if parent is not None:
        replaced = {r['path'] for r in proof['outputs']}
        parent.setdefault('historical_updated_texture_inputs', {}).update({
            path: parent['inputs'].pop(path) for path in sorted(replaced) if path in parent['inputs']})
        parent['pending'] = proof['pending']
        parent['inputs'][receipt] = sha(receipt_raw)
        parent['additional_texture_source'] = dict(path=receipt, sha256=sha(receipt_raw))
        (ROOT / RECEIPT).write_bytes(encode(parent))
    print('Installed current native textures:', len(proof['outputs']), flush=True)


def repair_font_owner_evidence(work):
    """Keep the font used to locate an atlas outside the completed output set."""
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    receipt = 'assets/reference/current-empty-font-atlas-source-manifest.json'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert receipt not in dirty and RECEIPT not in dirty
    before = (ROOT / receipt).read_bytes()
    proof = json.loads(before)
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    output, = proof['outputs']
    assert output['path'] == EMPTY_FONT_ATLAS and output['font_owner']
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    assert sha(subprocess.check_output(['git', 'show', revision + ':' + receipt], cwd=ROOT)) == sha(before)
    owner = output.pop('font_owner')
    output['source_proofs'] = dict(font_owner=owner)
    assert {r[0] for r in records(proof)} == {EMPTY_FONT_ATLAS}
    proof['historical']['font_owner_record_basis'] = dict(path=receipt, sha256=sha(before), commit=revision)
    proof['source_record_maintenance'] = dict(generator=Path(__file__).relative_to(ROOT).as_posix(),
        generator_sha256=sha(Path(__file__).read_bytes()),
        operation='Move atlas-locating font evidence into source_proofs without changing installed assets or claiming the whole font has been migrated.')
    parent_raw = (ROOT / RECEIPT).read_bytes()
    parent = json.loads(parent_raw)
    assert parent['inputs'][receipt] == sha(before)
    assert parent['additional_texture_source'] == dict(path=receipt, sha256=sha(before))
    after = encode(proof)
    parent['inputs'][receipt] = sha(after)
    parent['additional_texture_source']['sha256'] = sha(after)
    assert (ROOT / receipt).read_bytes() == before and (ROOT / RECEIPT).read_bytes() == parent_raw
    (ROOT / receipt).write_bytes(after)
    (ROOT / RECEIPT).write_bytes(encode(parent))
    print('Repaired atlas owner evidence; completed resources:', len(list(records(proof))), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--repair-font-owner-evidence', action='store_true')
    parser.add_argument('--receipt', default=RECEIPT)
    args = parser.parse_args()
    if args.repair_font_owner_evidence:
        repair_font_owner_evidence(args.work.resolve())
    elif args.install:
        install(args.work.resolve())
    else:
        stage(args.work.resolve(), args.selection.resolve(), args.receipt)
