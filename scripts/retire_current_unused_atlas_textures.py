"""Retire only old Home atlas carriers left unreferenced after Sprite updates."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from home_native_output_retirement import retire
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_remaining_native_textures import native_records

PREVIOUS = 'assets/reference/current-remaining-native-textures-source-manifest.json'
RECEIPT = 'assets/reference/current-unused-home-atlas-retirement-source-manifest.json'
ROOTS = (
    'unity/Assets/Official/Home/Cart/Native/Converted/',
    'unity/Assets/Official/Home/FruitTree/Native/Converted/',
    'unity/Assets/Official/Home/StorageBox/Native/Converted/',
    'unity/Assets/Official/Home/UI/CartWindows/Converted/',
)


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    before = (ROOT / PREVIOUS).read_bytes()
    previous = json.loads(before)
    assert previous['manifest'] == source.version and previous['apk_sha256'] == source.apk_sha256
    revision = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', PREVIOUS], cwd=ROOT).decode().strip()
    snapshot = subprocess.check_output(['git', 'show', revision + ':' + PREVIOUS], cwd=ROOT)
    assert sha(snapshot) == sha(before), 'Pin the exact committed pre-retirement source record'
    selected = json.loads((work / 'resource-source-selection.json').read_bytes())
    historical = {row['path']: row for row in selected['remaining']}
    targets = [row['path'] for row in previous['pending'] if row['path'].startswith(ROOTS)]
    assert len(targets) == 8 and len(set(targets)) == 8
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, old_outputs, candidates, documents = {}, {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent retirement input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    for path in targets:
        assert path in historical and '/Resources/' not in path
        target = ROOT / path
        assert target.resolve().is_relative_to(ROOT / 'unity/Assets/Official/Home') and not target.is_symlink()
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == historical[path]['sha256']
        assert sha(raw) == previous['inputs'][path] and sha(meta) == previous['inputs'][path + '.meta']
        assert re.findall(rb'(?m)^--- !u!(\d+) &-?\d+', raw) == [b'28']
        name = re.search(rb'(?m)^  m_Name: (.*?)\r?$', raw)[1].decode()
        assert re.fullmatch(r'sactx-[01]-\d+x\d+-ASTC 6x6-Common_Atlas-[0-9a-f]{8}', name)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        mappings = []
        for row in historical[path]['historical']:
            receipt_path = row['receipt']
            if receipt_path not in documents:
                document = json.loads(read(receipt_path))
                documents[receipt_path] = document, list(native_records(document))
            document, objects = documents[receipt_path]
            installed = [r for r in records(document) if r[0] == path and r[1] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}]
            if not installed:
                continue
            matched = [r for r in objects if r['record'].get('guid') == guid]
            matched = matched or [r for r in objects if any(Path(p).name == Path(path).name for p in r['paths'])]
            for value in matched:
                if value['record'].get('type') == 'Texture2D':
                    mappings.append(dict(source=value['record']['source'], object_sha256=value['sha256'],
                        receipt=receipt_path, object_pointer=value['pointer'], installed_output_pointers=[r[3] for r in installed]))
        assert len({(r['source']['bundle'], r['source']['path_id'], r['object_sha256']) for r in mappings}) == 1, path
        old_outputs[path], old_outputs[path + '.meta'] = sha(raw), sha(meta)
        inputs.pop(path)
        inputs.pop(path + '.meta')
        candidates.append(dict(path=path, previous_sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
            installed_loading_alias=name, historical_mappings=mappings,
            reason='Current texture recovery identified removed or reassigned atlas pages; the old installed carrier has no remaining consumer.'))
    for path in ('official-source.json', 'scripts/home_native_output_retirement.py',
                 'scripts/inventory_resource_source_versions.py', 'scripts/refresh_current_remaining_native_textures.py'):
        read(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        basis=dict(path=PREVIOUS, sha256=sha(before), git_revision=revision), candidates=candidates,
        retained_previous_outputs=old_outputs,
        operation='Retire only the eight authenticated old Common atlas carriers outside Resources in the existing Home modules. Reuse the shared retirement reference scan over Unity assets, metadata, scripts and serialized paths; retain any still-referenced carrier and its dependencies. Keep source hashes and identities only, without backing up old payloads or converting unused replacements.')
    assert (ROOT / PREVIOUS).read_bytes() == before
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Prepared old atlas retirement candidates:', len(candidates), flush=True)


def install(work):
    source = OfficialSource()
    receipt = ROOT / RECEIPT
    before = receipt.read_bytes()
    proof = json.loads(before)
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    parent_raw = (ROOT / PREVIOUS).read_bytes()
    assert sha(parent_raw) == proof['basis']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in proof['retained_previous_outputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    result = retire(work, receipt=receipt, destination=ROOT / 'unity/Assets/Official/Home', tag='unused-home-atlases')
    retired = result['retired_previous_outputs']
    parent = json.loads(parent_raw)
    removed_paths = {r['path'] for r in result['candidates'] if r['path'] in retired}
    parent['pending'] = [r for r in parent['pending'] if r['path'] not in removed_paths]
    retired_inputs = parent.setdefault('historical_retired_texture_inputs', {})
    for path, digest in retired.items():
        assert parent['inputs'].pop(path) == digest
        retired_inputs[path] = digest
    parent['inputs'][RECEIPT] = sha(receipt.read_bytes())
    parent['inputs'][Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    parent['unused_atlas_retirement'] = dict(path=RECEIPT, sha256=sha(receipt.read_bytes()), retired_texture_paths=sorted(removed_paths))
    assert (ROOT / PREVIOUS).read_bytes() == parent_raw
    (ROOT / PREVIOUS).write_bytes(encode(parent))
    print('Retired unused old texture carriers:', len(removed_paths), 'remaining texture recovery:', len(parent['pending']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.work.resolve())
