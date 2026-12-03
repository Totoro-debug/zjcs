"""Retire verified old-only native assets while retaining shared dependency closures."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource



def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def retire(work, *, receipt, destination, tag="home-native"):
    work = work.resolve()
    assert Path(tag).name == tag and tag not in ('', '.', '..')
    assert receipt.resolve().is_relative_to(ROOT / 'assets/reference')
    assert destination.resolve().is_relative_to(ROOT / 'unity/Assets')
    assert work.parent == ROOT / 'output/validation' and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    before = receipt.read_bytes()
    proof = json.loads(before)
    assert proof['manifest'] == OfficialSource().version
    previous = proof.get('retained_previous_outputs', {})
    candidates = {}
    folders = {}
    for relative, digest in previous.items():
        path = ROOT / relative
        assert (path.resolve().is_relative_to(destination.resolve()) or path == Path(str(destination) + ".meta")) and not path.is_symlink(), relative
        assert sha(path.read_bytes()) == digest, relative
        if relative.endswith('.meta') and Path(str(path)[:-5]).is_dir():
            folders[relative] = digest
        else:
            candidates[relative] = digest
    tokens = {}
    for relative in candidates:
        if not relative.endswith('.meta'):
            meta = relative + '.meta'
            assert meta in candidates, relative
            match = re.search(rb'(?m)^guid: ([0-9a-f]{32})\r?$', (ROOT / meta).read_bytes())
            assert match, meta
            tokens[match[1].decode()] = relative
    patterns = dict(tokens)
    for relative in tokens.values():
        patterns[relative.removeprefix('unity/')] = relative
        resource = relative.split('/Resources/', 1)
        if len(resource) == 2:
            patterns[resource[1].rsplit('.', 1)[0]] = relative
    pattern_file = work / ('previous-' + tag + '-reference-patterns.txt')
    pattern_file.write_text('\n'.join(patterns) + '\n', 'utf8', newline='\n')
    if patterns:
        command = ['rg', '-l', '-F', '-f', str(pattern_file), '--threads', '2']
        for extension in ('asset', 'prefab', 'unity', 'mat', 'controller', 'overrideController', 'cs', 'json', 'txt', 'meta'):
            command += ['-g', '*.' + extension]
        command += ['unity/Assets']
        scan = subprocess.run(command, cwd=ROOT, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        assert scan.returncode in (0, 1), scan.stderr
        matched = [Path(line).as_posix() for line in scan.stdout.decode().splitlines()]
    else:
        matched = []
    roots = {}
    edges = {}
    for relative in matched:
        raw = (ROOT / relative).read_bytes()
        owner = relative
        if relative.endswith('.meta'):
            owner = relative.removesuffix('.meta')
            raw = re.sub(rb'(?m)^guid: [0-9a-f]{32}\r?$', b'', raw)
        targets = {target for token, target in patterns.items() if token.encode() in raw}
        if owner in candidates:
            edges.setdefault(owner, set()).update(targets)
        else:
            for target in targets:
                roots.setdefault(target, []).append(relative)
    retained = set(roots)
    pending = list(retained)
    while pending:
        for target in edges.get(pending.pop(), set()):
            if target not in retained:
                retained.add(target)
                pending.append(target)
    kept = {name: digest for name, digest in candidates.items()
            if name in retained or name.removesuffix('.meta') in retained}
    removed = {name: digest for name, digest in candidates.items() if name not in kept}
    # Complete every precondition before the first deletion; never remove a shared input.
    assert receipt.read_bytes() == before
    for relative, digest in candidates.items():
        assert sha((ROOT / relative).read_bytes()) == digest, relative
    generator = Path(__file__).relative_to(ROOT).as_posix()
    generator_hash = sha(Path(__file__).read_bytes())
    for relative in removed:
        (ROOT / relative).unlink()
    for relative, digest in sorted(list(folders.items()), key=lambda row: len(row[0]), reverse=True):
        meta = ROOT / relative
        folder = Path(str(meta)[:-5])
        if folder.is_dir() and not any(folder.iterdir()):
            assert sha(meta.read_bytes()) == digest, relative
            folder.rmdir()
            meta.unlink()
            removed[relative] = folders.pop(relative)
    proof['retired_previous_outputs'] = {**proof.get('retired_previous_outputs', {}), **removed}
    proof['retained_previous_outputs'] = {**folders, **kept}
    proof['previous_output_references'] = roots
    proof['inputs'][generator] = generator_hash
    proof['retirement_scope'] = 'Verified old-only payloads and metadata; retained external reference roots and their full candidate dependency closure.'
    encoded = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    temporary = work / ('retired-' + tag + '-source-manifest.json')
    temporary.write_bytes(encoded)
    assert receipt.read_bytes() == before
    temporary.replace(receipt)
    print('Retired native asset files:', len(removed), '; retained shared files:', len(kept), '; folder metadata:', len(folders), flush=True)
    return proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--tag', default='home-native')
    args = parser.parse_args()
    retire(args.work, receipt=args.receipt.resolve(), destination=args.destination.resolve(), tag=args.tag)
