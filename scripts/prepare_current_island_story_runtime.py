"""Project individually integrated current island graphs into the shared runtime schema."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

SOURCE = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
SOURCE_RECEIPT = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
OUTPUT = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/current-stories.json'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-story-runtime-source-manifest.json'
INTEGRATED = ('FirstBattle',)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8')


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def project_node(node_id, source):
    # The complete original node stays in sourceJson. These fields are the
    # shared dispatcher schema's aliases, not a second set of story rules.
    value = dict(id=int(node_id), type=source['_type'], sourceJson=json.dumps(source, ensure_ascii=False, separators=(',', ':')))
    aliases = {
        'dialogId': ('DialogId', -1), 'entityClassId': ('EntityClassId', 0),
        'count': ('Count', 0), 'storyStatus': ('Status', source.get('State', 0)),
        'storyName': ('StoryName', source.get('Name', '')), 'seconds': ('Seconds', 0),
        'duration': ('Duration', 0), 'viewSizeOffset': ('ViewSizeOffset', 0),
        'range': ('Range', 1), 'selectGetType': ('SelectGetType', -1),
        'loEntityId': ('LoEntityId', 0), 'mapClassId': ('MapClassId', 0),
        'regionId': ('RegionId', 0), 'direction': ('Direction', 0),
        'tag': ('Tag', ''), 'registerKey': ('RegisterKey', ''),
    }
    for target, (original, default) in aliases.items():
        value[target] = source.get(original, default)
    for target, original in (('position', 'Pos'), ('destination', 'Destination'), ('moveTarget', 'MoveToTargetPos'), ('offset', 'Offset')):
        position = source.get(original) or {}
        for axis in ('X', 'Y'):
            value[target + axis] = position.get(axis if original in ('Pos', 'Destination') else axis.lower(), 0)
    value['moveSpeed'] = (source.get('MoveBehaviour') or {}).get('Speed', 4)
    for target, original in (('needHideUi', 'NeedHideUi'), ('needShowUi', 'NeedShowUi'),
                             ('movable', 'Movable'), ('waitPlayableStop', 'IsWaitPlayableStop')):
        value[target] = bool(source.get(original, False))
    value['ports'] = [dict(name=name, connections=[dict(nodeId=int(c['node']), port=c['port'])
        for c in port.get('connections', []) if c.get('node')]) for name, port in source.get('ports', {}).items()]
    return value


def build():
    proof = json.loads(SOURCE_RECEIPT.read_bytes())
    identity = record(SOURCE)
    if proof['manifest'] != OfficialSource().version or proof['output'] != identity:
        raise ValueError('Current island graph source receipt differs')
    data = json.loads(SOURCE.read_bytes())
    home_condition = data['graphs']['FirstEnterMap']['nodes']['12']
    home_transition = data['graphs']['FirstEnterMap']['nodes']['2']
    island_condition = data['graphs']['FirstBattle']['nodes']['14']
    if (home_condition['_type'], home_condition['SceneType'],
        home_transition['_type'], home_transition['DefaultMapClassId'],
        island_condition['_type'], island_condition['MapClassId'], island_condition['RegionId']) != (
        'PlayerOnSceneConditionNode', 2, 'HomeToMapNode', 10, 'PlayerOnMapConditionNode', 10, 0):
        raise ValueError('Review the original home-to-island story entry boundary')
    rows = {row['StoryName']: row for row in data['storyRows']}
    stories, roles = [], set()
    for name in INTEGRATED:
        graph, row = data['graphs'][name], rows[name]
        nodes = [project_node(key, node) for key, node in sorted(graph['nodes'].items(), key=lambda pair: int(pair[0]))]
        starts = [node['id'] for node in nodes if node['type'] == 'StartStoryNode']
        if len(starts) != 1:
            raise ValueError('Original story must have one direct start: ' + name)
        groups = {}
        for line in data['dialogues']:
            if line['StoryName'] != name:
                continue
            if line['DialogType'] not in (0, 1, 2):
                raise ValueError('Unsupported original dialogue type')
            text_key = f"dialog_{name}_{line['Id']}_{line['Order']}"
            translated = dict(line, DialogType=('None', 'Voice', 'Text')[line['DialogType']], Text=data['localization'][text_key])
            groups.setdefault(line['Id'], []).append(translated)
            if line['RoleId'] > 0:
                roles.add(line['RoleId'])
        stories.append(dict(key=name, maxCount=row['MaxCount'], entryNodeId=starts[0],
            graphJson=json.dumps(graph, ensure_ascii=False, separators=(',', ':')),
            nodes=nodes, dialogueGroups=[dict(Id=key, Lines=sorted(lines, key=lambda line: line['Order']))
                for key, lines in sorted(groups.items())]))
    output = dict(manifest=proof['manifest'], mapClassId=10, sourceSha256=identity['sha256'],
        storyRows=[rows[name] for name in INTEGRATED], stories=stories,
        dialogRoles=[dict(role, RoleName=data['localization'][f"dialog_role_{role['RoleId']}_name"])
            for role in data['dialogRoles'] if role['RoleId'] in roles])
    enum = OfficialSource().prepared_path / 'official-code/common-source/Common/DialogType.cs'
    scene_enum = OfficialSource().prepared_path / 'official-code/game-framework-source/GameFramework/SceneType.cs'
    stage_fast_contract = OfficialSource().prepared_path / 'official-code/common-source/Common/IStageBehStageFast.cs'
    OfficialSource().verify_code_files([enum, scene_enum, stage_fast_contract])
    if 'GetMapFastType(int state = 0)' not in stage_fast_contract.read_text('utf8'):
        raise ValueError('Review the current original fast-stage default state parameter')
    if [line.strip().rstrip(',') for line in enum.read_text('utf8').splitlines() if line.strip().rstrip(',') in ('None', 'Voice', 'Text')] != ['None', 'Voice', 'Text']:
        raise ValueError('Current dialogue enum differs')
    scene_names = ('None', 'Login', 'Home', 'Map', 'Fight', 'Loading', 'Test')
    if tuple(line.strip().rstrip(',') for line in scene_enum.read_text('utf8').splitlines()
             if line.strip().rstrip(',') in scene_names) != scene_names:
        raise ValueError('Current scene enum differs; review the story entry boundary')
    OUTPUT.write_bytes(encode(output))
    metadata = Path(str(OUTPUT) + '.meta')
    if not metadata.exists():
        metadata.write_bytes(('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs/current-island-story-runtime').hexdigest() + '\n').encode('utf8'))
    RECEIPT.write_bytes(encode(dict(manifest=proof['manifest'], inputs=[record(SOURCE), record(SOURCE_RECEIPT), record(enum), record(scene_enum), record(stage_fast_contract)],
        tools=[record(Path(__file__).resolve())], outputs=[record(OUTPUT), record(metadata)],
        bindings=[record(ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline' / name)
            for name in ('OfficialIslandStoryCatalog.cs', 'OfficialMainlineMapRuntime.Data.cs',
                         'OfficialMainlineMapRuntime.Lifecycle.cs', 'OfficialMainlineMapRuntime.Map10.cs')]
            + [record(ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14RadarFastKill/NativeMap14RadarFastKillQueries.cs')],
        entry_route=dict(home_condition=home_condition, home_transition=home_transition, island_condition=island_condition),
        scope='Only listed stories replace their historical records in the shared map dispatcher. Original node JSON, ports, metadata, dialogue ordering and role identity are retained. Flow and native UI integration require runtime verification.')))
    print('Current island runtime stories:', ', '.join(INTEGRATED))


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
