"""Install existing battle scene bindings after comparison with current native sources."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT


DATA = 'unity/Assets/Game/Resources/Combat/battle-scene-bindings.json'
SIDECAR = 'unity/Assets/Game/Resources/Combat/battle-scene-bindings-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleSceneBindings.cs'
HISTORY = 'assets/reference/battle-scenes/layout-source-manifest.json'
RECEIPT = 'assets/reference/battle-scenes/current-layout-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    stage = work / 'current-battle-scene-bindings'
    proof = json.loads((stage / 'layout-source-manifest.json').read_bytes())
    candidate = (stage / 'battle-scene-bindings.json').read_bytes()
    old_raw = (ROOT / DATA).read_bytes()
    sidecar_raw = (ROOT / SIDECAR).read_bytes()
    loader_raw = (ROOT / LOADER).read_bytes()
    history_raw = (ROOT / HISTORY).read_bytes()
    old, new = json.loads(old_raw), json.loads(candidate)
    history, sidecar = json.loads(history_raw), json.loads(sidecar_raw)
    assert old['manifest'] == history['manifest'] == sidecar['manifest'] == '854_156383'
    assert new['manifest'] == proof['manifest'] == '911_156995'
    assert history['output_sha256'] == sidecar['output_sha256'] == sha(old_raw)
    assert proof['output_sha256'] == sha(candidate)
    assert proof['stage_tool_sha256'] == sha((ROOT / 'scripts/stage_current_battle_scene_bindings.py').read_bytes())
    for key in ('identity_input', 'scene_catalog_input'):
        row = proof[key]
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    for path, digest in proof['runtime_bindings'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert set(old) == set(new) == {'manifest', 'layers', 'units', 'cameras'}
    assert old['layers'] == new['layers'] and old['cameras'] == new['cameras']
    assert len(old['units']) == len(new['units']) == 344
    for prior, current in zip(old['units'], new['units']):
        assert prior['entityId'] == current['entityId'] and prior['bars'] == current['bars']
        a, b = prior['model'], current['model']
        assert set(a) == set(b) and all(a[k] == b[k] for k in a if k != 'transforms')
        assert len(b['transforms']) == len(a['transforms']) + 1 and b['transforms'][1:] == a['transforms']
        root = b['transforms'][0]
        assert set(root) == {'name', 'position', 'rotation', 'scale'}
        assert root['position'] == [0, 0, 0] and root['rotation'] == [0, 0, 0, 1] and root['scale'] == [1, 1, 1]
    assert loader_raw.count(b'854_156383') == 1
    updated_loader = loader_raw.replace(b'854_156383', b'911_156995')
    new_sidecar = (json.dumps(dict(manifest='911_156995', output_sha256=sha(candidate)), separators=(',', ':')) + '\n').encode()
    for path, raw in ((DATA, old_raw), (SIDECAR, sidecar_raw), (LOADER, loader_raw), (HISTORY, history_raw)):
        assert (ROOT / path).read_bytes() == raw, ('Concurrent change', path)
    proof['output'] = DATA
    proof['format_changed'] = False
    proof['previous'] = dict(path=DATA, sha256=sha(old_raw), meta_sha256=sha((ROOT / (DATA + '.meta')).read_bytes()),
                             historical_receipt=HISTORY, historical_receipt_sha256=sha(history_raw))
    proof['installed_sidecar'] = dict(path=SIDECAR, previous_sha256=sha(sidecar_raw), sha256=sha(new_sidecar))
    proof['installed_loader'] = dict(path=LOADER, previous_sha256=sha(loader_raw), sha256=sha(updated_loader))
    proof['installer_sha256'] = sha(Path(__file__).read_bytes())
    proof['operation'] = ('Update the existing battle unit hierarchy from current native prefabs. '
                          'Each unit adds its original identity view wrapper; renderer fields, layers and cameras remain unchanged.')
    (ROOT / DATA).write_bytes(candidate)
    (ROOT / SIDECAR).write_bytes(new_sidecar)
    (ROOT / LOADER).write_bytes(updated_loader)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    print('Installed current battle scene bindings with the original resource identity.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    install(parser.parse_args().workspace)
