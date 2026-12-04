"""Stage reversible importer-type corrections for the selected current PNG-backed sprites."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from official_source import OfficialSource
from official_apk import ROOT
from native_texture_reference_types import normalize, restore

SOURCE = 'assets/reference/current-png-backed-sprites-source-manifest.json'
RECEIPT = 'assets/reference/current-png-texture-references-source-manifest.json'
TOOLS = ('scripts/native_texture_reference_types.py', 'scripts/normalize_current_png_texture_references.py',
         'scripts/fixtures/current_png_texture_reference_validation.cs')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8')


def owned(work):
    work = work.resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    for path in (work, *work.parents):
        if os.lstat(path).st_file_attributes & 0x400:
            raise ValueError('Linked validation paths are not allowed')
        if path == ROOT:
            break
    return work


def stage(work):
    work = owned(work)
    folder = work / 'png-reference-bindings'
    if folder.exists():
        raise ValueError('Preserve an existing staged normalization')
    source = OfficialSource()
    original = (ROOT / SOURCE).read_bytes()
    proof = json.loads(original)
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected fixed-source sprite receipt')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    textures, inputs, guids = [], {SOURCE: sha(original)}, set()
    for index, row in enumerate(proof['textures']):
        path = row['path']
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        if sha(raw) != row['sha256'] or sha(meta) != row['meta_sha256']:
            raise ValueError('The selected native PNG changed: ' + path)
        if path in dirty or path + '.meta' in dirty:
            raise ValueError('Preserve a concurrent native PNG edit: ' + path)
        if not path.lower().endswith('.png') or b'\nTextureImporter:' not in meta or re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() != row['guid']:
            raise ValueError('Resolve the actual selected TextureImporter identity: ' + path)
        guids.add(row['guid'])
        inputs[path], inputs[path + '.meta'] = sha(raw), sha(meta)
        textures.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), guid=row['guid'], source_index=index))
    pending, sprites = {}, []
    for index, row in enumerate(proof['sprites']):
        path = row['path']
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        if path in dirty or path + '.meta' in dirty:
            raise ValueError('Preserve a concurrent native Sprite edit: ' + path)
        if sha(raw) != row['sha256'] or sha(meta) != row['meta_sha256'] or b'--- !u!213 ' not in raw:
            raise ValueError('The selected native Sprite changed: ' + path)
        output, changes = normalize(raw, guids)
        if not changes or restore(output, changes) != raw:
            raise ValueError('Review the native Sprite texture pointer: ' + path)
        pending[path] = output
        inputs[path + '.meta'] = sha(meta)
        sprites.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(output), meta_sha256=sha(meta), changes=changes, source_index=index))
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, source_receipt=SOURCE,
        tools={name:sha((ROOT/name).read_bytes()) for name in TOOLS}, inputs=inputs, sprites=sprites, textures=textures,
        operation='Correct only Texture2D pointer type bytes for verified TextureImporter GUIDs; preserve complete geometry, texture data, metadata and original source receipts.')
    for name, output in pending.items():
        path = folder / 'staged' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(output)
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged native texture reference corrections:', len(sprites), 'Sprites and', len(textures), 'verified PNG dependencies')


def validate_inputs(plan):
    source = OfficialSource()
    if plan['manifest'] != source.version or plan['apk_sha256'] != source.apk_sha256:
        raise ValueError('Normalization source identity differs')
    for name, digest in {**plan['inputs'], **plan['tools']}.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Normalization input changed: ' + name)


def install(work):
    work = owned(work)
    folder = work / 'png-reference-bindings'
    plan_raw = (folder / 'plan.json').read_bytes()
    plan = json.loads(plan_raw)
    validate_inputs(plan)
    result_raw = (work / 'png-reference-runtime-result.json').read_bytes()
    result = json.loads(result_raw)
    if not result['passed'] or result['plan_sha256'] != sha(plan_raw) or result['sprites'] != len(plan['sprites']) or result['textures'] != len(plan['textures']):
        raise ValueError('The exact staged normalization requires actual Unity and Windows-bundle validation')
    receipt_path = ROOT / RECEIPT
    if receipt_path.exists():
        raise ValueError('Preserve the existing normalization receipt')
    for row in plan['sprites']:
        raw = (ROOT / row['path']).read_bytes()
        output = (folder / 'staged' / row['path']).read_bytes()
        if sha(raw) != row['previous_sha256'] or sha(output) != row['sha256'] or restore(output, row['changes']) != raw:
            raise ValueError('The normalized Sprite or source changed: ' + row['path'])
    backup = folder / 'backup'
    snapshots = []
    for row in plan['sprites']:
        raw = (ROOT / row['path']).read_bytes()
        if sha(raw) != row['previous_sha256']:
            raise ValueError('Preserve the changed native Sprite before installation: ' + row['path'])
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != raw:
            raise ValueError('Preserve the existing native Sprite snapshot')
        target.write_bytes(raw)
        snapshots.append(dict(path=row['path'], sha256=sha(target.read_bytes())))
    (backup / 'snapshot.json').write_bytes(encode(dict(files=snapshots)))
    for row in plan['sprites']:
        path = ROOT / row['path']
        temporary = path.with_name(path.name + '.texture-reference.tmp')
        temporary.write_bytes((folder / 'staged' / row['path']).read_bytes())
        temporary.replace(path)
    plan['validation'] = dict(scope='Actual Unity Sprite loads, complete Windows bundle reloads and representative native Sprite rendering.', result_sha256=sha(result_raw))
    receipt_path.write_bytes(encode(plan))
    verify()


def verify():
    plan = json.loads((ROOT / RECEIPT).read_bytes())
    validate_inputs(plan)
    original = json.loads((ROOT / SOURCE).read_bytes())
    for row in plan['sprites']:
        raw = (ROOT / row['path']).read_bytes()
        if sha(raw) != row['sha256'] or sha(restore(raw, row['changes'])) != row['previous_sha256'] or original['sprites'][row['source_index']]['sha256'] != row['previous_sha256']:
            raise ValueError('The normalized native Sprite differs: ' + row['path'])
    print('Verified exact reversible imported-texture pointer normalization.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--stage', action='store_true')
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if not args.verify and args.work is None:
        parser.error('--work is required for staging and installation')
    verify() if args.verify else install(args.work) if args.install else stage(args.work)


if __name__ == '__main__':
    main()
