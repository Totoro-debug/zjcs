"""Bind installed character and home tip selectors to the current graph snapshot."""
import hashlib
import json
import re
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents


HISTORY = 'assets/reference/home-bottom-bar-native-source-manifest.json'
SNAPSHOT_RECEIPT = 'assets/reference/current-home-tip-graph-snapshots-source-manifest.json'
SNAPSHOT = 'unity/Assets/Official/Home/UI/BottomBar/home-bottom-tip-source-objects.json'
BASE = 'unity/Assets/Official/Home/UI/BottomBar/'
RECEIPT = 'assets/reference/current-home-bottom-tip-addresses-source-manifest.json'
SELECTED = ('TipAddresses/2135f994baf247c1.asset', 'TipAddresses/fb2b4a59e4f3577d.asset',
            'TipAddresses/d5cc246a571fd45e.asset', 'TipAddresses/df0367f3549b43de.asset')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected official source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def guid(path):
        match = re.search(rb'^guid: ([0-9a-f]{32})\s*$', read(path + '.meta'), re.MULTILINE)
        if not match:
            raise ValueError('Missing or invalid Unity GUID: ' + path)
        return match.group(1).decode()

    history = json.loads(read(HISTORY))
    receipt = json.loads(read(SNAPSHOT_RECEIPT))
    snapshot = json.loads(read(SNAPSHOT))
    if (history['manifest'] != '884_156692' or receipt['manifest'] != source.version
            or receipt['apk_sha256'] != source.apk_sha256 or snapshot['manifest'] != source.version
            or not receipt['validation']['passed']):
        raise ValueError('Tip graph source or validation changed')
    row, = [item for item in receipt['outputs'] if item['path'] == SNAPSHOT]
    if sha(read(SNAPSHOT)) != row['sha256'] or sha(read(SNAPSHOT + '.meta')) != row['meta_sha256']:
        raise ValueError('The current tip graph snapshot changed')
    identities = {item['path']: item['identity'] for item in row['selector_addresses']}
    if len(identities) != len(row['selector_addresses']):
        raise ValueError('Current tip selectors are ambiguous')
    old = {value['output']: (identity, value) for identity, value in history['objects'].items()
           if value.get('output') in SELECTED}
    if set(old) != set(SELECTED):
        raise ValueError('Historical tip selector identities changed')
    local = {}
    for relative in SELECTED:
        path = BASE + relative
        identity, original = old[relative]
        if identities.get(path) != identity or identity not in snapshot['objects']:
            raise ValueError('A current tip selector identity differs: ' + path)
        for name in (path, path + '.meta'):
            if sha(read(name)) != history['installed_output_sha256'][name]:
                raise ValueError('An existing tip selector changed: ' + name)
        fields = documents(read(path).decode('utf-8'))[11400000]['MonoBehaviour']
        native = snapshot['objects'][identity]
        if (native['type'] != original['type'] or native['original_sha256'] != original['original_sha256']
                or fields['originalIdentity'] != identity or fields['m_Name'] != native['fields']['m_Name']
                or fields['sourceGraphData']['guid'] != guid(SNAPSHOT)):
            raise ValueError('A current tip selector field differs: ' + path)
        if native['type'] == 'TipDotNodeGraph':
            if any(fields[key] != native['fields'][key] for key in ('Type', 'Scope')):
                raise ValueError('A current tip graph type or scope differs: ' + path)
        elif native['type'] == 'TipDotGraphNode':
            graph = native['fields']['graph']
            graph_identity = identity.rsplit(':', 1)[0] + ':' + str(graph['m_PathID'])
            parent, = [BASE + key for key, value in old.items() if value[0] == graph_identity]
            if graph['m_FileID'] != 0 or fields['TipDotNodeId'] != native['fields']['TipDotNodeId'] \
                    or fields['graph']['guid'] != guid(parent):
                raise ValueError('A current tip node parent or ID differs: ' + path)
        else:
            raise ValueError('Unexpected current tip selector type: ' + path)
        local[path] = dict(identity=identity, native=native, sha256=inputs[path], meta_sha256=inputs[path + '.meta'])

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union changed')
        for path, value in local.items():
            identity = value['identity']
            cab, path_id = identity.rsplit(':', 1)
            native = value['native']
            found = [obj for obj in apk.objects(native['source']['bundle'])
                     if obj.assets_file.name.lower() == cab.lower() and str(obj.path_id) == path_id]
            if (len(found) != 1 or sha(found[0].get_raw_data()) != native['original_sha256']
                    or apk.provenance(found[0]) != native['source']):
                raise ValueError('A current native tip selector changed: ' + path)

    for path in ('official-source.json', 'scripts/bind_current_home_bottom_tip_addresses.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/prepare_current_partner_native.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('A tip selector source changed during verification: ' + path)
    return dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=path, sha256=value['sha256'], meta_sha256=value['meta_sha256'],
                      identity=value['identity'], original=value['native']) for path, value in local.items()],
        snapshot=dict(path=SNAPSHOT, sha256=inputs[SNAPSHOT], receipt=SNAPSHOT_RECEIPT,
                      receipt_sha256=inputs[SNAPSHOT_RECEIPT]),
        operation='Preserve the existing character and home selector serialization and GUIDs. Bind their exact names, graph identities, type, scope, node IDs and graph links to the current verified tip graph snapshot.')


def main():
    receipt = build()
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current tip selector receipt')
    target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current character and home tip selectors:', len(receipt['outputs']), flush=True)


if __name__ == '__main__':
    main()
