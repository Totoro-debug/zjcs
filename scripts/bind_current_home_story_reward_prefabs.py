"""Bind installed story characters and reward attachments to equal current native graphs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_unchanged_map14_prefab_graphs import graph
from bind_current_884_shifted_ui_prefabs import canonical
from inventory_resource_source_versions import sha

RECEIPT = 'assets/reference/current-home-story-reward-prefab-graphs-source-manifest.json'
ITEMS = (
    ('assets/reference/home-story-character-native-source-manifest.json', 'unity/Assets/Official/Home/StoryCharacterUI/CharacterGroup.prefab', 'CharacterGroup'),
    *[('assets/reference/home-task-reward-attachments-source-manifest.json', 'unity/Assets/Official/Home/UI/TaskRewardAttachments/' + name + '.prefab', name) for name in ('GotObj', 'ProbabilityGo')],
)


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []
    def read(name):
        assert name not in dirty, ('Concurrent source change', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    source = OfficialSource()
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for history_path, target, name in ITEMS:
            history = json.loads(read(history_path))
            assert history['manifest'] == '884_156692'
            selected, = [r for r in history['recovery']['prefabs'] if r['name'] == name]
            original = selected['originalSource']
            path = work / (original['bundle_hash'] + '.bundle')
            raw_bundle = path.read_bytes()
            assert sha(raw_bundle) == original['raw_sha256'] and len(raw_bundle) == original['raw_size']
            assert hashlib.md5(raw_bundle).hexdigest() == original['bundle_hash']
            historical_url = 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + original['bundle_hash'] + '.bundle'
            env = UnityPy.load(Apk.decode(raw_bundle))
            old, = [o for o in env.objects if str(o.path_id) == original['path_id']]
            current, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
            assert old.assets_file.name.lower() + ':' + str(old.path_id) == selected['originalRoot'].lower()
            assert current.assets_file.name.lower() == old.assets_file.name.lower()
            before, after = graph(old), graph(current)
            assert before == after and len(before) == selected['mapped_objects']
            old_external = [r.path for r in old.assets_file.externals]
            new_external = [r.path for r in current.assets_file.externals]
            typed = []
            for pid in before:
                a, b = old.assets_file.objects[int(pid)], current.assets_file.objects[int(pid)]
                assert a.type.name == b.type.name
                af = schemas.read(a) if a.type.name == 'MonoBehaviour' else a.read_typetree(check_read=True)
                bf = schemas.read(b) if b.type.name == 'MonoBehaviour' else b.read_typetree(check_read=True)
                assert canonical(af, old_external) == canonical(bf, new_external), (name, pid)
                typed.append(dict(path_id=pid, type=b.type.name, sha256=sha(b.get_raw_data())))
            raw, meta = read(target), read(target + '.meta')
            installed = history['installed_output_sha256']
            assert installed[target] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            assert installed[target + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
                historical_receipt=history_path, historical_source=original,
                historical_input=dict(url=historical_url, sha256=sha(raw_bundle), size=len(raw_bundle),
                    scope='Recovered historical CDN bytes exactly equal the recorded APK input; active replacement source remains unchanged.'),
                source=apk.provenance(current), native_objects=typed, previous_external=old_external, current_external=new_external,
                retained_adaptation=selected.get('subtree', {})))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/bind_current_884_shifted_ui_prefabs.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs, outputs=outputs,
        operation='Only three existing prefabs: complete native object graphs are byte-identical; every complete typed object and its actual PPtr targets are equal after resolving the historical/current external tables. Historical full bundle bytes, root identity, object count and installed prefab/importer hashes are authenticated. Preserve local projection, detached subtree adaptation, GUIDs, object IDs and original bytes without runtime validation. External asset contents, runtime code and adapter catalogs retain separate provenance; no unused resources converted.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound identical current story/reward prefab graphs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
