"""Decode only the installed Map16 battle-source closure using selected current inputs."""
import argparse
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from official_tables import Constructors
from official_ec_codec import Formats
from official_map_codec import unpack
from prepare_unity_map10_battle_data import map_stage_ids, collect_battle_data, json_bytes
from prepare_unity_map16_battle_data import sha


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    code = official.prepared_path / 'official-code'
    constructors, formats = Constructors(code), Formats(code)
    source_dir = ROOT / 'unity/Assets/Official/World/Map/16/Source'
    target = source_dir.parent / 'map16-battles-source.json'
    previous = json.loads(target.read_bytes())
    assert previous['manifest'] == '884_156692'
    inputs = {}

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return raw

    native = json.loads(read(ROOT / 'assets/reference/official-map/current-map16-definition-source-manifest.json'))
    assert native['manifest'] == official.version
    native_outputs = {row['path']: row['sha256'] for row in native['outputs']}
    current = {}
    for name in ('placement', 'entities', 'templates', 'tables'):
        path = source_dir / (name + '.json')
        raw = read(path)
        assert sha(raw) == native_outputs[path.relative_to(ROOT).as_posix()]
        current[name] = json.loads(raw)
    story_receipt = json.loads(read(ROOT / 'assets/reference/official-map/current-map16-story-source-manifest.json'))
    path = source_dir / 'story-source.json'
    raw = read(path)
    assert sha(raw) == next(row['sha256'] for row in story_receipt['outputs'] if row['path'] == path.relative_to(ROOT).as_posix())
    stories = json.loads(raw)['graphs']
    placement = current['placement']
    classes = {int(row['id']): int(row['entity']) for row in placement['entities']}
    stages = map_stage_ids(16, placement, current['tables'].get('map_stage', []), len(placement['entities']))
    bindings = []
    for identity, components in current['entities'].items():
        template = current['templates'][str(classes[int(identity)])]
        selected = []
        for name, component in components.items():
            if not isinstance(component, dict):
                continue
            if name == 'LoStageBehStageComponent' and not any(key.startswith('StageBehStage') for key in template):
                continue
            ids = list(component.get('StageIds') or [])
            if component.get('StageId'):
                ids.append(component['StageId'])
            if ids:
                assert all(isinstance(value, int) and value > 0 for value in ids)
                stages.update(ids)
                selected.append(dict(Component=name, StageIds=ids))
        if selected:
            bindings.append(dict(PlacementId=int(identity), StageComponents=selected))
    story_bindings = []
    for name, graph in stories.items():
        for node in graph['nodes'].values():
            if node['_type'] == 'StoryStartStageNode':
                stages.add(int(node['StageId']))
                story_bindings.append(dict(Story=name, NodeId=int(node['NodeId']), StageId=int(node['StageId']),
                                           UsePlayerLevel=bool(node['IsUsePlayerLevelAsStageLevel'])))
    assert stages == {row['Id'] for row in previous['stages']}, 'Review changed stage dependencies before expanding installed scope'
    original_inputs = []
    with CurrentNativeApk(official.prepared_path / 'native-conversion', official.version) as apk:
        def table(name, kind):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            original_inputs.append(dict(apk.provenance(obj), asset=name + '.g.bytes', payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data())))
            return constructors.table(raw, kind)
        rows = [row for row in table('stage', 'TbStageInfo') if int(row['Id']) in stages]
        assert stages == {row['Id'] for row in rows}
        arrays = table('stage_monster_array', 'TbStageMonsterArrayInfo')['InfoDict']
        games = {int(row['GameId']) for row in rows}
        scenes = {}
        for path, pointer in apk.container('config_ec'):
            if not re.search(r'/FightStage_part\d+\.g\.bytes$', path):
                continue
            obj = pointer.deref()
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            for parent, identity, components in unpack(raw)[0]:
                if identity not in games:
                    continue
                assert not parent and str(identity) not in scenes
                scenes[str(identity)] = {typ.removeprefix('Common.'): formats.component(typ, value) for typ, value in components}
            original_inputs.append(dict(apk.provenance(obj), asset=path, payload_sha256=sha(raw)))
    arrays, scenes = collect_battle_data(rows, arrays, scenes)
    result = dict(manifest=official.version, mapClassId=16, stages=sorted(rows, key=lambda row: int(row['Id'])),
                  monsterArrays=arrays, battleScenes=scenes, entityStageBindings=bindings, storyStageBindings=story_bindings)
    code_paths = set(formats.sources.values())
    code_paths.update(next(path for path in (code / 'common-source' / folder / (name + '.cs')
        for folder in ('Common', 'Common.LubanGen')) if path.is_file()) for name in constructors.sources)
    original_code = official.verify_code_files(sorted(code_paths))
    for name in ('official-source.json', 'scripts/stage_current_map16_battle_data.py', 'scripts/prepare_unity_map10_battle_data.py',
                 'scripts/official_ec_codec.py', 'scripts/official_map_codec.py', 'scripts/official_tables.py'):
        read(ROOT / name)
    content = json_bytes(result)
    folder = work / 'map16-battles-current'
    folder.mkdir(exist_ok=True)
    (folder / target.name).write_bytes(content)
    proof = dict(manifest=official.version, apk_sha256=official.apk_sha256, mapClassId=16, installed=False,
        inputs=inputs, original_inputs=original_inputs, original_code=original_code,
        output=dict(path=target.relative_to(ROOT).as_posix(), previous_sha256=sha(read(target)), sha256=sha(content),
                    meta_sha256=sha(read(Path(str(target) + '.meta')))),
        counts=dict(stages=len(rows), arrays=len(arrays), scenes=len(scenes), entityStageBindings=len(bindings)))
    (folder / 'source-plan.json').write_bytes(json_bytes(proof))
    print('Staged selected current battle source:', proof['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
