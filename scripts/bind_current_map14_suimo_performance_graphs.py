"""Bind installed SuiMo prefab and Timeline projections from identical complete bundles."""
import json
from pathlib import Path
import re
import subprocess

from bind_current_remaining_animation_inputs import historical_snapshot
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map14-suimo-native-performance-source-manifest.json'
NATIVE = 'assets/reference/official-map/map14-native-story-playable-input-source-manifest.json'
HIERARCHY = 'assets/reference/official-map/map14-story-playable-hierarchy-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/14/NativeSuiMoPerformance/'
RECEIPT = 'assets/reference/official-map/current-map14-suimo-performance-graphs-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, snapshots = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))

    def historical(path):
        raw = read(path)
        expected, = {r['sha256'] for r in history['dependencies'] if r['path'] == path}
        if expected not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
            raw, revision = historical_snapshot(path, expected)
            assert raw is not None
            snapshots.append(dict(path=path, revision=revision, sha256=sha(raw)))
        return json.loads(raw)

    native, hierarchy = historical(NATIVE), historical(HIERARCHY)
    old_bundles = {r['name']: r for r in native['inputs']}
    outputs, verified = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = json.loads(read(apk.native_union_identity['path']))
        bundles = {r.get('name'): r for r in union['inputs']}
        for relative, bundle in (
                ('Prefabs/Playables/DisplayPackage/Story/Timeline/Map14/SuiMo_StoryShow.prefab',
                 'defaultpackage_assets_prefabs_playables_displaypackage_story_timeline_map14_suimo_storyshow.bundle'),
                ('Timeline/SuiMo_StoryShowTimeline.playable', 'defaultpackage_share_02e65849be16f7f2e48a0b8d44d06272.bundle')):
            old, current = old_bundles[bundle], bundles[bundle]
            assert old['raw_md5'] == current['hash'] and old['raw_sha256'] == current['raw_sha256']
            objects = list(apk.objects(bundle))
            root_name = Path(relative).stem
            roots = [o for o in objects if o.type.name == ('GameObject' if relative.endswith('.prefab') else 'MonoBehaviour')
                     and o.read(check_read=False).m_Name == root_name]
            root, = roots
            origin = apk.provenance(root)
            assert origin.get('raw_sha256', origin.get('bundle_sha256')) == old['raw_sha256']
            path = BASE + relative
            raw, meta = read(path), read(path + '.meta')
            for name, value in ((path, raw), (path + '.meta', meta)):
                prior, = [r for r in history['outputs'] if r['path'] == name]
                assert prior['sha256'] in {sha(value), sha(value.replace(b'\r\n', b'\n'))}
            templates = [r for r in history['templates'] if r['path'].endswith('/ExportedProject/Assets/' + relative)]
            assert templates and len({r['sha256'] for r in templates}) == 1
            subassets = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            bindings = [r for r in hierarchy['bindings'] if r['path'].endswith('/ExportedProject/Assets/' + relative)]
            if bindings:
                assert set(subassets) - {100100000} == {r['fileId'] for r in bindings}
            verified[bundle] = dict(source=origin, historical_bundle=old,
                objects=[dict(cab=o.assets_file.name, path_id=str(o.path_id), type=o.type.name,
                              object_sha256=sha(o.get_raw_data())) for o in objects])
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                source=origin, historical_templates=templates, serialized_subassets=len(subassets),
                historical_bindings=bindings,
                format='Identical complete official bundle and exact installed historical native projection; payload, references, scripts, GUIDs and IDs retained'))
    catalog_path = 'unity/Assets/Game/Resources/Map14/Native/native-suimo-performance-catalog.asset'
    catalog_raw, catalog_meta = read(catalog_path), read(catalog_path + '.meta')
    for name, value in ((catalog_path, catalog_raw), (catalog_path + '.meta', catalog_meta)):
        prior, = [r for r in history['outputs'] if r['path'] == name]
        assert prior['sha256'] in {sha(value), sha(value.replace(b'\r\n', b'\n'))}
    catalog_docs = documents(catalog_raw.decode('utf-8-sig').replace('\r\n', '\n'))
    catalog, = [d['MonoBehaviour'] for d in catalog_docs.values()]
    binding, = catalog['Bindings']
    prefab, = [r for r in outputs if r['path'].endswith('.prefab')]
    prefab_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(prefab['path'] + '.meta'))[1].decode()
    prefab_docs = documents(read(prefab['path']).decode('utf-8-sig').replace('\r\n', '\n'))
    assert binding['OfficialPath'] == 'Assets/' + prefab['path'].removeprefix(BASE)
    assert binding['Asset']['guid'] == prefab_guid and binding['Asset']['fileID'] in prefab_docs
    assert prefab_docs[binding['Asset']['fileID']]['GameObject']['m_Name'] == 'SuiMo_StoryShow'
    outputs.append(dict(path=catalog_path, sha256=sha(catalog_raw), meta_sha256=sha(catalog_meta),
        current_prefab=dict(path=prefab['path'], sha256=prefab['sha256'], source=prefab['source']),
        format='Same complete single-entry catalog and exact current prefab reference; GUID and binding retained'))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        historical_input_snapshots=snapshots, bundles=verified,
        operation='Bind only the installed SuiMo StoryShow prefab, its Timeline file and single-entry loading catalog. Both complete current official bundles equal the original native conversion inputs by MD5 and SHA256, and installed payloads/importers equal their authenticated installation receipt. The prefab covers every historically mapped local subasset; the complete Timeline template remains unchanged. The catalog directly references the current prefab root and preserves its single original official address. Retain same-format files, particle fields, hierarchy, track order, time, script projections and resource identity without unused conversion or runtime validation. External dependency payloads, actors, audio and runtime script implementations retain independent provenance; this does not certify their completion or the containing map.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound existing SuiMo prefab, Timeline and catalog from identical current inputs.')


if __name__ == '__main__':
    bind()
