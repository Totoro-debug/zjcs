"""Review only dependencies reached by existing native graph catalog entries."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

from finalize_current_grid_entity_assets import documents, file_layout
from official_source import ROOT, OfficialSource


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review(work, key, plan, family):
    rows = {r['path']: r for r in plan['outputs']}
    fresh = {name for name, row in rows.items() if row['required_dependency'] and not name.endswith('.meta')}
    assert fresh and all(name.endswith('.asset') for name in fresh)
    prefix = 'unity/Assets/Official/Combat/' + family + '/Resources/Combat/' + family + '/'
    assert all(name.startswith(prefix + 'Effect/') for name in fresh)
    stage = work / 'staged'
    identities = {}
    for name in rows:
        if name.endswith('.meta'):
            continue
        meta = stage / (name + '.meta')
        if meta.is_file():
            identity = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta.read_bytes())[1].decode()
            assert identity not in identities
            identities[identity] = name
    catalog = json.loads((stage / 'unity/Assets/Game/Resources/Combat' / (key + '.json')).read_bytes())
    roots = [prefix + row['resource'].removeprefix('Combat/' + family + '/') + '.prefab' for row in catalog['graphs']]
    assert all(name in rows and (ROOT / name).is_file() for name in roots)
    reached, parents, pending = set(), {}, list(roots)
    while pending:
        name = pending.pop()
        if name in reached:
            continue
        reached.add(name)
        for identity in re.findall(rb'\bguid: ([a-f0-9]{32})', (stage / name).read_bytes()):
            target = identities.get(identity.decode())
            if target is not None:
                parents.setdefault(target, name); pending.append(target)
    assert fresh <= reached, ('Refuse unused new dependencies', fresh - reached)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    wanted, object_ids = {}, {}
    for name in fresh:
        docs = documents(stage / name)
        assert len(docs) == 1
        local_id, (kind, _) = next(iter(docs.items()))
        assert kind in (43, 213), 'Only actual Mesh and Sprite dependencies are reviewed here'
        meta = yaml.safe_load((stage / (name + '.meta')).read_bytes())
        assert meta['fileFormatVersion'] == 2 and 'NativeFormatImporter' in meta
        assert meta['NativeFormatImporter'].get('mainObjectFileID', 0) in (0, local_id)
        wanted[name] = (kind, file_layout(stage / name))
        object_ids[name] = local_id
    parsed_parents = {}

    def pointers(value):
        if isinstance(value, dict):
            if 'fileID' in value and 'guid' in value:
                yield value
            for child in value.values():
                yield from pointers(child)
        elif isinstance(value, list):
            for child in value:
                yield from pointers(child)
    bank, proofs = {}, {}
    receipt_names = ('current-movement-effects', 'current-status-burn-assets', 'current-grid-entity-assets',
        'current-cast-graphs', 'current-status-materials', 'current-status-spine-followers', 'current-status-animations')
    receipts = ['assets/reference/battle-animation/' + stem + '-source-manifest.json' for stem in receipt_names]
    receipts.append('assets/reference/current-existing-sprites-source-manifest.json')
    for name in receipts:
        if name in dirty:
            continue
        path = ROOT / name
        receipt = json.loads(path.read_bytes())
        assert receipt['manifest'] == OfficialSource().version
        all_rows = {r['path']: r for r in receipt['outputs']}
        for row in receipt.get('sprites', []):
            all_rows[row['path']] = row
            all_rows[row['path'] + '.meta'] = dict(path=row['path'] + '.meta', sha256=row['meta_sha256'])
        for asset, row in all_rows.items():
            if not asset.endswith('.asset') or asset in dirty or asset + '.meta' in dirty:
                continue
            target = ROOT / asset
            if not target.is_file():
                continue
            with target.open('rb') as stream:
                header = re.search(rb'(?m)^--- !u!(43|213) &', stream.read(256))
            if header is None:
                continue
            kind = int(header[1])
            if not any(k == kind for k, _ in wanted.values()) or sha(target) != row['sha256']:
                continue
            metadata = ROOT / (asset + '.meta')
            if asset + '.meta' not in all_rows or sha(metadata) != all_rows[asset + '.meta']['sha256']:
                continue
            signature = json.dumps(file_layout(target))
            bank.setdefault((kind, signature), dict(path=asset, sha256=row['sha256'], meta_sha256=sha(metadata),
                receipt=name, receipt_sha256=sha(path)))
        if all((kind, json.dumps(signature)) in bank for kind, signature in wanted.values()):
            break
    for name, (kind, signature) in wanted.items():
        counterpart = bank.get((kind, json.dumps(signature)))
        assert counterpart is not None, ('New dependency has an unrepresented format; validate it separately', name)
        parent = parents[name]
        if parent not in parsed_parents:
            parsed_parents[parent] = documents(stage / parent)
        identity = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (stage / (name + '.meta')).read_bytes())[1].decode()
        actual = [p for _, body in parsed_parents[parent].values() for p in pointers(body) if p['guid'] == identity]
        assert actual and all(p['fileID'] == object_ids[name] and p.get('type') == 2 for p in actual)
        chain, at = [name], name
        while at not in roots:
            at = parents[at]; chain.append(at)
            assert len(chain) <= len(rows)
        proofs[name] = dict(path=name, sha256=rows[name]['sha256'], kind=kind,
            existing_format=counterpart, reference_chain=list(reversed(chain)), reference_pointer=actual[0])
        assert sha(ROOT / counterpart['path']) == counterpart['sha256']
        assert sha(ROOT / (counterpart['path'] + '.meta')) == counterpart['meta_sha256']
        assert sha(ROOT / counterpart['receipt']) == counterpart['receipt_sha256']
    for name, row in rows.items():
        if not row['required_dependency'] or not name.endswith('.meta'):
            continue
        data = yaml.safe_load((stage / name).read_bytes())
        assert data['fileFormatVersion'] == 2
        if name[:-5] not in fresh:
            assert data.get('folderAsset') is True and 'DefaultImporter' in data
            assert any(p.startswith(name[:-5] + '/') for p in fresh)
    return list(proofs.values())
