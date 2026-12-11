"""Remove a retired directory name while retaining authenticated current payloads and GUIDs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import sha, records


def relocate(work, selection_path, old_prefix, new_prefix, revision, supplemental):
    assert work.parent == ROOT / 'output/validation'
    old_prefix, new_prefix = old_prefix.rstrip('/') + '/', new_prefix.rstrip('/') + '/'
    source = OfficialSource()
    old_root, new_root = (ROOT / old_prefix).resolve(), (ROOT / new_prefix).resolve()
    assert old_root.is_relative_to(ROOT / 'unity/Assets') and new_root.is_relative_to(ROOT / 'unity/Assets')
    assert old_root.is_dir() and not new_root.exists()
    assert not new_root.with_name(new_root.name + '.meta').exists()
    work.mkdir(exist_ok=True)
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')) - {''}
    files = sorted(p for p in tracked if p.startswith(old_prefix) and (ROOT / p).is_file())
    assert files and not any(p in dirty for p in files)
    assert {p.relative_to(ROOT).as_posix() for p in old_root.rglob('*') if p.is_file()} == set(files)
    receipts, proofs = {}, {}

    def receipt(path):
        if path not in receipts:
            raw = subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)
            if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
                oid = re.search(rb'(?m)^oid sha256:([a-f0-9]{64})', raw)[1].decode()
                raw = (ROOT / '.git/lfs/objects' / oid[:2] / oid[2:4] / oid).read_bytes()
                assert sha(raw) == oid
            document = json.loads(raw)
            assert document['manifest'] == source.version
            assert document.get('apk_sha256', source.apk_sha256) == source.apk_sha256
            receipts[path] = (document, sha(raw))
        return receipts[path][0]

    for row in selection['covered']:
        if not row['path'].startswith(old_prefix):
            continue
        for proof in row['proofs']:
            document = receipt(proof['receipt'])
            if any(p == row['path'] and digest == proof['sha256'] and version == source.version
                   for p, digest, version, _, _ in records(document)):
                proofs[row['path']] = dict(proof)
                break
    for path in supplemental:
        document = receipt(path)
        for p, digest, version, pointer, meta in records(document):
            if p.startswith(old_prefix) and version == source.version:
                proofs[p] = dict(receipt=path, pointer=pointer, sha256=digest, meta_sha256=meta)
    outputs, move_files = [], []
    for path in files:
        raw = (ROOT / path).read_bytes()
        target = new_prefix + path[len(old_prefix):]
        move_files.append(dict(path=target, sha256=sha(raw)))
        if path.endswith('.meta'):
            continue
        proof = proofs[path]
        assert proof['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        metadata = (ROOT / (path + '.meta')).read_bytes()
        if proof.get('meta_sha256'):
            assert sha(metadata) == proof['meta_sha256']
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode()
        outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(metadata), guid=guid,
            current_input=dict(receipt=proof['receipt'], revision=revision,
                receipt_sha256=receipts[proof['receipt']][1], pointer=proof['pointer'], sha256=proof['sha256']),
            format_changed=False))
    old_meta = old_root.with_name(old_root.name + '.meta')
    assert old_meta.is_file() and old_meta.relative_to(ROOT).as_posix() not in dirty
    root_meta = old_meta.read_bytes()
    # Relocation removes the retired path. Only existing current resource files
    # are installed at the stable location; payloads and metadata are unchanged.
    old_root.rename(new_root)
    old_meta.rename(new_root.with_name(new_root.name + '.meta'))
    assert not old_root.exists() and not old_meta.exists()
    for row in move_files:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert new_root.with_name(new_root.name + '.meta').read_bytes() == root_meta
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, outputs=outputs,
        generator_sha256=sha(Path(__file__).read_bytes()),
        operation='Install only authenticated existing current resources under a stable directory. Remove the retired directory path; preserve every resource byte, metadata byte, Unity GUID and serialized reference. Current payload identities derive from current source receipts in Git, with complete snapshot hashes. This directory relocation changes no resource format and requires no format-conversion runtime validation; no unused resources are converted.')
    target_receipt = ROOT / 'assets/reference/dungeon-ui/current-native-resource-directory-source-manifest.json'
    assert not target_receipt.exists()
    target_receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    owned = files + [old_meta.relative_to(ROOT).as_posix()] + [r['path'] for r in move_files]
    owned += [new_root.with_name(new_root.name + '.meta').relative_to(ROOT).as_posix(), target_receipt.relative_to(ROOT).as_posix()]
    (work / 'own-paths.nul').write_bytes(('\0'.join(owned) + '\0').encode())
    print('Relocated authenticated current resources:', len(outputs), 'files including metadata:', len(move_files), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--old-prefix', required=True)
    parser.add_argument('--new-prefix', required=True)
    parser.add_argument('--receipt-revision', required=True)
    parser.add_argument('--supplemental-receipts', nargs='*', default=[])
    args = parser.parse_args()
    relocate(args.work.resolve(), args.selection.resolve(), args.old_prefix, args.new_prefix,
             args.receipt_revision, args.supplemental_receipts)
