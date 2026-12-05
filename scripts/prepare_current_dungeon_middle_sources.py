"""Stage the installed dungeon middle-NPC source carriers and their direct dependencies."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr
from bind_current_materials import pointers
from convert_official_skeletons import reader_type, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, script_id
from prepare_partner_card_native import Dumper
from refresh_current_home_tip_source_objects import sha, encode
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format
from stage_current_npc_skeleton_data import schema_inputs

BASE = 'unity/Assets/Official/Dungeons/884_156692/AppearanceAssets/Npc/npc_middle_model/'
RECEIPT = 'assets/reference/dungeon-ui/current-middle-source-carriers-source-manifest.json'
PLAN = 'middle-source-plan.json'
SELECTION = 'output/validation/current-priority-884-41b052df3487433a86571b3705753c32/inventory/resource-source-selection.json'
EDITOR = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
          'm_EditorHideFlags', 'm_EditorClassIdentifier', 'serializedVersion'}


def guid(raw):
    return re.search(rb'(?m)^guid: ([0-9a-f]{32})', raw)[1].decode()


def yaml_asset(kind, file_id, fields, crlf=False):
    raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!' +
           str({'MonoBehaviour': 114, 'Material': 21}[kind]) + ' &' + str(file_id) + '\n' +
           yaml.dump({kind: fields}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
    return raw.replace(b'\n', b'\r\n') if crlf else raw


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (work / PLAN).exists() and not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, payloads, metadata_payloads, provenance = {}, {}, {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent middle-NPC input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def queue(path, raw, *, meta=None, **details):
        previous = read(path) if (ROOT / path).exists() else None
        meta = read(path + '.meta') if meta is None else meta
        if previous is None:
            assert not (ROOT / (path + '.meta')).exists()
        row = dict(path=path, previous_sha256=sha(previous) if previous is not None else None,
                   sha256=sha(raw), meta_sha256=sha(meta), guid=guid(meta), **details)
        if path in outputs:
            assert outputs[path] == row
            return
        outputs[path], payloads[path], metadata_payloads[path] = row, raw, meta
        inputs.pop(path, None)

    selection = json.loads(read(SELECTION))
    assert selection['manifest'] == source.version
    covered = {r['path']: r for r in selection['covered']}
    material_receipts = {p['receipt'] for r in covered.values() if r['path'].endswith('.mat') for p in r['proofs']}
    material_receipts.add('assets/reference/current-partner-detail-required-dependencies-source-manifest.json')
    material_bindings = {}
    receipt_outputs = {}

    def collect(node, receipt, location='', parent=None):
        if isinstance(node, dict):
            if isinstance(node.get('path'), str) and node['path'].endswith('.mat'):
                parent = node if node.get('sha256') else receipt_outputs.get(node['path'])
            native = node.get('source', {})
            digest = node.get('object_sha256', node.get('original_sha256'))
            if parent and isinstance(native, dict) and native.get('bundle') and native.get('path_id') and digest:
                path = parent['path']
                if path.startswith('unity/Assets/') and (ROOT / path).is_file():
                    material_bindings.setdefault((native['bundle'], str(native['path_id'])), []).append(
                        dict(path=path, sha256=parent['sha256'], meta_sha256=parent.get('meta_sha256'),
                             object_sha256=digest, receipt=receipt, pointer=location, source=native))
            for key, child in node.items():
                if key not in ('inputs', 'source', 'source_proofs', 'historical', 'validation', 'schemas'):
                    collect(child, receipt, location + '/' + str(key).replace('~', '~0').replace('/', '~1'), parent)
        elif isinstance(node, list):
            for index, child in enumerate(node):
                collect(child, receipt, location + '/' + str(index), parent)

    for name in sorted(material_receipts):
        receipt = json.loads(read(name))
        assert receipt['manifest'] == source.version
        receipt_outputs = {row['path']: row for row in receipt.get('outputs', [])
                           if isinstance(row, dict) and isinstance(row.get('path'), str) and row.get('sha256')}
        collect(receipt, name)
    schemas = CurrentSchemas()
    for item in schema_inputs(source):
        assert sha(read(item['path'])) == item['sha256']
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in sorted(managed.glob('*.dll')):
        read(path.relative_to(ROOT).as_posix())
    baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        bundle = 'defaultpackage_assets_appearanceassets_npc_npc_middle_model.bundle'
        objects = {str(o.path_id): o for o in apk.objects(bundle)}
        atlas = objects['4870982875757903406']
        skeleton = objects['5517491646269376500']
        split = objects['8859905527773330599']
        native_fields = {identity(o): schemas.read(o) for o in (atlas, skeleton, split)}
        fields_atlas = native_fields[identity(atlas)]
        fields_skeleton = native_fields[identity(skeleton)]
        refs, old_documents = {}, {}

        def native_record(obj):
            return dict(source=apk.provenance(obj), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()))

        def pptr(value, owner):
            return PPtr(**value, assetsfile=owner.assets_file).deref()

        def learn(value, old, owner, field=()):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return
                    obj = pptr(value, owner)
                    if isinstance(old, dict) and old.get('fileID'):
                        if field == ('m_Script',):
                            assert old['fileID'] == script_id(obj.read())
                        key = identity(obj)
                        assert key not in refs or refs[key] == old
                        refs[key] = deepcopy(old)
                        provenance.append(dict(native_record(obj), field='/'.join(field), pointer=old))
                    return
                for key, child in value.items():
                    if isinstance(old, dict) and key in old:
                        learn(child, old[key], owner, field + (key,))
            elif isinstance(value, list) and isinstance(old, list) and len(value) == len(old):
                for index, (child, previous) in enumerate(zip(value, old)):
                    learn(child, previous, owner, field + (str(index),))

        for obj in (atlas, skeleton, split):
            name = native_fields[identity(obj)]['m_Name']
            path = BASE + name + '.asset'
            before, meta = read(path), read(path + '.meta')
            docs = documents(before.decode('utf-8-sig').replace('\r\n', '\n'))
            assert list(docs) == [11400000]
            old_documents[identity(obj)] = (path, before, docs[11400000]['MonoBehaviour'], meta)
            refs[identity(obj)] = dict(fileID=11400000, guid=guid(meta), type=2)
            learn(native_fields[identity(obj)], docs[11400000]['MonoBehaviour'], obj)
        material_objects = [pptr(p, atlas) for p in fields_atlas['materials']]
        old_material_guids = {p['guid'] for p in old_documents[identity(atlas)][2]['materials']}
        available, missing, material_guids = [], [], {}
        for obj in material_objects:
            native = apk.provenance(obj)
            choices = []
            for candidate in material_bindings.get((native['bundle'], str(obj.path_id)), []):
                if candidate['path'] in dirty or candidate['path'] + '.meta' in dirty:
                    continue
                if candidate['object_sha256'] != sha(obj.get_raw_data()):
                    continue
                raw, meta = read(candidate['path']), read(candidate['path'] + '.meta')
                if sha(raw) != candidate['sha256'] or candidate['meta_sha256'] and sha(meta) != candidate['meta_sha256']:
                    continue
                material_guids[guid(meta)] = identity(obj)
                choices.append((guid(meta) not in old_material_guids, candidate['path'], candidate, guid(meta)))
            if choices:
                _, path, proof, key = min(choices, key=lambda item: item[:2])
                refs[identity(obj)] = dict(fileID=2100000, guid=key, type=2)
                available.append(dict(obj=obj, path=path, proof=proof))
            else:
                missing.append(obj)
        assert not missing and len(available) == len(material_objects) == 183

        def project(value, previous, owner, field=()):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    obj = pptr(value, owner)
                    assert identity(obj) in refs, ('Unbound middle-NPC reference', field, native_record(obj))
                    return deepcopy(refs[identity(obj)])
                result = {key: project(child, previous.get(key) if isinstance(previous, dict) else None, owner, field + (key,))
                          for key, child in value.items()}
                if isinstance(previous, dict):
                    for key in previous:
                        if key not in value:
                            assert key in EDITOR, ('Additional serialized field needs review', field, key)
                            result[key] = deepcopy(previous[key])
                return result
            if isinstance(value, (bytes, bytearray)):
                return bytes(value).hex()
            if isinstance(value, list):
                if not isinstance(previous, list) and isinstance(previous, (str, int)):
                    assert all(isinstance(v, int) and 0 <= v <= 255 for v in value)
                    return bytes(value).hex()
                sample = previous[0] if isinstance(previous, list) and previous else None
                return [project(child, sample, owner, field + ('[]',)) for child in value]
            return int(value) if isinstance(value, bool) else value

        raw_texts = {}
        for owner, field, filename in ((atlas, 'atlasFile', 'npc_middle_model.atlas.txt'),
                                       (skeleton, 'skeletonJSON', 'npc_middle_model.skel.bytes')):
            obj = pptr(native_fields[identity(owner)][field], owner)
            raw = obj.read().m_Script
            if isinstance(raw, str):
                raw = raw.encode('utf-8', 'surrogateescape')
            raw = bytes(raw)
            before = read(BASE + filename)
            assert guid(read(BASE + filename + '.meta')) == refs[identity(obj)]['guid']
            if field == 'atlasFile':
                def atlas_keys(data):
                    return {line.split(':', 1)[0].strip() for line in data.decode().splitlines() if ':' in line}
                assert atlas_keys(before) == atlas_keys(raw), 'Atlas text format changed'
            else:
                # Spine 4.2 stores the eight-byte content hash before its version string.
                size = raw[8] - 1
                assert raw[9:9 + size] == before[9:9 + before[8] - 1] == b'4.2.28'
            queue(BASE + filename, raw, **native_record(obj), format_change=False,
                  historical=dict(git_commit=baseline, sha256=sha(before)))
            raw_texts[field] = raw
        reader_class, _ = reader_type()
        reader = reader_class()
        decoded = reader.convert(raw_texts['skeletonJSON'])
        assert reader.inp.index == len(raw_texts['skeletonJSON'])
        assert reader.inp.strings == native_fields[identity(split)]['StringArray']
        decoded_info = dict(version=decoded['skeleton']['spine'], strings=len(reader.inp.strings),
                            bones=len(decoded['bones']), skins=len(decoded.get('skins', [])),
                            declared_animations=len(native_fields[identity(split)]['ListAnimationContent']),
                            decoder_wheel_sha256=WHEEL_SHA256)

        for obj in (atlas, skeleton, split):
            path, before, previous, _ = old_documents[identity(obj)]
            projected = project(native_fields[identity(obj)], previous, obj)
            raw = yaml_asset('MonoBehaviour', 11400000, projected, b'\r\n' in before)
            assert serialization_format(before) == serialization_format(raw), ('Source asset layout changed', path)
            parsed = documents(raw.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            same_native_fields(projected, parsed)
            queue(path, raw, **native_record(obj), format_change=False,
                  historical=dict(git_commit=baseline, sha256=sha(before)))
        atlas_pointer = refs[identity(atlas)]
        # These existing runtime wrappers carry the same ordered native atlas materials.
        wrappers = [
            'unity/Assets/Official/DailyChallenges/UI/Rank/ActorData/aa12e5a7679c3fdc.asset',
            'unity/Assets/Official/DailyChallenges/UI/Activity/ActorData/aa12e5a7679c3fdc.asset',
            'unity/Assets/Official/Partners/UI/DetailActors/ActorData/aa12e5a7679c3fdc.asset',
        ]
        existing_wrappers = []
        for path in wrappers:
            before, meta = read(path), read(path + '.meta')
            data = documents(before.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            assert data['sourceGuid'] == atlas_pointer['guid']
            assert len(data['materials']) in (168, 183)
            own_materials = {}
            for ptr in data['materials']:
                key = material_guids[ptr['guid']]
                assert key not in own_materials
                own_materials[key] = ptr
            current_materials = [deepcopy(own_materials.get(identity(obj), refs[identity(obj)])) for obj in material_objects]
            if data['materials'] == current_materials:
                existing_wrappers.append(dict(path=path, sha256=sha(before), meta_sha256=sha(meta), native_atlas=native_record(atlas)))
                continue
            data['materials'] = current_materials
            raw = yaml_asset('MonoBehaviour', 11400000, data, b'\r\n' in before)
            assert serialization_format(before) == serialization_format(raw)
            queue(path, raw, meta=meta, **native_record(atlas), format_change=False,
                  operation='Preserve the installed wrapper and original atlas identity; update its complete ordered current native Material list')
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        reused = [dict(row['proof'], source=apk.provenance(row['obj'])) for row in available]
    for path in ('official-source.json', 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/prepare_partner_card_native.py',
                 'scripts/convert_official_skeletons.py',
                 'scripts/refresh_current_weapon_meshes.py', 'scripts/replace_current_native_images.py'):
        read(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    for path, raw in payloads.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        target.with_name(target.name + '.meta').write_bytes(metadata_payloads[path])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 outputs=list(outputs.values()), source_proofs=dict(reused_materials=reused, learned_references=provenance, existing_wrappers=existing_wrappers),
                 schemas=schemas.records, decoded_skeleton=decoded_info, validation_required=False,
                 operation='Replace only existing middle-NPC skeleton/atlas/lazy-animation source carriers and their existing runtime atlas wrappers. Keep paths, GUIDs, scripts and serialized formats; reuse all 183 already installed current Materials, including the fifteen existing partner-module dependencies. Preserve each wrapper\'s existing Material instances and its complete current native ordering. Preserve complete current lazy animation declarations without converting additional unused lazy-animation payloads. No new Material or texture conversion or installation; same-format direct replacement without runtime validation.')
    (work / PLAN).write_bytes(encode(proof))
    print('Staged current middle-NPC carriers and dependencies:', len(outputs), decoded_info, flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / PLAN).read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['validation_required'] is False
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        assert row['format_change'] is False and row['previous_sha256'] is not None
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
        assert sha((work / 'staged' / (path + '.meta')).read_bytes()) == row['meta_sha256']
    for row in proof['outputs']:
        if row['sha256'] != row['previous_sha256']:
            target = ROOT / row['path']
            temporary = target.with_name(target.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / row['path']).read_bytes())
            temporary.replace(target)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current same-format middle-NPC source assets:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.work.resolve())
