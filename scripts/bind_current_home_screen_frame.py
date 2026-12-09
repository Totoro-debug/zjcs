"""Bind only the existing home screen frame projection to the current official input."""
import argparse
import collections
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from prepare_current_partner_native import documents
from bind_current_home_hud_frame import paths, canonical
from prepare_home_screen_native import HomeScreenBinding

HISTORY = 'assets/reference/home-screen-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/ScreenFrame/HomeScreenFrame.prefab'
RECEIPT = 'assets/reference/current-home-screen-frame-source-manifest.json'


def identify(docs):
    result = {}
    for path, (game_id,) in paths(docs).items():
        result[game_id] = path + ':GameObject'
        counters = collections.Counter()
        for row in docs[game_id]['GameObject']['m_Component']:
            key = row['component']['fileID']
            kind, fields = next(iter(docs[key].items()))
            label = kind + ':' + fields.get('m_Script', {}).get('guid', '')
            counters[label] += 1
            result[key] = path + ':' + label + ':' + str(counters[label])
    assert len(result) == len(docs) == 29 and len(set(result.values())) == len(result)
    return result


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent frame input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert history['installed_output_sha256'][TARGET] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
    source = OfficialSource()
    staged_path = work / 'home-screen-native-source-manifest.json'
    if not staged_path.exists():
        HomeScreenBinding(work, allow_checkpoint=True).build()
    staged = json.loads(staged_path.read_bytes())
    assert staged['manifest'] == source.version and staged['generator_sha256'] == sha(read('scripts/prepare_home_screen_native.py'))
    for name, digest in staged['inputs'].items():
        assert sha(read(name)) == digest, name
    candidate = (work / 'screen-assets/HomeScreenFrame.prefab').read_bytes()
    assert sha(candidate) == staged['outputs']['HomeScreenFrame.prefab']
    old_docs, new_docs = documents(raw.decode('utf-8-sig')), documents(candidate.decode('utf-8-sig'))
    old_ids, new_ids = identify(old_docs), identify(new_docs)
    aliases = {}
    sprites = []
    for identity, old in history['objects'].items():
        if old['type'] == 'Sprite':
            current = staged['objects'][identity]
            assert current['type'] == 'Sprite' and current['original_sha256'] == old['original_sha256']
            aliases[current['guid']] = old['guid']
            sprites.append(dict(identity=identity, original_sha256=current['original_sha256'], guid=old['guid']))
    assert len(aliases) == 1
    assert {label: canonical(old_docs[key], old_ids, {}) for key, label in old_ids.items()} == {label: canonical(new_docs[key], new_ids, aliases) for key, label in new_ids.items()}
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    dependencies = []
    pending = [r['guid'] for row in sprites for r in [row]]
    visited = set()
    while pending:
        guid = pending.pop()
        if guid in visited:
            continue
        visited.add(guid)
        name, = lookup[guid]
        payload, asset_meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', asset_meta)[1].decode() == guid
        proof = next(r for r in covered[name] if r['sha256'] in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))))
        document = json.loads(read(proof['receipt']))
        assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in set(records(document))
        if proof.get('meta_sha256'):
            assert sha(asset_meta) == proof['meta_sha256']
        dependencies.append(dict(path=name, sha256=sha(payload), meta_sha256=sha(asset_meta), proof=proof))
        for match in re.findall(rb'guid:\s*([a-f0-9]{32})', payload):
            key = match.decode()
            if key in lookup:
                pending.append(key)
    native = json.loads((work / 'screen-native/MainCanvas.json').read_bytes())
    selected = set(new_ids)
    originals = {k: v for k, v in native['objectMap'].items() if v in selected}
    assert len(originals) == len(selected)
    current_prefab = staged['native_recovery']['prefabs'][0]['originalSource']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        objects = {o.assets_file.name.lower() + ':' + str(o.path_id): o for o in apk.objects(current_prefab['bundle'])}
        native_objects = [dict(identity=key, type=objects[key].type.name, sha256=sha(objects[key].get_raw_data())) for key in sorted(originals)]
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/bind_current_home_hud_frame.py', 'scripts/prepare_current_partner_native.py', 'scripts/prepare_partner_card_native.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs,
        source=current_prefab, native_objects=native_objects, sprites=sprites, dependencies=dependencies,
        output=dict(path=TARGET, sha256=sha(raw), meta_sha256=sha(meta)),
        operation='Reproduce only the existing screen/safe-area/border projection from the current complete native MainCanvas. Compare every selected component field and ordered reference using node paths and component types; remap only equivalent native Sprite aliases. Existing projection, GUIDs, object IDs and current sprite/texture payloads are identical and retained without runtime validation. Omitted feature subtrees are not converted or certified; no unused resource scope is added.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound identical current home screen frame:', len(native_objects), 'native objects', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
