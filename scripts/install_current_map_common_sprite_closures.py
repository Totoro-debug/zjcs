"""Install current existing common-image closures with required dependencies only."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/official-map/current-map-common-sprite-closures-source-manifest.json'


def install(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    plan_path = work / 'current-map-common-sprite-closure-change-plan.json'
    plan_raw = plan_path.read_bytes()
    plan = json.loads(plan_raw)
    assert not plan['installed'] and not plan['validation_required'] and len(plan['outputs']) == 2
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = dict(plan['inputs'])
    payloads, before, catalogs, changes, outputs = {}, {}, {}, {}, []
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        assert sha(raw) == row['previous_sha256'] and sha(meta) == row['meta_sha256']
        staged = (ROOT / row['staged']).read_bytes()
        assert sha(staged) == row['sha256']
        payloads[path], before[path] = staged, raw
        catalog = f"unity/Assets/Game/Resources/Map{row['map_class_id']}/Native/entity-sprite-catalog.asset"
        assert catalog not in dirty and catalog + '.meta' not in dirty
        if catalog not in catalogs:
            original = (ROOT / catalog).read_bytes()
            committed = subprocess.check_output(['git', 'show', 'HEAD:' + catalog])
            assert original.replace(b'\r\n', b'\n') == committed.replace(b'\r\n', b'\n')
            catalogs[catalog] = original
            before[catalog] = original
            changes[catalog] = []
            inputs[catalog + '.meta'] = sha((ROOT / (catalog + '.meta')).read_bytes())
        body = documents(catalogs[catalog].decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
        key = Path(path).name.removesuffix('.windows.bundle.bytes')
        entry, = [entry for entry in body['packages'] if entry['key'] == key]
        assert entry['sha256'] == row['previous_sha256']
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        assert entry['data'] == dict(fileID=4900000, guid=guid, type=3)
        pattern = rb'(?m)(^  - key: ' + re.escape(key.encode()) + rb'\r?\n    sha256: )' + row['previous_sha256'].encode() + rb'(?=\r?$)'
        updated, count = re.subn(pattern, lambda match: match[1] + row['sha256'].encode(), catalogs[catalog])
        assert count == 1
        catalogs[catalog] = updated
        changes[catalog].append(dict(key=key, payload_path=path, previous_sha256=row['previous_sha256'], sha256=row['sha256']))
        output = dict(row)
        output.pop('staged')
        outputs.append(output)
    for path in ('scripts/install_current_map_common_sprite_closures.py', 'scripts/prepare_current_partner_native.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, raw in before.items():
        assert (ROOT / path).read_bytes() == raw, path
    payloads.update(catalogs)
    result = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=inputs,
        outputs=outputs, validation_required=False, selection_sha256=sha(plan_raw),
        catalog_updates=[dict(catalog_path=path, previous_sha256=sha(before[path]), sha256=sha(raw),
            meta_sha256=inputs[path + '.meta'], packages=changes[path],
            scope='Only the listed existing package hashes change. Preserve every other catalog field, original GUID and consumer compatibility tag; other packages retain their own source records.')
            for path, raw in catalogs.items()], operation=plan['operation'])
    for path, raw in payloads.items():
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed same-format current common image closures:', len(outputs), 'catalog hash scopes:', len(catalogs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work.resolve())
