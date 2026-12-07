"""Bind existing award queue prefab projections to already verified current native graphs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource

HISTORY = 'assets/reference/home-award-queue-native-source-manifest.json'
SHARED = 'assets/reference/current-884-shared-ui-prefabs-source-manifest.json'
RECEIPT = 'assets/reference/current-home-award-queue-shared-prefabs-source-manifest.json'
NAMES = ('ItemAwardIcon', 'ItemIconDefault', 'ExtraGetGo', 'CenterHintContent')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data
    source = OfficialSource()
    assert source.version == '911_156995'
    history, current = (json.loads(read(p)) for p in (HISTORY, SHARED))
    assert history['manifest'] == '884_156692'
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    outputs = []
    for name in NAMES:
        previous, = [r for r in history['native_recovery']['prefabs'] if r['name'] == name]
        matches = [r for r in current['outputs'] if Path(r['path']).name == name + '.prefab'
                   and r['original_root'].lower() == previous['originalRoot'].lower()]
        assert matches
        original = previous['originalSource']
        assert original['manifest'] == history['manifest']
        old_path = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/' + original['bundle_hash'] + '.bundle'
        assert old_path in current['historical_bundles']
        historical = current['historical_bundles'][old_path]['source']
        assert all(historical[k] == original[k] for k in ('bundle', 'bundle_hash', 'manifest'))
        selected = matches[0]
        assert selected['source']['manifest'] == source.version
        assert selected['source']['bundle'] == original['bundle'] and selected['source']['path_id'] == original['path_id']
        assert selected['native_objects'] and selected['current_external']
        path, = [p for p in history['installed_output_sha256'] if p.endswith('/' + name + '.prefab')]
        raw, meta = read(path), read(path + '.meta')
        assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        assert history['installed_output_sha256'][path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        assert guid == history['roots'][name]['guid']
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
            original_root=previous['originalRoot'], current_source=selected['source'],
            matching_graph_path=selected['path'], native_objects=selected['native_objects'],
            previous_external=selected['previous_external'], current_external=selected['current_external'],
            changed_external_indices=selected['changed_external_indices'],
            fully_decoded_candidates=selected['fully_decoded_candidates']))
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        generator_sha256=sha(Path(__file__).read_bytes()), outputs=outputs,
        operation='Bind only the four existing award queue projections whose complete original 884 native object graph and used external references were already proven identical to the current 911 native source. Preserve the authenticated installed prefab payloads, local bindings and GUIDs; all other catalog assets retain their own provenance.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode())
    print('Bound current existing award queue prefabs:', len(outputs))

if __name__ == '__main__':
    main()
