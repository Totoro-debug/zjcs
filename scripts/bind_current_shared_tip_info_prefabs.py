"""Bind existing Map14/activity/rank TipInfo1 projections to equal current fields."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

import UnityPy

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_map_radar_prefabs import references
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents

PAGE = 'assets/reference/daily-challenges/activity-page-native-source-manifest.json'
RANK = 'assets/reference/daily-challenges/activity-rank-native-source-manifest.json'
ROAD = 'assets/reference/npc-assistance/roadblock-source-manifest.json'
RECEIPT = 'assets/reference/npc-assistance/current-shared-tip-info-prefabs-source-manifest.json'
TARGETS = (
    ('unity/Assets/Game/Resources/Map14/UI/TipInfo1.prefab', ROAD),
    ('unity/Assets/Official/DailyChallenges/UI/Activity/NativePrefabs/d1f5532a8b958e15.prefab', PAGE),
    ('unity/Assets/Official/DailyChallenges/UI/Rank/NativePrefabs/d1f5532a8b958e15.prefab', RANK),
)


def bind(work, selection_work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert selection_work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(selection_work, source)
    page, _ = installed.owner(PAGE)
    original, = [r for r in page['resources'].values() if r.get('output') == 'NativePrefabs/d1f5532a8b958e15.prefab']
    previous = original['source']
    path = work / (previous['bundle_hash'] + '.bundle')
    raw = path.read_bytes()
    assert sha(raw) == previous['raw_sha256'] and len(raw) == previous['raw_size']
    assert hashlib.md5(raw).hexdigest() == previous['bundle_hash']
    installed.inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
    old = UnityPy.load(Apk.decode(raw))
    resolver = work / 'roadblock-raw-only'
    resolver.mkdir(exist_ok=True)
    old.path = str(resolver)
    old_objects = {str(o.path_id): o for o in old.objects}
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    code = json.loads(installed.read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(installed.read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    adapters, independent_fonts = {}, {}
    package_scripts = {}
    for package, script in (
        ('com.unity.ugui@1.0.0', 'Runtime/UI/Core/Image.cs'),
        ('com.unity.ugui@1.0.0', 'Runtime/UI/Core/Layout/LayoutElement.cs'),
        ('com.unity.ugui@1.0.0', 'Runtime/UI/Core/Layout/HorizontalLayoutGroup.cs'),
        ('com.unity.textmeshpro@3.0.6', 'Scripts/Runtime/TextMeshProUGUI.cs'),
    ):
        name = 'unity/Library/PackageCache/' + package + '/' + script
        meta = installed.read(name + '.meta')
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        package_scripts[guid] = dict(path=name, sha256=sha(installed.read(name)), meta_sha256=sha(meta),
            role='Existing package-owned UI script; source code migration remains independent.')

    def local_refs(value):
        if isinstance(value, dict):
            if set(value) == {'fileID', 'guid', 'type'}:
                if value['guid'].startswith('00000000'):
                    return
                if value['fileID'] == 11500000:
                    names = installed.lookup.get(value['guid'], [])
                    if not names:
                        assert value['guid'] in package_scripts
                        adapters[value['guid']] = package_scripts[value['guid']]
                    else:
                        name, = names
                        assert name.endswith('.cs')
                        adapters[name] = dict(path=name, sha256=sha(installed.read(name)),
                            meta_sha256=sha(installed.read(name + '.meta')), role='Existing runtime adapter; code migration remains independent.')
                else:
                    name = installed.path(value)
                    if name == 'unity/Assets/Game/Resources/Combat/FZY4K-Dynamic.asset':
                        if name not in independent_fonts:
                            revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
                            snapshot = subprocess.check_output(['git', 'show', revision + ':' + name], cwd=ROOT)
                            meta = installed.read(name + '.meta')
                            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == value['guid']
                            independent_fonts[name] = dict(path=name, references=[], meta_sha256=sha(meta),
                                committed_snapshot=dict(revision=revision, sha256=sha(snapshot)),
                                file_ids=[int(v) for v in re.findall(rb'(?m)^--- !u!\d+ &(-?\d+)\r?$', snapshot)],
                                role='Existing shared private dynamic font and material subassets. Reference IDs use the committed snapshot. Concurrent glyph cache is not read, rewritten or certified; font payload retains independent provenance.')
                        assert value['fileID'] in independent_fonts[name]['file_ids']
                        independent_fonts[name]['references'].append(value)
                    else:
                        installed.dependency(value)
            else:
                for item in value.values():
                    local_refs(item)
        elif isinstance(value, list):
            for item in value:
                local_refs(item)

    outputs, native = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        root = apk.asset(previous['bundle'], '/TipInfo1.prefab')
        assert str(root.path_id) == previous['path_id']
        before = old_objects[previous['path_id']]
        assert sha(before.get_raw_data()) == original['original_sha256']
        a, b = graph(before), graph(root)
        assert a.keys() == b.keys() and len(b) == 14
        current = {str(o.path_id): o for o in apk.objects(previous['bundle'])}
        for pid in sorted(b):
            left_obj, right_obj = old_objects[pid], current[pid]
            assert left_obj.type.name == right_obj.type.name
            if right_obj.type.name == 'MonoBehaviour':
                left = schemas.read(SimpleNamespace(assets_file=left_obj.assets_file, read=right_obj.read, read_typetree=left_obj.read_typetree))
                right = schemas.read(right_obj)
            else:
                left, right = left_obj.read_typetree(check_read=True), right_obj.read_typetree(check_read=True)
            assert exact_numbers(canonical(left, [r.path for r in left_obj.assets_file.externals])) == exact_numbers(canonical(right, [r.path for r in right_obj.assets_file.externals])), pid
            native.append(dict(path_id=pid, type=right_obj.type.name, previous_sha256=sha(left_obj.get_raw_data()),
                sha256=sha(right_obj.get_raw_data()), references=sorted(references(right, right_obj))))
        for path, receipt in TARGETS:
            output = installed.historical(path, receipt)
            parsed = documents(installed.read(path).decode('utf-8-sig').replace('\r\n', '\n'))
            assert len(parsed) == len(b)
            assert Counter(next(iter(v)) for v in parsed.values()) == Counter(r['type'] for r in native)
            assert Counter(v['GameObject']['m_Name'] for v in parsed.values() if 'GameObject' in v) == Counter(
                current[r['path_id']].peek_name() for r in native if r['type'] == 'GameObject')
            if receipt != ROAD:
                history, _ = installed.owner(receipt)
                record, = [r for r in history['resources'].values() if r.get('output') == original['output']]
                assert record == original
            local_refs(parsed)
            outputs.append(dict(**output, source=apk.provenance(root), object_sha256=sha(root.get_raw_data())))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_installed_output_proofs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_unity_schema.py', 'scripts/bind_current_map_radar_prefabs.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/prepare_current_partner_native.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        native_objects=native, dependencies=list(installed.dependencies.values()), runtime_adapters=list(adapters.values()),
        independent_font_instances=list(independent_fonts.values()), historical_source=previous, format_changed=False,
        operation='Bind only three existing TipInfo1 prefab projections after authenticating the recovered complete historical bundle and comparing every native hierarchy object, strict field and actual reference against current source. Historical installed output hashes, full object types and GameObject names authenticate each projection. Current external material/image/font outputs retain their separate receipts; the shared mutable Combat dynamic font instance is explicitly independent and not read or certified here. Preserve prefab payloads, IDs, GUIDs and runtime adapters. No unused conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound three existing shared TipInfo1 prefabs; current dependencies:', len(installed.dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection_work.resolve())
