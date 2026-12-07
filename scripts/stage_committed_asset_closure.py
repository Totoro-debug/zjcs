"""Populate an owned Unity validation clone from a committed asset reference closure."""
import hashlib
import json
from pathlib import Path
import posixpath
import re
import subprocess

from official_apk import ROOT
from committed_unity_snapshot import reuse_lfs_payload


def blobs(head, paths, objects=None):
    if not paths: return {}
    output = subprocess.check_output(['git', 'cat-file', '--batch'], cwd=ROOT,
        input=''.join((objects[path] if objects else head + ':' + path) + '\n' for path in paths).encode())
    result, offset = {}, 0
    for path in paths:
        end = output.index(b'\n', offset)
        header = output[offset:end].split()
        if len(header) != 3 or header[1] != b'blob': raise ValueError('Expected committed asset: ' + path)
        size = int(header[2]); offset = end + 1
        result[path] = output[offset:offset + size]; offset += size + 1
    if offset != len(output): raise ValueError('Unexpected committed asset stream')
    return result


def stage(work, head, roots):
    work = Path(work).resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    lock = project / 'Temp/UnityLockfile'
    if lock.exists():
        with lock.open('r+b'): pass
    head = subprocess.check_output(['git', 'rev-parse', head + '^{commit}'], cwd=ROOT).decode().strip()
    cache = work / ('asset-guid-index-' + head + '.json')
    if cache.exists(): index = json.loads(cache.read_bytes())
    else:
        rows = subprocess.check_output(['git', 'ls-tree', '-rz', head, 'unity/Assets'], cwd=ROOT).split(b'\0')
        objects = {}
        for row in rows:
            if not row: continue
            info, path = row.split(b'\t', 1)
            if info.split()[1] == b'blob': objects[path.decode()] = info.split()[2].decode()
        index = {}
        metas = [path for path in objects if path.endswith('.meta') and path[:-5] in objects]
        print('Indexing committed asset GUIDs:', len(metas), 'metadata blobs', flush=True)
        for path, raw in blobs(head, metas, objects).items():
            match = re.search(rb'^guid: ([a-f0-9]{32})\r?$', raw, re.M)
            if not match: raise ValueError('Missing committed asset GUID: ' + path)
            token = match[1].decode()
            if token in index: raise ValueError('Duplicate committed asset GUID: ' + token)
            index[token] = path[:-5]
        cache.write_text(json.dumps(index, sort_keys=True), 'utf8')
    assets = set(index.values())
    resources = {}
    for path in assets:
        _, directory, address = path.rpartition('/Resources/')
        if directory:
            address = posixpath.splitext(address)[0]
            resources.setdefault(address, set()).add(path)
    pending, visited, unresolved, outputs = set(roots), set(), set(), {}
    while pending:
        selected = sorted(pending - visited); pending.clear()
        if not selected: break
        for path, raw in blobs(head, selected).items():
            if not path.startswith('unity/Assets/') or '..' in Path(path).parts:
                raise ValueError('Asset is outside the committed Unity project: ' + path)
            target = project / path.removeprefix('unity/')
            if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
                pointer = raw
                for candidate in (target, ROOT / path):
                    if reuse_lfs_payload(candidate, pointer):
                        raw = candidate.read_bytes()
                        fields = dict(line.split(b' ', 1) for line in pointer.splitlines())
                        if fields[b'oid'] != ('sha256:' + hashlib.sha256(raw).hexdigest()).encode():
                            raise RuntimeError('LFS payload changed during staging: ' + str(candidate))
                        break
                else:
                    raw = subprocess.check_output(['git', 'lfs', 'smudge'], cwd=ROOT, input=pointer)
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256(raw).hexdigest()
            if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                target.write_bytes(raw)
            outputs[path] = digest; visited.add(path)
            if not path.endswith('.meta'): pending.add(path + '.meta')
            if path.endswith(('.shader', '.compute', '.cginc', '.hlsl', '.glslinc')):
                # Shader includes are textual references, not serialized GUIDs.
                # Engine/package headers remain supplied by the existing project.
                for include in re.findall(rb'(?m)^\s*#\s*include(?:_with_pragmas)?\s*["<]([^">]+)[">]', raw):
                    include = include.decode('utf8').replace('\\', '/')
                    dependency = posixpath.normpath('unity/' + include if include.startswith('Assets/')
                        else posixpath.join(posixpath.dirname(path), include))
                    if dependency in assets: pending.add(dependency)
            if path.endswith(('.asset', '.prefab', '.mat', '.controller', '.anim', '.playable')):
                # Native texture catalogs pair original GUIDs with Resources
                # addresses. Those original GUIDs are not Unity metadata GUIDs.
                for match in re.finditer(rb'Guid:\s*[a-f0-9]{32},?\s+Resource:\s*([^\r\n}]+)', raw):
                    previous = raw[match.start() - 1:match.start()] if match.start() else b''
                    if previous.isalnum() or previous == b'_': continue
                    address = match[1].decode('utf8').strip()
                    if address.startswith('"'):
                        address = json.loads(address)
                    elif address.startswith("'") and address.endswith("'"):
                        address = address[1:-1].replace("''", "'")
                    pending.update(resources.get(address, ()))
                # Keep the literal prefix available to Python's fast search;
                # a leading word-boundary assertion scans huge texture hex
                # payloads byte by byte. Preserve the original ASCII boundary.
                for match in re.finditer(rb'guid:\s*([a-f0-9]{32})', raw):
                    previous = raw[match.start() - 1:match.start()] if match.start() else b''
                    if previous.isalnum() or previous == b'_': continue
                    token = match[1].decode()
                    if token in index: pending.add(index[token])
                    elif not token.startswith('0000000000000000'): unresolved.add(token)
    print('Staged committed asset closure:', len(outputs), 'files;', len(unresolved), 'unmapped GUIDs', flush=True)
    return outputs
