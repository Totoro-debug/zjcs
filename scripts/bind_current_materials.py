"""Reuse installed materials only when current raw data and dependency identities agree."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from UnityPy.classes.PPtr import PPtr


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pointers(value):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            if value['m_PathID']:
                yield value
        else:
            for child in value.values():
                yield from pointers(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from pointers(child)


def guid_owners(document, shared_aliases=()):
    objects = document.get('objects', document.get('resources', {}))
    installed = document.get('installed_output_sha256', document.get('installed', {}))
    if not isinstance(objects, dict) or not isinstance(installed, dict):
        return {}
    rows = [r for r in objects.values() if isinstance(r, dict)]
    guids = {r['guid']: r for r in rows if r.get('guid') and r.get('source')}
    for original, installed_guid in document.get('guid_aliases', {}).items():
        if original in guids:
            guids[installed_guid] = guids[original]
    meta_paths = [p for p in installed if p.endswith('.meta')]
    for dependency in rows:
        if not dependency.get('output') or not dependency.get('source'):
            continue
        suffix = '/' + dependency['output'].replace('\\', '/') + '.meta'
        for name in meta_paths:
            if not name.endswith(suffix) or not (ROOT / name).is_file():
                continue
            metadata = (ROOT / name).read_bytes()
            if sha(metadata) == installed[name]:
                guid = re.search(rb'^guid: ([0-9a-f]{32})', metadata, re.M)
                if guid:
                    guids[guid[1].decode()] = dependency
    for original, canonical in shared_aliases:
        if original in guids:
            guids[canonical] = guids[original]
    return guids


def bind(destination, work):
    if destination.exists():
        raise FileExistsError(destination)
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use a session directory below output/validation')
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', 'HEAD'], cwd=ROOT,
                                       text=True, encoding='utf8').splitlines())
    inputs, sources, outputs, pending, bundles = {}, [], {}, [], {}
    counts = Counter()
    sharing_path = ROOT / 'assets/reference/shared-textures-source-manifest.json'
    sharing_raw = sharing_path.read_bytes()
    sharing = json.loads(sharing_raw)
    aliases = [(r['source']['guid'], r['canonical']['guid']) for r in sharing['textures']]
    inputs[sharing_path.relative_to(ROOT).as_posix()] = sha(sharing_raw)
    shared, conflicts = {}, set()
    receipts = sorted((ROOT / 'assets/reference').rglob('*source-manifest.json'))
    # Shared assets can be owned by a different module. Keep only unambiguous
    # GUID-to-official-object identities, with the receipt that proves ownership.
    for receipt in receipts:
        raw_receipt = receipt.read_bytes()
        try:
            document = json.loads(raw_receipt)
        except (ValueError, UnicodeError):
            continue
        receipt_name, receipt_hash = receipt.relative_to(ROOT).as_posix(), sha(raw_receipt)
        for guid, row in guid_owners(document, aliases).items():
            identity = row['source']['bundle'], str(row['source']['path_id'])
            if guid in shared and shared[guid][0] != identity:
                conflicts.add(guid)
            shared[guid] = identity, receipt_name, receipt_hash
    for guid in conflicts:
        shared.pop(guid)
    with Apk.current() as apk:
        for receipt in receipts:
            raw_receipt = receipt.read_bytes()
            try:
                document = json.loads(raw_receipt)
            except (ValueError, UnicodeError):
                continue
            objects = document.get('objects', document.get('resources', {}))
            installed = document.get('installed_output_sha256', document.get('installed', {}))
            if not isinstance(objects, dict) or not isinstance(installed, dict):
                continue
            rows = [r for r in objects.values() if isinstance(r, dict)]
            guids = guid_owners(document, aliases)
            for row in rows:
                if row.get('type') != 'Material' or not row.get('output'):
                    continue
                if row.get('source', {}).get('manifest') == apk.version:
                    continue
                suffix = '/' + row['output'].replace('\\', '/')
                matches = [p for p in installed if p.endswith(suffix) and (ROOT / p).is_file()]
                if not matches:
                    continue
                if len(matches) != 1:
                    raise ValueError('Ambiguous material target: ' + row['output'])
                path = matches[0]
                if path in outputs:
                    continue
                try:
                    if path in dirty or path + '.meta' in dirty:
                        raise ValueError('active workspace edit')
                    payload = (ROOT / path).read_bytes()
                    meta = (ROOT / (path + '.meta')).read_bytes()
                    if sha(payload) != installed[path]:
                        raise ValueError('installed material differs from historical receipt')
                    if path + '.meta' not in installed or sha(meta) != installed[path + '.meta']:
                        raise ValueError('installed metadata differs from historical receipt')
                    source = row['source']
                    bundle = source['bundle']
                    if bundle not in bundles:
                        bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
                    obj = bundles[bundle].get(str(source['path_id']))
                    if obj is None or obj.type.name != 'Material':
                        raise ValueError('current material identity changed')
                    original = row.get('original_sha256', row.get('object_sha256', row.get('payload_sha256')))
                    if not original or sha(obj.get_raw_data()) != original:
                        raise ValueError('current material payload changed')
                    # A PPtr's file index alone does not prove its target. Match
                    # the current resolved objects to the historical GUID owners.
                    historical, dependency_inputs = set(), {}
                    for guid in set(re.findall(rb'guid: ([0-9a-f]{32})', payload)):
                        guid = guid.decode()
                        if guid.startswith('0000000000000000'):
                            continue
                        dependency = guids.get(guid)
                        if dependency is None:
                            if guid not in shared:
                                raise ValueError('historical dependency GUID has no source owner: ' + guid)
                            identity, owner, owner_hash = shared[guid]
                            historical.add(identity)
                            dependency_inputs[owner] = owner_hash
                        else:
                            identity = dependency['source']
                            historical.add((identity['bundle'], str(identity['path_id'])))
                    current, dependencies = set(), []
                    for pointer in pointers(obj.read_typetree()):
                        target = PPtr(**pointer, assetsfile=obj.assets_file).deref()
                        identity = apk.provenance(target)
                        current.add((identity['bundle'], str(identity['path_id'])))
                        dependencies.append(dict(type=target.type.name, source=identity))
                    if current != historical:
                        raise ValueError('current and historical material dependency identities differ: ' +
                                         json.dumps(dict(current=sorted(current), historical=sorted(historical))))
                    receipt_name = receipt.relative_to(ROOT).as_posix()
                    inputs[receipt_name] = sha(raw_receipt)
                    inputs.update(dependency_inputs)
                    sources.append(dict(path=path, source=apk.provenance(obj),
                                        original_sha256=original, dependencies=dependencies,
                                        historical_receipt=receipt_name))
                    outputs[path] = dict(path=path, sha256=sha(payload), meta_sha256=sha(meta))
                    counts[receipt_name] += 1
                except (ValueError, KeyError, FileNotFoundError) as error:
                    pending.append(dict(path=path, receipt=receipt.relative_to(ROOT).as_posix(), reason=str(error)))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                     sources=sources, outputs=list(outputs.values()),
                     replacement_policy='Only listed existing materials are bound. Original material bytes and resolved Shader/Texture object identities match the current selected source. Retain installed Windows material data, GUIDs and local references. Dependency payloads are separately sourced; this does not certify their migration. No conversion or runtime validation is required for identical material data.')
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Historical material receipt changed during binding: ' + path)
    for row in outputs.values():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Material changed during binding: ' + row['path'])
    (work / 'pending.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(dict(bound=len(outputs), pending=len(pending), modules=counts), ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.activate, args.work)
