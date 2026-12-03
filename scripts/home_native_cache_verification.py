"""Verify every input and output in a native home asset conversion cache."""
import hashlib
import json
import re


def _sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def code_receipt_matches(path, expected, current_manifest):
    if _sha(path) == expected:
        return True
    # The active cache was relocated from current/<version>/ to current/.
    # Accept only that reversible path substitution when it reconstructs the
    # complete original receipt hash; managed payloads remain checked below.
    if path.parent.name != 'current' or path.parent.parent.name != 'source-packages':
        return False
    raw = path.read_bytes()
    prefix = b'.tools/source-packages/current/'
    restored = raw.replace(prefix, prefix + current_manifest.encode('utf8') + b'/')
    return hashlib.sha256(restored).hexdigest() == expected


def resolve_missing_code_input(path, expected):
    """Resolve a retired version-prefixed path only to identical active code."""
    if path.exists():
        return None
    from official_source import OfficialSource
    source = OfficialSource()
    for ancestor in path.parents:
        if (ancestor.name != 'official-code' or not re.fullmatch(r'\d+_\d+', ancestor.parent.name)
                or ancestor.parent.parent.name != 'current'
                or ancestor.parent.parent.parent.name != 'source-packages'):
            continue
        candidate = ancestor.parent.parent / 'official-code' / path.relative_to(ancestor)
        if (candidate.resolve().is_relative_to((source.prepared_path / 'official-code').resolve())
                and candidate.is_file() and _sha(candidate) == expected):
            source.verify_code_files([candidate])
            return candidate
    return None


def verify_native_cache(cache, prefabs, current_manifest):
    receipt = cache / 'native-export-source-manifest.json'
    export = cache / 'native-export'
    if not receipt.is_file() or not export.is_dir():
        raise ValueError('Incomplete native export; retain it for inspection: ' + str(cache))
    proof = json.loads(receipt.read_text(encoding='utf8'))
    if (not proof.get('completed') or proof.get('manifest') != current_manifest
            or proof.get('input_manifest_sha256') != _sha(cache / 'source-manifest.json')
            or not code_receipt_matches(cache.parent / 'code-manifest.json', proof.get('code_manifest_sha256'), current_manifest)):
        raise ValueError('Native export does not match its official source inputs: ' + str(cache))
    outputs = {row['path']: row['sha256'] for row in proof['outputs']}
    if len(outputs) != len(proof['outputs']):
        raise ValueError('Duplicate paths in native export receipt')
    actual = {path.relative_to(export).as_posix() for path in export.rglob('*') if path.is_file()}
    if actual != set(outputs):
        raise ValueError('Native export files differ from its receipt')
    for name, expected in outputs.items():
        path = (export / name).resolve()
        if not path.is_relative_to(export.resolve()) or _sha(path) != expected:
            raise ValueError('Native export file differs from its receipt: ' + name)
    source = json.loads((cache / 'source-manifest.json').read_text(encoding='utf8'))
    for row in source['inputs']:
        path = (cache / row['output']).resolve()
        if not path.is_relative_to(cache.resolve()) or _sha(path) != row['decoded_sha256']:
            raise ValueError('Native conversion input differs from its receipt: ' + row['output'])
    for row in proof['type_dependencies']:
        path = (cache / row['output']).resolve()
        if not path.is_relative_to(cache.resolve()) or _sha(path) != row['sha256']:
            raise ValueError('Native type descriptor differs from its receipt: ' + row['output'])
    code = json.loads((cache.parent / 'code-manifest.json').read_text(encoding='utf8'))
    for name, row in code['assemblies'].items():
        path = (cache / 'inputs/Managed' / name).resolve()
        if not path.is_relative_to((cache / 'inputs/Managed').resolve()) or _sha(path) != row['decoded_sha256']:
            raise ValueError('Native managed input differs from its receipt: ' + name)
    for name in prefabs:
        if 'ExportedProject/Assets/' + name not in outputs:
            raise ValueError('Native prefab is missing from its receipt: ' + name)
    print('Verified native export:', len(outputs), 'files;', len(prefabs), 'prefabs')
    return cache
