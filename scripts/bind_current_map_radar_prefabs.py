"""Bind installed radar prefabs and their two uncovered dependencies to equal current sources."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_weapon_meshes import same_native_fields

RECEIPT = 'assets/reference/official-map/current-map-radar-prefabs-source-manifest.json'
FAST = 'assets/reference/official-map/mainline-fast-kill-tip-source-manifest.json'
COST = 'assets/reference/official-map/map14-native-radar-tips-source-manifest.json'
FONT = 'assets/reference/official-map/map13-native-text-font-source-manifest.json'
GRAPH = 'unity/Assets/Official/World/Map/14/Source/native-entity-object-graph.json'
FAST_PREFIX = 'unity/Assets/Official/World/Mainline/FastKillTip/'
COST_PREFIX = 'unity/Assets/Official/World/Map/14/NativeRadarTips/'
BUNDLE = 'defaultpackage_assets_prefabs_map_common_entityui.bundle'


def references(value, owner, field=''):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            if value['m_PathID']:
                cab = owner.assets_file.externals[value['m_FileID'] - 1].path.rsplit('/', 1)[-1] if value['m_FileID'] else owner.assets_file.name
                yield field, cab.lower(), str(value['m_PathID'])
        else:
            for key, child in value.items():
                yield from references(child, owner, field + '.' + key)
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from references(child, owner, field + '[' + str(i) + ']')


def bind(work, selection_work):
    assert work.parent == selection_work.parent == ROOT / 'output/validation'
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    fast, cost, font = [json.loads(read(name)) for name in (FAST, COST, FONT)]
    linked_fast = json.loads(read('assets/reference/official-map/current-mainline-fast-kill-tip-source-manifest.json'))
    assert linked_fast['manifest'] == source.version and linked_fast['apk_sha256'] == source.apk_sha256
    graph_raw = read(GRAPH)
    assert cost['source_graph']['sha256'] in {sha(graph_raw), sha(graph_raw.replace(b'\r\n', b'\n'))}
    historical_graph = {(r['cab'].lower(), r['path_id']): r for r in json.loads(graph_raw)['objects']}
    selection = json.loads((selection_work / 'resource-source-selection.json').read_bytes())
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    owners, dependencies, outputs = {}, {}, []
    targets = {FAST_PREFIX + 'StageFastKillTip.prefab', FAST_PREFIX + 'StageCombinate.prefab',
               COST_PREFIX + 'Prefabs/StageCostTip.prefab', COST_PREFIX + 'Font/FZY4K-Dynamic.asset',
               COST_PREFIX + 'Animation/UI/MapRadarTipFade/StageCostTipFadeOut.anim'}

    def dependency(ref):
        if ref['guid'].startswith('00000000'):
            return
        paths = lookup.get(ref['guid'], [])
        if not paths:
            # Package-owned TMP scripts retain their original importer identities.
            assert ref['fileID'] == 11500000
            return
        name, = paths
        raw, meta = read(name), read(name + '.meta')
        if name in targets or name.endswith('.cs'):
            return
        for row in covered.get(name, []):
            if row['manifest'] != source.version or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in owners:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                owners[owner] = set(records(json.loads(proof_raw)))
            assert (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in owners[owner]
            if row.get('meta_sha256'):
                assert sha(meta) == row['meta_sha256']
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=row)
            return
        raise AssertionError(('No complete current dependency proof', name))

    def output(path, history, **proof):
        raw, meta = read(path), read(path + '.meta')
        assert any(name == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                   for name, digest, _, _, _ in records(history))
        parsed = documents(raw.decode('utf-8-sig'))
        def visit(value):
            if isinstance(value, dict):
                if set(value) == {'fileID', 'guid', 'type'}:
                    dependency(value)
                else:
                    for child in value.values(): visit(child)
            elif isinstance(value, list):
                for child in value: visit(child)
        visit(parsed)
        outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta), **proof))

    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    original = next(row for row in fast['inputs'] if row['bundle'] == BUNDLE)
    bundle = (work / (original['bundle_hash'] + '.bundle')).read_bytes()
    assert sha(bundle) == original['bundle_sha256'] and len(bundle) == original['bundle_size']
    assert hashlib.md5(bundle).hexdigest() == original['bundle_hash']
    old = UnityPy.load(Apk.decode(bundle))
    small = work / 'fast-kill-raw-only'
    small.mkdir(exist_ok=True)
    old.path = str(small)
    old_objects = {str(o.path_id): o for o in old.objects}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        sprite_bindings = []
        for row in linked_fast['objects']:
            if row['type'] != 'Sprite':
                continue
            obj, = [obj for obj in apk.objects(row['current']['bundle']) if str(obj.path_id) == row['current']['path_id']]
            assert row['identical'] and row['sha256'] == sha(obj.get_raw_data())
            assert row['current'] == apk.provenance(obj)
            sprite_bindings.append(dict(source=apk.provenance(obj), object_sha256=row['sha256']))
        assert sprite_bindings
        current = {str(o.path_id): o for o in apk.objects(BUNDLE)}
        for name in ('StageFastKillTip', 'StageCombinate', 'StageCostTip'):
            root = apk.asset(BUNDLE, '/' + name + '.prefab')
            current_graph = graph(root)
            native = []
            if name != 'StageCostTip':
                previous_root = old_objects[str(root.path_id)]
                assert graph(previous_root).keys() == current_graph.keys()
            for pid in current_graph:
                obj = current[pid]
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                if name == 'StageCostTip':
                    before = historical_graph[(obj.assets_file.name.lower(), pid)]
                    assert before['type'] == obj.type.name and before['payload_sha256'] == sha(obj.get_raw_data())
                    refs = sorted((r['field'], r['cab'].lower(), r['path_id']) for r in before['references'])
                    assert sorted(references(fields, obj)) == refs
                else:
                    old_obj = old_objects[pid]
                    saved, = [r for r in fast['inputs'] if r['bundle'] == BUNDLE and r['path_id'] == pid]
                    assert sha(old_obj.get_raw_data()) == saved['payload_sha256'] == sha(obj.get_raw_data())
                    old_fields = schemas.read(SimpleNamespace(assets_file=old_obj.assets_file, read=obj.read, read_typetree=old_obj.read_typetree)) if obj.type.name == 'MonoBehaviour' else old_obj.read_typetree(check_read=True)
                    assert exact_numbers(canonical(old_fields, [r.path for r in old_obj.assets_file.externals])) == exact_numbers(canonical(fields, [r.path for r in obj.assets_file.externals]))
                    refs = sorted(references(fields, obj))
                native.append(dict(path_id=pid, type=obj.type.name, sha256=sha(obj.get_raw_data()), references=refs))
            target = (COST_PREFIX + 'Prefabs/' if name == 'StageCostTip' else FAST_PREFIX) + name + '.prefab'
            installed = documents(read(target).decode('utf-8-sig'))
            # The local sprite loader is an existing explicit adapter, separate from the native graph.
            assert len(installed) == len(current_graph) + (1 if name in {'StageFastKillTip', 'StageCostTip'} else 0)
            output(target, cost if name == 'StageCostTip' else fast, source=apk.provenance(root), native_objects=native)

        font_input = font['inputs'][0]
        native_font, = [obj for obj in apk.objects(font_input['source']['bundle']) if str(obj.path_id) == font_input['source']['path_id']]
        assert sha(native_font.get_raw_data()) == font_input['object_sha256']
        font_fields = schemas.read(native_font)
        assert font_fields['m_Name'] == 'FZY4K SDF - dynamic'
        # The historical font generator verifies all font fields; the current native
        # font object is byte-identical. Its local TTF binding and private cache remain.
        local_font = documents(read(COST_PREFIX + 'Font/FZY4K-Dynamic.asset').decode('utf-8-sig'))[11400000]['MonoBehaviour']
        assert local_font['m_Name'] == font_fields['m_Name'] and local_font['m_Version'] == font_fields['m_Version']
        for field in ('m_GlyphTable', 'm_CharacterTable'):
            # Numeric YAML floats are compared by their native float32 bits.
            same_native_fields(font_fields[field], local_font[field], (field,))
        config_obj = apk.asset('textmesh_pro_rawfonts_fontassetfontconfig', '/FontAssetFontConfig.json')
        configuration = json.loads(config_obj.read().m_Script)['FontAssetInfoDict'][font_fields['m_Name']]
        ttf_path, = lookup[local_font['m_SourceFontFile']['guid']]
        ttf = read(ttf_path)
        assert len(ttf) == configuration['Length'] and hashlib.md5(ttf).hexdigest() == configuration['Hash']
        assert local_font['m_SourceFontFileGUID'] == local_font['m_SourceFontFile']['guid']
        output(COST_PREFIX + 'Font/FZY4K-Dynamic.asset', cost, source=apk.provenance(native_font),
            object_sha256=sha(native_font.get_raw_data()), historical_native=font_input,
            selected_ttf=dict(path=ttf_path, sha256=sha(ttf), configuration=configuration),
            config_source=apk.provenance(config_obj), config_sha256=sha(config_obj.get_raw_data()))

        clip_record, = [r for r in historical_graph.values() if r.get('name') == 'StageCostTipFadeOut' and r['type'] == 'AnimationClip']
        clip, = [obj for obj in apk.objects(clip_record['input']) if str(obj.path_id) == clip_record['path_id']]
        assert sha(clip.get_raw_data()) == clip_record['payload_sha256']
        clip.read_typetree(check_read=True)
        output(COST_PREFIX + 'Animation/UI/MapRadarTipFade/StageCostTipFadeOut.anim', cost,
            source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data()), historical_native=clip_record)
    for path in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/refresh_current_weapon_meshes.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), dynamic_sprite_bindings=sprite_bindings, format_changed=False,
        operation='Bind only existing fast-kill, combined and cost radar prefabs, plus the already referenced private font and fade-out clip. All native graph payloads and used canonical references match their historical sources. The complete native font and clip payloads are unchanged; the selected local TTF matches current font metadata. Preserve existing projections, adapters, dynamic font instance, GUIDs and import formats. Same content and format: no runtime validation or unused conversion.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound five existing radar resources to equal current sources.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection_work.resolve())
