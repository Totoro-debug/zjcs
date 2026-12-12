"""Install fully staged current terrain closures after format and ownership checks."""
from official_source import current_version
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil

import astc_encoder

from official_apk import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_junction() and not work.is_symlink()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    compatibility_path = work / 'current-terrain-format-compatibility.json'
    compatibility = json.loads(compatibility_path.read_bytes())
    plans = []
    for number in (12, 13, 14):
        staged_receipt = work / f'map{number}-bound-source-manifest.json'
        plan = json.loads(staged_receipt.read_bytes())
        assert compatibility_path.stat().st_mtime_ns >= staged_receipt.stat().st_mtime_ns
        assert plan['manifest'] == current_version() and plan['mapClassId'] == number
        assert compatibility[str(number)]['same_format'] and not compatibility[str(number)]['differences']
        destination = ROOT / plan['destination']
        assert destination == ROOT / f'unity/Assets/Official/World/Map/{number}/NativeTerrain'
        folder = ROOT / plan['staged_folder']
        assert folder.is_relative_to(work)
        receipt = ROOT / f'assets/reference/official-map/map{number}-native-terrain-source-manifest.json'
        previous = receipt.read_bytes()
        assert sha(previous) == plan['previous_receipt_sha256'], receipt
        for relative, digest in {**plan['native_inputs'], **plan['inputs'], **plan['previous_outputs']}.items():
            assert sha((ROOT / relative).read_bytes()) == digest, relative
        expected = {destination.relative_to(ROOT).as_posix() + '/' + relative for relative in plan['outputs']}
        assert expected == set(plan['previous_outputs'])
        for relative, digest in plan['outputs'].items():
            assert sha((folder / relative).read_bytes()) == digest, relative
        plans.append((number, plan, receipt, previous))
    # Finish every source/previous-output check for all maps before replacing any bytes.
    graph_raw = (work / 'current-terrain-original-graph.json').read_bytes()
    assert all(sha(graph_raw) == plan['graph_sha256'] for _, plan, _, _ in plans)
    graph = json.loads(graph_raw)
    decoder = Path(astc_encoder.__file__).parent
    decoder_info = dict(package='astc_encoder', version=importlib.metadata.version('astc-encoder-py'),
        binaries=[dict(path=path.as_posix(), sha256=sha(path.read_bytes())) for path in decoder.rglob('*.pyd')])
    assert decoder_info['version'] == '0.1.12' and decoder_info['binaries']
    tools = [ROOT / 'scripts' / name for name in ('prepare_current_native_terrain.py',
        'extract_current_native_terrain_graph.py', 'current_native_terrain_bindings.py',
        'current_native_terrain_formats.py', 'install_current_native_terrain.py')]
    for number, plan, receipt, previous_raw in plans:
        destination = ROOT / plan['destination']
        folder = ROOT / plan['staged_folder']
        pending = work / ('map' + str(number) + '-atomic-write.tmp')
        for relative, digest in plan['outputs'].items():
            target = destination / relative
            source = folder / relative
            assert sha(target.read_bytes()) == plan['previous_outputs'][target.relative_to(ROOT).as_posix()]
            if target.read_bytes() != source.read_bytes():
                shutil.copyfile(source, pending)
                assert sha(pending.read_bytes()) == digest
                pending.replace(target)
        previous = json.loads(previous_raw)
        outputs = []
        for entry in previous['outputs']:
            relative = (ROOT / entry['path']).relative_to(destination).as_posix()
            outputs.append(dict(path=entry['path'], sha256=plan['outputs'][relative],
                                meta_sha256=plan['outputs'][relative + '.meta']))
        exported = []
        native_prefix = '.tools/source-packages/current/native-conversion/native-export/ExportedProject/Assets/'
        for entry in previous['exported_inputs']:
            name = native_prefix + entry['path']
            if name in plan['native_inputs']:
                exported.append(dict(path=entry['path'], sha256=plan['native_inputs'][name],
                                     meta_sha256=plan['native_inputs'][name + '.meta']))
        packed = {key: {field: value for field, value in graph['objects'][key]['packed_atlas'].items() if field != 'fields'}
                  for key in plan['bindings'] if 'packed_atlas' in graph['objects'][key]}
        result = dict(format=1, manifest=plan['manifest'], mapClassId=number,
            apk_sha256=plan['apk_sha256'], asset_manifest_sha256=plan['asset_manifest_sha256'],
            outputs=outputs, textures=plan['textures'], script_bindings=plan['script_bindings'],
            roots=previous['roots'], exported_inputs=exported, sources=plan['sources'], packed_atlases=packed,
            bindings=plan['bindings'], counts=dict(chunks=len(graph['roots'][str(number)]['chunks']),
                assets=len(outputs), textures=len(plan['textures'])),
            source_graph=dict(sha256=plan['graph_sha256'], extractor_sha256=graph['extractor_sha256']),
            inputs={**plan['inputs'], **{path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in tools}},
            native_inputs=plan['native_inputs'], format_compatibility=compatibility[str(number)],
            validation_policy='Unchanged import formats: direct replacement without redundant runtime validation.',
            replacement=dict(previous_receipt_sha256=plan['previous_receipt_sha256'],
                baseline_commit=plan['baseline_commit'], committed_baseline_differences=plan['committed_baseline_differences']),
            decoder=decoder_info,
            operation=plan['operation'])
        temporary = work / f'current-map{number}-native-terrain-source-manifest.json'
        temporary.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
        assert receipt.read_bytes() == previous_raw
        temporary.replace(receipt)
        print('Installed exact current terrain:', number, len(outputs), 'assets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
