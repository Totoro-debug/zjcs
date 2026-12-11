"""Remove obsolete provenance from clean reference documents without changing game payloads."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import sha

DROP = object()


def prune(work, removal_plan, obsolete, apply=False):
    assert work.parent == ROOT / 'output/validation'
    assert OfficialSource().version not in obsolete
    work.mkdir(exist_ok=True)
    removed = {r['path'] for r in json.loads(removal_plan.read_bytes())['removal']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z', 'assets/reference'], cwd=ROOT).decode().split('\0'))
    documents, deletions, pending = {}, {}, []
    pattern = re.compile('|'.join(re.escape(v) for v in sorted(obsolete)))

    def obsolete_document(value):
        return isinstance(value, dict) and any(value.get(k) in obsolete for k in
            ('manifest', 'source_manifest', 'source_version', 'version') if isinstance(value.get(k), str))

    def clean(value, changed_metadata=frozenset()):
        if isinstance(value, dict):
            if obsolete_document(value) or obsolete_document(value.get('source')):
                return DROP
            if isinstance(value.get('path'), str) and (value['path'] in removed or value['path'] in changed_metadata):
                return DROP
            result = {}
            for key, child in value.items():
                if key in removed or key in changed_metadata or pattern.search(key):
                    continue
                if key.startswith(('historical', 'previous_', 'prior_', 'retired_', 'legacy_')) or key in (
                        'history', 'previous', 'originals', 'retained_previous_outputs', 'reused_previous_outputs'):
                    continue
                updated = clean(child, changed_metadata)
                if updated is not DROP:
                    result[key] = updated
            return result
        if isinstance(value, list):
            return [updated for child in value if (updated := clean(child, changed_metadata)) is not DROP]
        if isinstance(value, str) and (pattern.search(value) or value in removed or value in changed_metadata):
            return DROP
        return value

    for path in sorted(p for p in tracked if p.endswith('.json')):
        target = ROOT / path
        if not target.is_file():
            continue
        raw = target.read_bytes()
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeError):
            continue
        if path in dirty:
            if pattern.search(raw.decode('utf-8-sig', errors='replace')):
                pending.append(path)
            continue
        if obsolete_document(document):
            pending.append(path)
            continue
        updated = clean(document)
        if updated != document:
            if updated is DROP:
                deletions[path] = raw
                removed.add(path)
            else:
                documents[path] = dict(raw=raw, before=document, after=updated)
    # A metadata document's former byte hash no longer authenticates its new
    # metadata. Remove such snapshot links; do not rewrite them as if the prior
    # extraction had consumed newly authored input. Actual current bundle/object
    # and installed payload hashes are preserved.
    while True:
        changed = set(documents)
        added = False
        for path in sorted(p for p in tracked if p.endswith('.json') and p not in dirty and p not in deletions):
            target = ROOT / path
            if not target.is_file():
                continue
            if path in documents:
                entry = documents[path]
            else:
                raw = target.read_bytes()
                try:
                    before = json.loads(raw)
                except (ValueError, UnicodeError):
                    continue
                if obsolete_document(before):
                    continue
                entry = dict(raw=raw, before=before, after=before)
            updated = clean(entry['after'], changed)
            if updated is DROP:
                deletions[path] = entry['raw']
                removed.add(path)
                documents.pop(path, None)
                added = True
                continue
            if updated != entry['before']:
                if path not in documents:
                    added = True
                documents[path] = dict(entry, after=updated)
        if not added:
            break
    paths = sorted(documents)
    for path, entry in documents.items():
        assert (ROOT / path).read_bytes() == entry['raw'], ('Concurrent record edit', path)
        assert not pattern.search(json.dumps(entry['after'], ensure_ascii=False)), path
    report = dict(manifest=OfficialSource().version, modified=[dict(path=p,
        previous_sha256=sha(documents[p]['raw'])) for p in paths], pending_concurrent=pending,
        deleted=[dict(path=p, sha256=sha(raw)) for p, raw in deletions.items()],
        operation='Prune only reference metadata. Drop retired source records, obsolete historical sections, deleted-file references and invalidated metadata-snapshot hash links; do not touch Unity payloads or claim new extraction/validation.')
    (work / 'source-record-cleanup-plan.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Current reference documents to clean:', len(paths), 'obsolete records to delete:', len(deletions),
          'concurrent obsolete records:', len(pending), flush=True)
    if not apply:
        return
    for path, entry in documents.items():
        assert (ROOT / path).read_bytes() == entry['raw']
        (ROOT / path).write_text(json.dumps(entry['after'], ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    for path, raw in deletions.items():
        assert (ROOT / path).read_bytes() == raw
        (ROOT / path).unlink()
    (work / 'modified-paths.nul').write_bytes(('\0'.join(sorted(set(paths) | set(deletions))) + '\0').encode())
    print('Cleaned current source metadata; game resource payloads were not changed.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', required=True, type=Path)
    parser.add_argument('--obsolete-manifests', required=True, nargs='+')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    prune(args.work.resolve(), args.removal_plan.resolve(), set(args.obsolete_manifests), args.apply)
