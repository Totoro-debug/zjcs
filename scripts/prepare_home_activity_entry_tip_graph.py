"""Bind the complete original Activity graph to the migrated rebate entry owner."""
import argparse
import copy
import hashlib
import json
import re
import uuid
from pathlib import Path
from home_native_assets import write_staged_assets
from official_source import OfficialSource, ROOT
from official_apk import Apk
from official_tables import Constructors

FOLDER = 'native-activity-entry-tip'
OUTPUT = Path('unity/Assets/Game/Resources/HomeActivities/Rebate/ActivityTipGraph.asset')
RECEIPT = ROOT / 'assets/reference/home-activity-entry-tip-graph-source-manifest.json'
SNAPSHOT = 'unity/Assets/Official/Home/UI/ActivityEntry/home-activity-tip-source-objects.json'
SNAPSHOT_PROOF = 'assets/reference/current-home-tip-graph-snapshots-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guid(path):
    return re.search(r'(?m)^guid: ([0-9a-f]{32})', Path(str(path) + '.meta').read_text('utf8'))[1]


def stage(work):
    source = OfficialSource()
    proof = json.loads((ROOT / SNAPSHOT_PROOF).read_bytes())
    row, = [row for row in proof['outputs'] if row['path'] == SNAPSHOT]
    if proof['manifest'] != source.version or sha(ROOT / SNAPSHOT) != row['sha256']:
        raise ValueError('Verify the complete current original activity graph snapshot')
    data = json.loads((ROOT / SNAPSHOT).read_bytes())
    if data['manifest'] != source.version:
        raise ValueError('Use the selected current activity graph')
    objects = data['objects']
    root, = [key for key, row in objects.items() if row['type'] == 'TipDotNodeGraph' and row['fields']['m_Name'] == 'Activity']
    graph = objects[root]['fields']
    with Apk.current() as apk:
        constructors = Constructors(source.prepared_path / 'official-code')
        table, = [obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle')
                  if obj.type.name == 'TextAsset' and obj.read().m_Name.rsplit('/', 1)[-1] == 'tip_dot.g']
        raw = table.read().m_Script.encode('utf8', 'surrogateescape')
        info, = [row for row in constructors.table(raw, 'TbTipDotInfo') if row['GraphName'] == 'Activity']
        if (info['GraphType'], info['GraphScope']) != (graph['Type'], graph['Scope']):
            raise ValueError('Bind table metadata separately from original graph authoring metadata')
        tip_table = dict(configuration=info, source=apk.provenance(table),
                         payload_sha256=hashlib.sha256(raw).hexdigest(), object_sha256=hashlib.sha256(table.get_raw_data()).hexdigest())
        paths = [source.prepared_path / 'official-code/common-source/Common' / (name + '.cs') for name in constructors.sources]
        table_code = source.verify_code_files(paths)
    cab = root.split(':')[0]
    selected = [root] + [cab + ':' + str(pointer['m_PathID']) for pointer in graph['nodes']]
    if len(selected) != 10 or len(set(selected)) != len(selected):
        raise ValueError('Review the complete original Activity graph topology')
    mapping = {key: 11400000 if key == root else int(key.split(':')[1]) for key in selected}
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    scripts = {name: runtime / 'Official/ProfessionUI' / (name + '.cs')
               for name in ('TipDotNodeGraph', 'TipDotGraphNode', 'TipDotGraphConditionNode')}
    scripts['TipDotGraphDynamicLinkNode'] = runtime / 'Official/PartnersUI/Roster/TipDots/TipDotGraphDynamicLinkNode.cs'
    binder = ROOT / 'unity/Assets/Official/Home/Activities/Rebate/Data/RebateEntryTipBinder.asset'
    installed = json.loads((ROOT / 'assets/reference/home-rebate-entries-native-source-manifest.json').read_bytes())
    if sha(binder) != installed['installed_outputs'].get(binder.relative_to(ROOT).as_posix()):
        raise ValueError('Verify the exact selected 7/17 binder lookup')
    binder_pointer = dict(fileID=11400000, guid=guid(binder), type=2)
    # The original shared binder has no 7/17 key. The existing verified rebate
    # binding preserves that exact lookup; all original bindings remain in the
    # complete source snapshot for the other activity owners to migrate.
    binder_rows = [row['fields']['BinderDict']['mSerializeBuffer'] for row in objects.values()
                   if row['type'] == 'TipDotActivityEntryBinderSO']
    if len(binder_rows) != 1 or any(row['Key'] in (7, 17) for row in binder_rows[0]):
        raise ValueError('Migrate newly configured rebate dynamic links')
    types = {'TipDotCommonNode': ('Zjcs.Official.ProfessionUI', 'Zjcs.Official.ProfessionUI'),
             'TipDotActivityEntryHasTipConditionNode': ('Zjcs.Official.HomeActivityEntryUI', 'Zjcs.Official.HomeActivityEntryUI'),
             'TipDotLinkActivityNode': ('Zjcs.Official.HomeActivityEntryUI', 'Zjcs.Official.HomeActivityEntryUI')}

    def adapt(value):
        if isinstance(value, dict):
            if set(value) == {'m_FileID', 'm_PathID'}:
                if not value['m_PathID']:
                    return dict(fileID=0)
                if value['m_FileID'] == 0 and cab + ':' + str(value['m_PathID']) in mapping:
                    return dict(fileID=mapping[cab + ':' + str(value['m_PathID'])])
                raise ValueError('Bind the original graph dependency explicitly: ' + str(value))
            if set(value) == {'class', 'ns', 'asm'} and value['class']:
                ns, assembly = types[value['class']]
                return dict(value, ns=ns, asm=assembly)
            return {key: copy.deepcopy(binder_pointer) if key == 'NodeBinder' else adapt(item) for key, item in value.items()}
        if isinstance(value, list):
            return [adapt(item) for item in value]
        if isinstance(value, str) and value.startswith('XNode.Node, Assembly-CSharp,'):
            return value.replace('XNode.Node, Assembly-CSharp,', 'Zjcs.Official.ProfessionUI.ProfessionGraphAssetNode, Zjcs.Official.ProfessionUI,')
        return value

    docs = {}
    for key in selected:
        row = copy.deepcopy(objects[key])
        fields = row['fields']; fields['m_Script'] = dict(fileID=0)
        fields = adapt(fields)
        fields['m_Script'] = dict(fileID=11500000, guid=guid(scripts[row['type']]), type=3)
        fields.update(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
                      m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0),
                      m_EditorHideFlags=0, m_EditorClassIdentifier='')
        docs[mapping[key]] = dict(MonoBehaviour=fields)
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-activity-entry-tip-graph').hex
    folder = work / FOLDER
    folder.mkdir(exist_ok=True)
    outputs = write_staged_assets([(Path('ActivityTipGraph.asset'), token, docs)], folder)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs={p: sha(ROOT / p) for p in (SNAPSHOT, SNAPSHOT_PROOF,
            'assets/reference/home-rebate-entries-native-source-manifest.json', binder.relative_to(ROOT).as_posix())},
        original_graph=root, original_nodes=selected[1:], outputs=outputs,
        original_tip_dot_table=tip_table, original_table_code=table_code,
        scope='All nine original Activity nodes, their complete relations/presets and selected rebate binder lookup. No original graph node is omitted.')
    (folder / 'source-manifest.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_GRAPH_STAGED', flush=True)


def transfer(work, project):
    proof = json.loads((work / FOLDER / 'source-manifest.json').read_bytes())
    for name, digest in proof['outputs'].items():
        source = work / FOLDER / name
        if sha(source) != digest:
            raise ValueError('The staged activity graph changed')
        target = project / OUTPUT.relative_to('unity').with_name(name)
        target.write_bytes(source.read_bytes())
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_GRAPH_TRANSFERRED', flush=True)


def tested(work):
    if not json.loads((work / 'rebate-entries-result.json').read_bytes()).get('passed'):
        raise ValueError('Complete the actual original graph, button and rebate flow first')
    inputs = json.loads((work / 'rebate-entries-fixture-inputs.json').read_bytes())['inputs']
    project = work / 'source/unity'
    for relative, digest in inputs.items():
        if relative.startswith('unity/'):
            actual = project / Path(relative).relative_to('unity')
            if sha(actual) != digest:
                raise ValueError('The actual tested graph input changed: ' + relative)
    return inputs


def install(work):
    inputs = tested(work)
    proof = json.loads((work / FOLDER / 'source-manifest.json').read_bytes())
    for name, digest in proof['outputs'].items():
        source = work / FOLDER / name
        target = ROOT / OUTPUT.with_name(name)
        if sha(source) != digest or inputs.get(target.relative_to(ROOT).as_posix()) != digest:
            raise ValueError('Install only the graph bytes actually exercised')
        if target.exists() and target.read_bytes() != source.read_bytes():
            raise ValueError('Preserve another activity graph edit')
        target.write_bytes(source.read_bytes())
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_GRAPH_INSTALLED', flush=True)


def record(work):
    inputs = tested(work)
    for relative, digest in inputs.items():
        if sha(ROOT / relative) != digest:
            raise ValueError('The tested entry/graph source changed: ' + relative)
    stage(work)
    proof = json.loads((work / FOLDER / 'source-manifest.json').read_bytes())
    installed = {OUTPUT.with_name(name).as_posix(): digest for name, digest in proof['outputs'].items()}
    if any(sha(ROOT / path) != digest for path, digest in installed.items()):
        raise ValueError('The installed activity graph differs')
    source = OfficialSource()
    originals = source.verify_code_files([source.prepared_path / 'official-code/client-source' / (name + '.cs')
        for name in ('TipDotActivityEntryHasTipConditionNode', 'TipDotLinkActivityNode', 'TipDotActivityEntryBinderSO')])
    tools = ['scripts/prepare_home_activity_entry_tip_graph.py', 'scripts/prepare_home_activity_entry_tip_nodes.py',
             'scripts/prepare_rebate_entries_native_validation.py', 'scripts/fixtures/rebate_entries_native_validation.cs']
    proof.update(original_code=originals, installed_outputs=installed,
        tested_sources=inputs, tools={path: sha(ROOT / path) for path in tools},
        adaptations=[
            'Preserve all nine original nodes, port order, node IDs, managed-reference fields and numeric priority presets.',
            'Replace injected activity messages and manager access with the actual selected entry owner events and common native graph manager operations.',
            'Keep the selected rebate binder lookup empty exactly as the complete original binder specifies for types 7 and 17; no activity graph node is pruned.',
            'Unsubscribe the original condition delegate before clearing it on release, preventing released graph instances from remaining attached to live agents.'],
        scope='Complete original Activity graph and native HUD activity button for the selected rebate entries: actual personal gates, type-2 priority, global visibility, cash/claim/restored differences, native list/page/claim return, graph clear/rebuild and delegate release. Formal home host/menu/billboard wiring and Windows Player remain pending.')
    compatibility = work / 'activity-tip-shared-api-receipts.json'
    if compatibility.exists():
        common = json.loads(compatibility.read_bytes())
        if sha(ROOT / common['api']) != common['current_sha256']:
            raise ValueError('The verified shared graph API changed')
        if any(sha(ROOT / path) != row['sha256'] for path, row in common['receipts'].items()):
            raise ValueError('A refreshed shared graph receipt changed')
        proof['shared_api_compatibility'] = common
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_GRAPH_RECORDED', flush=True)


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the fixed original activity graph source')
    for field in ('inputs', 'original_code', 'original_table_code', 'installed_outputs', 'tested_sources', 'tools'):
        for relative, digest in proof[field].items():
            if sha(ROOT / relative) != digest:
                raise ValueError('The verified activity graph source changed: ' + relative)
    for relative, row in proof.get('shared_api_compatibility', {}).get('receipts', {}).items():
        if sha(ROOT / relative) != row['sha256']:
            raise ValueError('The verified shared API receipt changed: ' + relative)
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_GRAPH_VERIFIED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.work is None:
        parser.error('--work is required')
    elif args.install:
        install(args.work.resolve())
    elif args.record:
        record(args.work.resolve())
    elif args.project:
        transfer(args.work.resolve(), args.project.resolve())
    else:
        stage(args.work.resolve())
