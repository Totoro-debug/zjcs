"""Recover all current Map10 story graphs and their original text and rewards."""
import argparse
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors
from official_unity_schema import ScriptSchemas
from prepare_current_home_furniture_stories import decode_graph, sha
from prepare_map16_story_source import decode_localization
from prepare_unity_map13_sources import encode, meta

OUTPUT = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
RECEIPT = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        constructors, schemas = Constructors(code), ScriptSchemas(code_root=code)
        proofs = []

        def table(name, constructor, bundle='config_luban'):
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            proofs.append(dict(source=apk.provenance(obj), table=name, sha256=sha(raw)))
            return constructors.table(raw, constructor)

        rows = [r for r in table('story', 'TbStoryInfo') if r['ResPath'].startswith('Map10Story/')]
        if not rows or len({r['StoryName'] for r in rows}) != len(rows):
            raise ValueError('Map10 story table is empty or ambiguous')
        graphs, graph_proofs = {}, {}
        for row in rows:
            name = row['StoryName']
            folder = row['ResPath'].rsplit('/', 1)[0]
            while True:
                bundle = 'defaultpackage_assets_scriptableconfig_story_' + folder.replace('/', '_').lower() + '.bundle'
                if bundle in apk.index:
                    break
                if '/' not in folder:
                    raise ValueError('No original graph bundle for ' + row['ResPath'])
                folder = folder.rsplit('/', 1)[0]
            graphs[name], graph_proofs[name] = decode_graph(apk, schemas, name, bundle)
            print('Recovered', name, len(graphs[name]['nodes']), flush=True)
        names = set(graphs)
        dialogs = [r for r in table('dialog', 'TbDialogInfo') if r['StoryName'] in names]
        options = [r for r in table('story_option_dialog', 'TbStoryOptionInfo') if r['StoryName'] in names]
        role_ids = {r['RoleId'] for r in dialogs if r['RoleId'] > 0}
        roles = [r for r in table('Dialog/dialog_role', 'TbDialogRoleInfo', 'config_luban_dialog') if r['RoleId'] in role_ids]
        if {r['RoleId'] for r in roles} != role_ids:
            raise ValueError('Incomplete Map10 dialogue role closure')
        keys = {f"dialog_{r['StoryName']}_{r['Id']}_{r['Order']}" for r in dialogs}
        keys.update(f"story_{r['StoryName']}_{r['Id']}_option" for r in options)
        localization, language = decode_localization(apk, keys | {f'dialog_role_{i}_name' for i in role_ids}, keys)
        reward_ids = {n['AwardId'] for g in graphs.values() for n in g['nodes'].values() if n['_type'] == 'GetFixAwardNode'}
        rewards = [r for r in table('fixed_reward', 'TbFixedRewardInfo') if r['Id'] in reward_ids]
        if {r['Id'] for r in rewards} != reward_ids:
            raise ValueError('Incomplete Map10 fixed reward closure')
        records = {}
        for path, ptr in apk.container('config_story'):
            name = path.rsplit('/', 1)[-1].removesuffix('.json')
            if path.endswith('.json') and name in names:
                obj = ptr.deref()
                raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
                records[name] = json.loads(raw)
                proofs.append(dict(source=apk.provenance(obj), asset=path, sha256=sha(raw)))
        if set(records) != names:
            raise ValueError('Incomplete Map10 client-exported server records')
        payload = encode(dict(storyRows=rows, graphs=graphs, dialogues=dialogs, dialogRoles=roles,
            storyOptions=options, localization=localization, fixedRewards=rewards, serverRecords=records))
        paths = {code / 'client-source' / (n['_type'] + '.cs') for g in graphs.values() for n in g['nodes'].values()}
        paths.add(code / 'client-source/StoryGraph.cs')
        sources = apk.source.verify_code_files(sorted(paths))
        table_paths = set()
        for name, text in constructors.sources.items():
            if text:
                path = code / 'common-source/Common' / (name + '.cs')
                if not path.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'):
                    path = code / 'common-source/Common.LubanGen' / (name + '.cs')
                table_paths.add(path)
        sources.update(apk.source.verify_code_files(sorted(table_paths)))
        for path in (Path(__file__), ROOT / 'scripts/official_tables.py', ROOT / 'scripts/official_unity_schema.py',
                     ROOT / 'scripts/prepare_current_home_furniture_stories.py', ROOT / 'scripts/prepare_map16_story_source.py',
                     code / 'global-metadata.dat'):
            sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=apk.version, sources=sources, tables=proofs, graphs=graph_proofs,
            language=language, schema_records=schemas.records,
            missingDialogueRows=[dict(story=name, nodeId=n['NodeId'], dialogId=n['DialogId'])
                for name, g in graphs.items() for n in g['nodes'].values()
                if n['_type'] in ('DialogNode', 'OptionDialogNode')
                and not any(r['StoryName'] == name and r['Id'] == n['DialogId'] for r in dialogs)],
            output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=sha(payload)),
            scope='Original graph, text and reward inputs; runtime integration is separate.')
        (work / OUTPUT.name).write_bytes(payload)
        (work / RECEIPT.name).write_bytes(encode(receipt))


def install(work):
    from official_source import OfficialSource
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    raw = (work / OUTPUT.name).read_bytes()
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    if receipt['manifest'] != OfficialSource().version or sha(raw) != receipt['output']['sha256']:
        raise ValueError('Staged Map10 source changed')
    for path, digest in receipt['sources'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Map10 input changed: ' + path)
    if OUTPUT.exists() and (not RECEIPT.is_file() or sha(OUTPUT.read_bytes()) != json.loads(RECEIPT.read_bytes())['output']['sha256']):
        raise ValueError('Preserve changed Map10 output')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    meta(OUTPUT.parent, folder=True)
    OUTPUT.write_bytes(raw)
    meta(OUTPUT)
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else build)(args.workspace)
