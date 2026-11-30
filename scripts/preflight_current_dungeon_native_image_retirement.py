"""Check which old native texture pages become unreferenced after exact Sprite rebinding."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_native_images import LEGACY, GUID


def preflight(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-native-images'
    source_path = folder / 'source-manifest.json'
    source = json.loads(source_path.read_bytes())
    known = {}
    for meta in LEGACY.rglob('*.meta'):
        match = GUID.search(meta.read_text('utf-8-sig'))
        path = Path(str(meta)[:-5])
        if match and path.is_file():
            known[match[1]] = path
    dependencies = {guid for row in source['mappings'].values()
        for guid in re.findall(rb'guid:\s*([0-9a-f]{32})', (ROOT / row['previous']['path']).read_bytes())}
    candidates = {guid: known[guid] for raw in dependencies if (guid := raw.decode()) in known}
    if any(path.suffix != '.png' for path in candidates.values()):
        raise ValueError('Review native Sprite dependencies outside texture pages')
    patterns = folder / 'old-texture-guids.txt'
    patterns.write_text('\n'.join(sorted(candidates)) + '\n', encoding='ascii')
    command = ['rg', '--files-with-matches', '--text', '--fixed-strings', '--file', str(patterns), 'unity/Assets']
    for suffix in ('prefab', 'asset', 'mat', 'controller', 'anim', 'meta', 'json', 'cs', 'playable', 'overrideController', 'unity'):
        command += ['-g', '*.' + suffix]
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.decode('utf-8', 'replace'))
    removed = {row[key]['path'] for row in source['mappings'].values() for key in ('previous', 'metadata')}
    staged = {row['path']: row for row in source['outputs']}
    referenced = {key: [] for key in candidates}
    for relative in sorted(set(row.replace('\\', '/') for row in result.stdout.decode().splitlines())):
        if relative in removed:
            continue
        path = ROOT / relative
        if relative in staged:
            row = staged[relative]
            if identity(path) != row['previous'] or identity(ROOT / row['staged']['path']) != row['staged']:
                raise ValueError('Changed staged native consumer: ' + relative)
            raw = (ROOT / row['staged']['path']).read_bytes()
        else:
            raw = path.read_bytes()
        for guid, texture in candidates.items():
            if relative == texture.relative_to(ROOT).as_posix() + '.meta':
                # Ignore only the metadata's own GUID declaration.
                filtered = re.sub(rb'(?m)^guid: ' + guid.encode() + rb'\r?$', b'', raw)
            else:
                filtered = raw
            if guid.encode() in filtered:
                referenced[guid].append(identity(path))
    unused = [dict(guid=guid, image=identity(path), metadata=identity(Path(str(path) + '.meta')))
        for guid, path in sorted(candidates.items()) if not referenced[guid]]
    proof = dict(generator=identity(Path(__file__).resolve()), source=identity(source_path),
        candidates=len(candidates), unused=unused, retained={guid: rows for guid, rows in referenced.items() if rows},
        scope='Full Unity serialized/text consumer search after the staged Sprite substitutions. '
              'Only texture pages with no remaining consumer are eligible for deletion; shared pages remain installed.')
    (folder / 'texture-retirement.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf-8')
    print('Unreferenced old texture pages:', len(unused), '/', len(candidates), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    preflight(parser.parse_args().work.resolve())
