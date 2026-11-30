"""Recover the current official creation-to-island story closure, without executing game assemblies."""
import argparse
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors
from official_unity_schema import ScriptSchemas
from prepare_current_home_furniture_stories import decode_graph, sha
from prepare_map16_story_source import decode_localization
from prepare_unity_map13_sources import encode, meta


OUTPUT = ROOT / 'unity/Assets/Official/Home/Source/initial-mainline-stories.json'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-mainline-source-manifest.json'


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    apk = Apk.current()
    code = apk.source.prepared_path / 'official-code'
    constructors, schemas = Constructors(code), ScriptSchemas(code_root=code)
    proofs = []

    def table(name, constructor, bundle='config_luban'):
        obj = apk.asset(bundle, '/' + name + '.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        proofs.append(dict(source=apk.provenance(obj), table=name, sha256=sha(raw)))
        return constructors.table(raw, constructor)

    rows = [r for r in table('story', 'TbStoryInfo')
            if r['ResPath'].startswith('Map10Story/BasicGuide/') and 0 <= r['Order'] <= 6]
    print('Official order:', [(r['Order'], r['StoryName']) for r in rows], flush=True)
    graphs, graph_proofs = {}, {}
    for row in rows:
        bundle = 'defaultpackage_assets_scriptableconfig_story_' + row['ResPath'].rsplit('/', 1)[0].replace('/', '_').lower() + '.bundle'
        name = row['StoryName']
        graphs[name], graph_proofs[name] = decode_graph(apk, schemas, name, bundle)
    names = set(graphs)
    dialogs = [r for r in table('dialog', 'TbDialogInfo') if r['StoryName'] in names]
    options = [r for r in table('story_option_dialog', 'TbStoryOptionInfo') if r['StoryName'] in names]
    role_ids = {r['RoleId'] for r in dialogs if r['RoleId'] > 0}
    roles = [r for r in table('Dialog/dialog_role', 'TbDialogRoleInfo', 'config_luban_dialog') if r['RoleId'] in role_ids]
    keys = {f"dialog_{r['StoryName']}_{r['Id']}_{r['Order']}" for r in dialogs}
    keys.update(f"story_{r['StoryName']}_{r['Id']}_option" for r in options)
    localization, language = decode_localization(apk, keys | {f'dialog_role_{i}_name' for i in role_ids}, keys)
    dialogues = {}
    for row in dialogs:
        dialogues.setdefault(row['StoryName'], {}).setdefault(str(row['Id']), []).append(row)
    reward_ids = {n['AwardId'] for g in graphs.values() for n in g['nodes'].values() if n['_type'] == 'GetFixAwardNode'}
    rewards = [r for r in table('fixed_reward', 'TbFixedRewardInfo') if r['Id'] in reward_ids]
    if {r['Id'] for r in rewards} != reward_ids:
        raise ValueError('Incomplete original fixed reward closure')
    records = {}
    for path, ptr in apk.container('config_story'):
        name = path.rsplit('/', 1)[-1].removesuffix('.json')
        if path.endswith('.json') and name in names:
            obj = ptr.deref()
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            records[name] = json.loads(raw)
            proofs.append(dict(source=apk.provenance(obj), asset=path, sha256=sha(raw)))
    if set(records) != names:
        raise ValueError('Incomplete original story server records')
    payload = encode(dict(storyRows=rows, graphs=graphs, dialogues=dialogues,
        dialogRoles=roles, storyOptions=options, localization=localization,
        fixedRewards=rewards, serverRecords=records))
    source_paths = {code / 'client-source' / (n['_type'] + '.cs') for g in graphs.values() for n in g['nodes'].values()}
    source_paths.update(code / 'client-source' / name for name in (
        'StoryUtils.cs', 'MainUIPanelBase.cs', 'CharacterPanel.cs', 'CharacterPanelSkillPanel.cs'))
    source_paths.add(code / 'framework-firstpass-source/WindowType.cs')
    for name, text in constructors.sources.items():
        if not text:
            continue
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        source_paths.add(path)
    sources = apk.source.verify_code_files(sorted(source_paths))
    for path in (Path(__file__), ROOT / 'scripts/official_tables.py',
                 ROOT / 'scripts/official_unity_schema.py', ROOT / 'scripts/prepare_current_home_furniture_stories.py',
                 ROOT / 'scripts/prepare_map16_story_source.py', code / 'global-metadata.dat'):
        sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt = dict(manifest=apk.version, sources=sources, tables=proofs, graphs=graph_proofs,
        language=language, schema_records=schemas.records,
        output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=sha(payload)))
    (work / OUTPUT.name).write_bytes(payload)
    (work / RECEIPT.name).write_bytes(encode(receipt))
    print('Recovered nodes:', {name: len(g['nodes']) for name, g in graphs.items()}, flush=True)


def install(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    raw = (work / OUTPUT.name).read_bytes()
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    from official_source import OfficialSource
    if receipt['manifest'] != OfficialSource().version:
        raise ValueError('Staged initial mainline source is no longer current')
    if sha(raw) != receipt['output']['sha256']:
        raise ValueError('Staged initial mainline payload changed')
    for path, digest in receipt['sources'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Initial mainline input changed: ' + path)
    OUTPUT.write_bytes(raw)
    meta(OUTPUT)
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
