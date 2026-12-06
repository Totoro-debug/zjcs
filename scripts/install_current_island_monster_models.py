"""Install verified staged monster models with one shared GUID collision scan."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from home_native_assets import install_staged_assets
from prepare_current_world_monster_model import destination, encoded, receipt, sha, staged, verify, workspace


def install(work, monsters):
    work = workspace(work)
    if len(monsters) != len(set(monsters)) or not monsters: raise ValueError('Select distinct original monster IDs')
    combined = work / 'island-native-monsters-install'
    combined.mkdir(exist_ok=True)
    proofs, outputs, previous = {}, {}, {}
    for monster in monsters:
        proof = json.loads((work / receipt(monster).name).read_bytes())
        verify(proof, monster); proofs[monster] = proof
        for relative, digest in proof['staged_outputs'].items():
            source = staged(work, monster) / relative
            if sha(source.read_bytes()) != digest: raise ValueError('Changed staged model: ' + str(source))
            target = combined / str(monster) / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target); outputs[target.relative_to(combined).as_posix()] = digest
        if receipt(monster).exists(): previous.update(json.loads(receipt(monster).read_bytes())['outputs'])
    root = destination(monsters[0]).parent
    installed = install_staged_assets(work, combined, outputs, root, 'current-island-monster-models', previous_outputs=previous)
    for monster, proof in proofs.items():
        base = destination(monster).relative_to(ROOT).as_posix()
        proof.pop('staged_outputs')
        proof['outputs'] = {path: digest for path, digest in installed.items() if path.startswith(base + '/') or path == base + '.meta'}
        proof['inputs'][Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
        receipt(monster).write_text(encoded(proof), 'utf8', newline='\n')
    print('Installed verified original monster models:', ', '.join(map(str, monsters)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--monsters', type=int, nargs='+', required=True)
    args = parser.parse_args(); install(args.workspace, args.monsters)
