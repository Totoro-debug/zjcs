"""Finalize the existing verified original window's recursive graph GUIDs."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_apk import Apk
from official_source import ROOT, OfficialSource

RECEIPT = ROOT / 'assets/reference/treasure-window-native-source-manifest.json'
DEST = ROOT / 'unity/Assets/Game/Resources/Treasure/NativeWindow'
SCOPE = 'zjcs:treasure-native-window:'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    receipt_raw = RECEIPT.read_bytes()
    record = json.loads(receipt_raw)
    if record['manifest'] != source.version:
        raise ValueError('Use the fixed original window source')
    rewrites, graphs, overrides, sources = {}, [], [], {}
    with Apk(source.version, reuse_current_cache=True) as apk:
        for key, row in record['resources'].items():
            is_graph = 'TipDot' in row.get('type', '')
            is_override = row.get('type') == 'AnimatorOverrideController'
            if not is_graph and not is_override:
                continue
            objects = sources.setdefault(row['source']['bundle'], None)
            if objects is None:
                objects = {str(obj.path_id): obj for obj in apk.objects(row['source']['bundle'])}
                sources[row['source']['bundle']] = objects
            obj = objects[row['source']['path_id']]
            if sha(obj.get_raw_data()) != row['original_sha256'] or apk.provenance(obj) != row['source']:
                raise ValueError('Consumed original graph object differs: ' + key)
            if is_override:
                overrides.append(dict(identity=key, source=row['source'], sha256=row['original_sha256'], guid=row['guid']))
                continue
            old = hashlib.md5(('zjcs:partner-original:' + key).encode()).hexdigest()
            new = hashlib.md5((SCOPE + old).encode()).hexdigest()
            if row['guid'] not in (old, new):
                raise ValueError('Unexpected original graph GUID projection: ' + key)
            rewrites[old] = new
            graphs.append(dict(identity=key, source=row['source'], sha256=row['original_sha256'], old=old, new=new))
    if not graphs:
        raise ValueError('The complete original window must retain its graphs')
    changed, pending = {}, {}
    previous = record.get('graph_guid_repair', {})
    for relative, expected in record['outputs'].items():
        path = ROOT / relative
        if not path.resolve().is_relative_to(DEST.resolve()):
            continue
        if path.suffix not in ('.meta', '.asset', '.prefab', '.overrideController'):
            continue
        raw = path.read_bytes()
        # Unchanged foreign font atlases are not inputs to a graph GUID repair.
        override_refs = any(('guid: ' + row['guid'] + ', type: 3').encode() in raw for row in overrides)
        if not override_refs and not any(('guid: ' + old).encode() in raw for old in rewrites):
            continue
        if sha(raw) != expected:
            raise ValueError('Preserve changed native graph output: ' + relative)
        updated = re.sub(rb'(?<=guid: )[0-9a-f]{32}', lambda match: rewrites.get(match[0].decode(), match[0].decode()).encode(), raw)
        for row in overrides:
            updated = updated.replace(('guid: ' + row['guid'] + ', type: 3').encode(), ('guid: ' + row['guid'] + ', type: 2').encode())
        if updated == raw:
            continue
        if check:
            raise ValueError('Recursive graph GUID repair is missing: ' + relative)
        changed[relative] = dict(before=expected, after=sha(updated))
        pending[path] = updated
        record['outputs'][relative] = sha(updated)
    for row in record['resources'].values():
        if 'TipDot' in row.get('type', ''):
            row['guid'] = rewrites.get(row['guid'], row['guid'])
    if check:
        repair = record.get('graph_guid_repair', {})
        if repair.get('script_sha256') != sha(Path(__file__).read_bytes()):
            raise ValueError('Graph repair implementation changed')
        for relative, proof in repair['changes'].items():
            if sha((ROOT / relative).read_bytes()) != proof['after']:
                raise ValueError('Repaired original graph output changed: ' + relative)
    elif changed or previous.get('script_sha256') != sha(Path(__file__).read_bytes()):
        record['graph_guid_repair'] = dict(script=Path(__file__).relative_to(ROOT).as_posix(),
            script_sha256=sha(Path(__file__).read_bytes()), base_receipt_sha256=previous.get('base_receipt_sha256', sha(receipt_raw)),
            original_graphs=graphs, override_controllers=overrides, changes={**previous.get('changes', {}), **changed},
            reason='Finalize recursive graph references and metadata together, retaining original node IDs, values and edges. AnimatorOverrideController references use native asset type 2 so authored tab controllers load.')
        for path, raw in pending.items():
            if sha(path.read_bytes()) != changed[path.relative_to(ROOT).as_posix()]['before']:
                raise ValueError('Native graph output changed during repair: ' + str(path))
        for path, raw in pending.items():
            path.write_bytes(raw)
        RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('TREASURE_WINDOW_GRAPH_GUIDS_VERIFIED', len(graphs), 'original graph objects;', len(changed), 'changed files')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
