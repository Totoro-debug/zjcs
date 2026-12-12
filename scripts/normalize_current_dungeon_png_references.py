"""Reuse the verified PNG pointer adapter for the remaining current dungeon Sprites."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import subprocess

import normalize_current_png_texture_references as shared
from native_texture_reference_types import normalize
from official_apk import ROOT
from official_source import OfficialSource

SOURCE = 'assets/reference/current-dungeon-png-reference-inputs-source-manifest.json'
RECEIPT = 'assets/reference/current-dungeon-png-texture-references-source-manifest.json'
PARENTS = ('assets/reference/current-existing-sprites-source-manifest.json',
           'assets/reference/current-additional-dungeon-sprites-source-manifest.json')
PNGS = 'assets/reference/current-dungeon-sprite-pngs-source-manifest.json'


def collect():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected current native Sprite source')
    destination = ROOT / SOURCE
    if destination.exists():
        raise ValueError('Preserve an existing input selection')
    inputs = {}

    def read(name):
        raw = (ROOT / name).read_bytes()
        inputs[name] = shared.sha(raw)
        value = json.loads(raw)
        if value['manifest'] != source.version or value['apk_sha256'] != source.apk_sha256:
            raise ValueError('Current Sprite source differs: ' + name)
        return value

    parents = [read(name) for name in PARENTS]
    updated_pngs = {row['path']: row for row in read(PNGS)['outputs']}
    textures = {}
    for parent in parents:
        for row in parent['textures']:
            if row['path'].lower().endswith('.png'):
                if row['guid'] in textures and textures[row['guid']]['path'] != row['path']:
                    raise ValueError('Ambiguous TextureImporter GUID')
                textures[row['guid']] = row
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    sprites, used = [], set()
    for parent_name, parent in zip(PARENTS, parents):
        for index, row in enumerate(parent['sprites']):
            path = row['path']
            if not path.startswith('unity/Assets/Official/Dungeons/'):
                continue
            raw = (ROOT / path).read_bytes()
            _, changes = normalize(raw, textures)
            if not changes:
                continue
            if path in dirty or path + '.meta' in dirty:
                raise ValueError('Preserve a concurrent Sprite edit: ' + path)
            if shared.sha(raw) != row['sha256'] or shared.sha((ROOT / (path + '.meta')).read_bytes()) != row['meta_sha256']:
                raise ValueError('Current native Sprite differs: ' + path)
            sprites.append(dict(row, input_receipt=parent_name, input_index=index))
            used.update(change['guid'] for change in changes)
    selected_textures = []
    for guid in sorted(used):
        row = dict(textures[guid])
        path = row['path']
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        if path in dirty or path + '.meta' in dirty:
            raise ValueError('Preserve a concurrent PNG edit: ' + path)
        if shared.sha(meta) != row['meta_sha256'] or re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() != guid:
            raise ValueError('Current native PNG metadata differs: ' + path)
        if shared.sha(raw) != row['sha256']:
            update = updated_pngs[path]
            if (shared.sha(raw) != update['sha256'] or shared.sha(meta) != update['meta_sha256']
                    or update['object_sha256'] != row['object_sha256']
                    or update['source']['bundle'] != row['source']['bundle']
                    or update['source']['path_id'] != row['source']['path_id']):
                raise ValueError('Resolve the current native PNG payload: ' + path)
            row.update(sha256=update['sha256'], png_refresh_receipt=PNGS)
        selected_textures.append(row)
    if not sprites or not selected_textures:
        raise ValueError('No remaining current dungeon PNG reference mismatch was found')
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = shared.sha(Path(__file__).read_bytes())
    for name, digest in inputs.items():
        if shared.sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Input selection changed: ' + name)
    destination.write_bytes(shared.encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, sprites=sprites, textures=selected_textures,
        operation='Select only recorded current dungeon native Sprites whose verified PNG TextureImporter pointers still use serialized-asset type 2. Retain the complete original source rows and actual current PNG refresh provenance.')))
    print('Selected remaining native PNG bindings:', len(sprites), 'Sprites;', len(selected_textures), 'textures')


def stage(work):
    shared.stage(work)
    folder = work / 'png-reference-bindings'
    fixture = (ROOT / 'scripts/fixtures/current_png_texture_reference_validation.cs').read_bytes()
    old = b'if(plan.sprites[i].path.EndsWith('
    if fixture.count(old) != 1:
        raise ValueError('Review the shared representative-render selection')
    fixture = fixture.replace(old, b'if(i==0 || plan.sprites[i].path.EndsWith(', 1)
    (folder / 'validation.cs').write_bytes(fixture)
    plan = json.loads((folder / 'plan.json').read_bytes())
    plan['validation_fixture_sha256'] = shared.sha(fixture)
    (folder / 'plan.json').write_bytes(shared.encode(plan))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    for action in ('collect', 'stage', 'install', 'verify'):
        mode.add_argument('--' + action, action='store_true')
    args = parser.parse_args()
    shared.SOURCE, shared.RECEIPT = SOURCE, RECEIPT
    shared.TOOLS = (*shared.TOOLS, Path(__file__).relative_to(ROOT).as_posix())
    if args.collect:
        collect()
    elif args.verify:
        shared.verify()
    else:
        if args.work is None:
            parser.error('--work is required')
        stage(args.work) if args.stage else shared.install(args.work)


if __name__ == '__main__':
    main()
