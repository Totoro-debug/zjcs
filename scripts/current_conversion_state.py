"""Check activated payloads through recorded, path-specific conversion chains."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json

from official_apk import ROOT
from official_source import OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def records(document):
    """Read output records only; historical source hashes are never edges."""
    for key in ('outputs', 'prior_outputs', 'updated_source_inventories'):
        rows = document.get(key, [])
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and 'path' in row and 'sha256' in row:
                    yield row
    if isinstance(document.get('conversions'), dict):
        yield from records(document['conversions'])


def edges(version):
    result = defaultdict(lambda: defaultdict(set))
    for path in (ROOT / 'assets/reference').glob('**/*source-manifest.json'):
        if not path.name.startswith('current-'):
            continue
        document = json.loads(path.read_bytes())
        if document.get('manifest') != version:
            continue
        for row in records(document):
            old = row.get('previous_sha256') or row.get('previous', {}).get('sha256')
            if old:
                result[row['path']][old].add(row['sha256'])
            for intermediate in row.get('intermediate_outputs', []):
                result[row['path']][intermediate['sha256']].add(row['sha256'])
    return result


def verify_transition(path, expected, actual, version=None, links=None):
    """Verify a captured output hash, without rereading mutable payload bytes."""
    if expected == actual:
        return
    links = edges(version or OfficialSource().version) if links is None else links
    pending = [expected]
    visited = set()
    while pending:
        value = pending.pop()
        if value in visited:
            continue
        visited.add(value)
        pending.extend(links[path][value] - visited)
    if actual not in visited:
        raise ValueError('Activated payload has no recorded conversion to its current bytes: '
                         + path + ' expected=' + expected + ' actual=' + actual)


def verify_outputs(rows, version=None):
    version = version or OfficialSource().version
    links = None
    for row in rows:
        actual = sha((ROOT / row['path']).read_bytes())
        expected = row['sha256']
        if expected != actual:
            if links is None:
                links = edges(version)
            verify_transition(row['path'], expected, actual, version, links)


def activated_receipt(path, version=None):
    version = version or OfficialSource().version
    if not path.exists():
        return None
    result = json.loads(path.read_bytes())
    if result.get('manifest') != version:
        return None
    payloads = result.get('outputs', result.get('conversions', {}).get('outputs', []))
    verify_outputs(payloads, version)
    return result
