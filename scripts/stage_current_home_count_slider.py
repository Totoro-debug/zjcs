"""Stage the existing quantity slider's two current serialized format keys."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents

TARGETS = ('unity/Assets/Official/Home/UI/CountControls/HomeCountSlider.prefab',)
RECEIPT = 'assets/reference/current-home-count-slider-source-manifest.json'
FIELDS = {'mCountFormatKey', 'mZeroCountFormatKey'}


def stage(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    target, = TARGETS
    raw, meta = read(target), read(target + '.meta')
    history_name = 'assets/reference/home-count-controls-native-source-manifest.json'
    history = json.loads(read(history_name))
    assert history['manifest'] == '884_156692'
    assert any(path == target and digest == sha(raw) and version == '884_156692'
               for path, digest, version, _, _ in records(history))
    root = history['template_selection']['HomeCountSlider']['source_root']
    cab, pid = root.split(':')
    owners = [row for row in history['native_recovery']['prefabs'] if row['originalRoot'].split(':')[0].lower() == cab.lower()]
    assert owners and all(row['originalSource'] == owners[0]['originalSource'] for row in owners)
    origin = owners[0]['originalSource']
    bundle = work / (origin['bundle_hash'] + '.bundle')
    old_raw = bundle.read_bytes()
    assert hashlib.md5(old_raw).hexdigest() == origin['bundle_hash']
    assert sha(old_raw) == origin.get('raw_sha256', origin.get('bundle_sha256'))
    assert len(old_raw) == origin.get('raw_size', origin.get('bundle_size'))
    old = UnityPy.load(Apk.decode(old_raw))
    old.path = str(work)
    previous, = [obj for obj in old.objects if obj.assets_file.name.lower() == cab.lower() and str(obj.path_id) == pid]
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    original_code = source.prepared_path / 'official-code/client-source/SetCountSlider.cs'
    inputs.update(source.verify_code_files([original_code]))
    read(original_code.relative_to(ROOT).as_posix())
    runtime = history['script_bindings']['SetCountSlider']
    current_port = json.loads(read('assets/reference/dungeon-ui/current-purchase-source-manifest.json'))
    assert current_port['manifest'] == source.version and current_port['apk_sha256'] == source.apk_sha256
    reused = current_port['runtime_scripts']['SetCountSlider']
    assert runtime['pointer'] == reused['pointer']
    assert sha(read(reused['path'])) == reused['sha256']
    assert sha(read(reused['path'] + '.meta')) == reused['meta_sha256']
    installed = documents(raw.decode('utf-8-sig'))
    controller_id, = [key for key, row in installed.items()
                      if row.get('MonoBehaviour', {}).get('m_Script', {}).get('guid') == runtime['pointer']['guid']]
    controller = installed[controller_id]['MonoBehaviour']
    assert not FIELDS.intersection(controller)
    expected_old = {'MaxBtn', 'AddBtn', 'MinusBtn', 'Slider', 'CurrentCountText', 'AddLongTouch', 'MinusLongTouch'}
    assert {key for key in controller if not key.startswith('m_')} == expected_old
    schemas = CurrentSchemas(managed)
    objects, legacy_layout, additions = [], None, None
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current, = [obj for obj in apk.objects(origin['bundle']) if obj.assets_file.name.lower() == cab.lower() and str(obj.path_id) == pid]
        before, after = graph(previous), graph(current)
        assert before.keys() == after.keys() and len(installed) == len(before) == 69
        assert Counter(next(iter(row)) for row in installed.values()) == Counter(previous.assets_file.objects[int(key)].type.name for key in before)
        assert Counter(row['GameObject']['m_Name'] for row in installed.values() if 'GameObject' in row) == Counter(
            previous.assets_file.objects[int(key)].peek_name() for key in before if previous.assets_file.objects[int(key)].type.name == 'GameObject')
        left_external, right_external = ([row.path for row in obj.assets_file.externals] for obj in (previous, current))
        for key in sorted(after):
            a, b = previous.assets_file.objects[int(key)], current.assets_file.objects[int(key)]
            assert a.type.name == b.type.name
            if b.type.name == 'MonoBehaviour':
                script = b.read(check_read=False).m_Script.read()
                full = (script.m_Namespace + '.' if script.m_Namespace else '') + script.m_ClassName
                right = schemas.read(b)
                if full == 'SetCountSlider':
                    assert legacy_layout is None and a.byte_size == 116 and b.byte_size == 144
                    # Reuse the current official node types/order for the seven
                    # historical public fields authenticated in the installed
                    # projection. Remove only the two absent string subtrees;
                    # UnityPy must consume the complete historical byte stream.
                    tree = schemas.cache[script.m_AssemblyName + ':' + full]
                    nodes, removed, skip = [], set(), False
                    for node in tree:
                        if node['level'] == 1:
                            skip = node['name'] in FIELDS
                            if skip:
                                assert node['type'] == 'string'
                                removed.add(node['name'])
                        if not skip:
                            nodes.append(node)
                    assert removed == FIELDS
                    legacy_tree = TypeTreeNode.from_list([TypeTreeNode(node['level'], node['type'], node['name'], 0, 0,
                        m_MetaFlag=node['flags']) for node in nodes])
                    left = a.read_typetree(nodes=legacy_tree, check_read=True)
                    assert set(left) == set(right) - FIELDS
                    assert {name for name in left if not name.startswith('m_')} == expected_old
                    additions = {name: right[name] for name in sorted(FIELDS)}
                    assert additions == dict(mCountFormatKey='ui_common_contrast_1', mZeroCountFormatKey='')
                    legacy_layout = dict(native_id=key, previous_bytes=a.byte_size, current_bytes=b.byte_size,
                        historical_nodes=nodes, added_fields=additions,
                        basis='Current official field types/order, historical installed seven-field projection, and complete historical-byte consumption; no inferred values.')
                    right = {name: value for name, value in right.items() if name not in FIELDS}
                else:
                    left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree))
            else:
                left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
            normalized = exact_numbers(canonical(right, right_external))
            assert exact_numbers(canonical(left, left_external)) == normalized, ('Other native field or target changed', key)
            objects.append(dict(path_id=key, type=b.type.name, previous_sha256=sha(a.get_raw_data()), sha256=sha(b.get_raw_data()),
                common_fields_sha256=sha(json.dumps(normalized, sort_keys=True, separators=(',', ':')).encode())))
        current_source = apk.provenance(current)
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    assert legacy_layout and additions
    section = re.compile(rb'(?ms)^--- !u!114 &' + str(controller_id).encode() + rb'\r?\n.*?(?=^--- !u!|\Z)')
    match, = section.findall(raw)
    newline = b'\r\n' if b'\r\n' in match else b'\n'
    added = b'  mCountFormatKey: ui_common_contrast_1' + newline + b"  mZeroCountFormatKey: ''" + newline
    updated_section = match.replace(b'  AddLongTouch:', added + b'  AddLongTouch:', 1)
    assert updated_section != match
    candidate = section.sub(lambda _: updated_section, raw)
    result = documents(candidate.decode('utf-8-sig'))
    expected = dict(controller, **additions)
    assert result[controller_id] == {'MonoBehaviour': expected}
    assert all(result[key] == value for key, value in installed.items() if key != controller_id)
    staged = work / 'home-count-slider-candidate.prefab'
    assert not staged.exists()
    staged.write_bytes(candidate)
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py',
                 'scripts/prepare_current_partner_native.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=True, installed=False, inputs=inputs,
        historical_bundle=dict(source=origin, sha256=sha(old_raw), size=len(old_raw)), historical_receipt=history_name,
        current_source=current_source, native_objects=objects, legacy_layout=legacy_layout, component_schemas=schemas.records,
        reused_current_runtime=dict(receipt='assets/reference/dungeon-ui/current-purchase-source-manifest.json', binding=reused),
        outputs=[dict(path=target, previous_sha256=sha(raw), sha256=sha(candidate), meta_sha256=sha(meta), staged=staged.relative_to(ROOT).as_posix())],
        operation='Only the installed quantity-slider subtree is selected. Add the two strings serialized by the current official SetCountSlider; authenticate the already migrated shared controller instead of creating a second implementation. All other full native fields and reference targets match. Preserve installed objects, scripts, GUIDs and metadata. Actual native import, quantity input/formatting/hold/lifecycle and rendered validation are required before install.')
    (work / 'home-count-slider-plan.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Staged current quantity slider: two serialized strings; native validation required.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
