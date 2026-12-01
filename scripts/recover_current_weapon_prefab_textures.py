"""Resolve already-installed weapon textures moved into unaddressed shared bundles."""
import argparse
import json
from pathlib import Path

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_weapon_prefab_textures import DESTINATION, HISTORICAL
from replace_current_shader_supplements import encode
from replace_current_texture_assets import replace


def recover(work):
    receipt = ROOT / DESTINATION
    previous_raw = receipt.read_bytes()
    proof = json.loads(previous_raw)
    assert proof['pending'], 'No unresolved weapon textures'
    selected = OfficialSource()
    assert proof['manifest'] == selected.version
    cache = selected.prepared_path / 'native-conversion'
    converted = json.loads((cache / 'all-assets/windows-textures/source-manifest.json').read_bytes())
    assert converted['manifest'] == selected.version and converted['completed']
    bindings = {r['path']: r for r in proof['historical_bindings']}
    historical = json.loads((ROOT / HISTORICAL).read_bytes())
    expected = {r['path']: r['sha256'] for r in historical['outputs']}
    bridge_rows, relocations = [], []
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    with CurrentNativeApk(cache, selected.version) as apk:
        for pending in proof['pending']:
            assert pending['reason'] == 'Current texture identity requires recovery', pending
            path = pending['path']
            binding = bindings[path]
            candidates = [r for r in converted['textures']
                if r['source']['input'].startswith('inputs/DefaultPackage/')
                and str(r['source']['path_id']) == str(binding['original_source']['path_id'])
                and r['source']['name'] == binding['original_name']]
            assert len(candidates) == 1, (path, len(candidates))
            candidate = candidates[0]
            bundle = Path(candidate['source']['input']).name
            obj, = [o for o in apk.objects(bundle) if str(o.path_id) == str(candidate['source']['path_id'])]
            assert obj.type.name == 'Texture2D' and obj.read().m_Name == binding['original_name'], path
            assert sha(obj.get_raw_data()) == candidate['source']['object_sha256'], path
            assert obj.assets_file.name.lower() == candidate['source']['cab'].lower(), path
            source = apk.provenance(obj)
            assert sha((ROOT / path).read_bytes()) == expected[path], path
            assert sha((ROOT / (path + '.meta')).read_bytes()) == expected[path + '.meta'], path
            bridge_rows.append(dict(source=source, original_fields=dict(m_Name=binding['original_name']),
                output=dict(path=path, sha256=expected[path])))
            relocations.append(dict(path=path, source=source, object_sha256=sha(obj.get_raw_data()),
                cab=obj.assets_file.name, original_source=binding['original_source'],
                binding='Unique retained native object ID and name in the complete current texture inventory; independently verified complete object bytes and CAB in the selected current bundle. Shared dependency has no independent address entry.'))
        union = apk.native_union_identity
    bridge = work / 'weapon-texture-relocated-bindings.json'
    bridge.write_bytes(encode(dict(manifest=selected.version, textures=bridge_rows, outputs=historical['outputs'])))
    temporary_receipt = work / 'weapon-texture-relocated-install-receipt.json'
    replace([bridge], work, temporary_receipt, only_paths={r['output']['path'] for r in bridge_rows})
    supplement = json.loads(temporary_receipt.read_bytes())
    assert not supplement['pending'], supplement['pending']
    del supplement['inputs'][bridge.relative_to(ROOT).as_posix()]
    proof['inputs'].update(supplement['inputs'])
    proof['inputs'][union['path']] = union['sha256']
    proof['relocation_generator'] = dict(path='scripts/recover_current_weapon_prefab_textures.py', sha256=sha(Path(__file__).read_bytes()))
    proof['relocated_inputs'] = relocations
    for row in supplement['outputs']:
        row['historical_receipt'] = HISTORICAL
    proof['outputs'].extend(supplement['outputs'])
    proof['outputs'].sort(key=lambda r: r['path'])
    proof['pending'] = []
    assert len({r['path'] for r in proof['outputs']}) == len(bindings) == 433
    assert receipt.read_bytes() == previous_raw, 'Concurrent weapon texture receipt change'
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    receipt.write_bytes(encode(proof))
    print('Current weapon prefab textures:', len(proof['outputs']), 'relocated:', len(relocations),
        'changed:', sum(r['previous_sha256'] != r['sha256'] for r in proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    recover(work)
