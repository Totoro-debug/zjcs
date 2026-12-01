"""Refresh only the Texture2D files already installed with native weapon prefabs."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

import yaml

from bind_current_materials import sha
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode
from replace_current_texture_assets import replace


HISTORICAL = 'assets/reference/battle-animation/weapon-prefab-assets-source-manifest.json'
DESTINATION = 'assets/reference/current-weapon-prefab-textures-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/WeaponPrefabs/'


def refresh(work):
    destination = ROOT / DESTINATION
    if destination.exists():
        raise FileExistsError(destination)
    source = OfficialSource()
    conversion = source.prepared_path / 'native-conversion/all-assets/windows-textures/source-manifest.json'
    historical_raw = (ROOT / HISTORICAL).read_bytes()
    historical = json.loads(historical_raw)
    converted = json.loads(conversion.read_bytes())
    assert converted['manifest'] == source.version and converted['completed']
    current = defaultdict(list)
    for row in converted['textures']:
        if row['source']['input'].startswith('inputs/DefaultPackage/'):
            current[str(row['source']['path_id'])].append(row)
    previous = defaultdict(list)
    for row in historical['textures']:
        previous[row['pixels_sha256']].append(row)
    expected = {row['path']: row['sha256'] for row in historical['outputs']}
    bridge_rows, bindings = [], []
    for path, digest in expected.items():
        if not path.startswith(PREFIX) or not path.endswith('.asset'):
            continue
        raw = (ROOT / path).read_bytes()
        if not re.search(rb'(?m)^--- !u!28 &', raw):
            continue
        assert sha(raw) == digest, ('Existing texture differs from its historical receipt', path)
        assert sha((ROOT / (path + '.meta')).read_bytes()) == expected[path + '.meta'], path
        name = yaml.safe_load(re.search(rb'(?m)^  m_Name: ([^\r\n]*)', raw)[1].decode('utf-8'))
        pixels = re.search(rb'(?m)^  _typelessdata: ([a-fA-F0-9]+)', raw)
        assert pixels is not None, path
        pixel_sha = sha(bytes.fromhex(pixels[1].decode()))
        matches = {}
        for row in previous[pixel_sha]:
            if any(item['source']['name'] == name for item in current[str(row['source']['path_id'])]):
                matches[(row['source']['bundle'], str(row['source']['path_id']))] = row
        assert len(matches) == 1, ('Ambiguous historical texture binding', path, len(matches))
        old = next(iter(matches.values()))
        bridge_rows.append(dict(source=old['source'], original_fields=dict(m_Name=name),
            output=dict(path=path, sha256=digest)))
        bindings.append(dict(path=path, original_name=name, original_source=old['source'],
            original_object_sha256=old['object_sha256'], original_pixels_sha256=pixel_sha))
    assert len(bindings) == len(historical['textures']) == 433, 'Existing weapon texture scope changed'
    bridge = work / 'weapon-texture-existing-bindings.json'
    bridge.write_bytes(encode(dict(manifest=historical['manifest'], textures=bridge_rows, outputs=historical['outputs'])))
    temporary_receipt = work / 'weapon-texture-install-receipt.json'
    replace([bridge], work, temporary_receipt, only_paths={r['path'] for r in bindings})
    proof = json.loads(temporary_receipt.read_bytes())
    # Keep durable provenance in the installed receipt. The temporary adapter is
    # fully represented by the historical source, binding rows and this generator.
    del proof['inputs'][bridge.relative_to(ROOT).as_posix()]
    proof['inputs'][HISTORICAL] = sha(historical_raw)
    proof['inputs']['scripts/replace_current_texture_assets.py'] = sha((ROOT / 'scripts/replace_current_texture_assets.py').read_bytes())
    proof['binding_generator'] = dict(path='scripts/refresh_current_weapon_prefab_textures.py', sha256=sha(Path(__file__).read_bytes()))
    proof['historical_bindings'] = bindings
    proof['scope'] = 'Only the 433 Texture2D files already installed by the weapon prefab receipt. Recover each historical binding from complete installed mip pixels, retained native object ID and current original name before selecting the current verified conversion. Preserve paths, GUIDs, local IDs and serialized format; add no unused texture.'
    for row in proof['outputs']:
        row['historical_receipt'] = HISTORICAL
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    assert len(proof['outputs']) + len(proof['pending']) == len(bindings)
    assert sha((ROOT / HISTORICAL).read_bytes()) == sha(historical_raw), 'Historical weapon receipt changed'
    destination.write_bytes(encode(proof))
    print('Current weapon prefab textures:', len(proof['outputs']), 'pending:', len(proof['pending']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    refresh(work)
