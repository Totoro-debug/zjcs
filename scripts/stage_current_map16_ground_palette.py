"""Project the current native Tilemap RGB delta into the existing ground prefab."""
import argparse
import copy
import json
from pathlib import Path
import re
import struct

import yaml
from official_source import ROOT
from official_apk import Apk, UnityPy
from prepare_unity_map10_battle_data import json_bytes
from prepare_unity_map16_battle_data import sha


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    folder = work / 'map16-ground-current'
    plan_raw = (folder / 'plan.json').read_bytes()
    plan = json.loads(plan_raw)
    item, = [row for row in plan['items'] if row['kind'] == 'ground']
    difference, = item['field_differences']
    assert item['changed_objects'] == [difference['path_id']] and difference['type'] == 'Tilemap'
    assert item['same_external_table'] and item['old_counts'] == item['current_counts']
    before, after = difference['previous'], difference['current']
    previous_color, current_color = before['m_TileColorArray'][9]['m_Data'], after['m_TileColorArray'][9]['m_Data']
    assert previous_color.keys() == current_color.keys() == {'r', 'g', 'b', 'a'}
    normalized = copy.deepcopy(after)
    for channel in ('r', 'g', 'b'):
        assert previous_color[channel] != current_color[channel]
        normalized['m_TileColorArray'][9]['m_Data'][channel] = previous_color[channel]
    assert normalized == before, 'Only the original three RGB values may change'
    target = ROOT / item['path']
    raw = target.read_bytes()
    assert sha(raw) == item['sha256']
    sections = list(re.finditer(rb'(?m)^--- !u!(\d+) &(-?\d+)\r?$', raw))
    documents = {int(match[2]): (int(match[1]), match.end(), sections[index + 1].start() if index + 1 < len(sections) else len(raw))
                 for index, match in enumerate(sections)}
    def load(identity):
        _, start, end = documents[identity]
        return yaml.load(raw[start:end], Loader=yaml.CSafeLoader)
    f32 = lambda value: struct.pack('<f', value)
    def same_palette(a, b):
        return len(a) == len(b) and all(left.keys() == right.keys() and left['m_RefCount'] == right['m_RefCount']
            and all(f32(left['m_Data'][key]) == f32(right['m_Data'][key]) for key in ('r', 'g', 'b', 'a')) for left, right in zip(a, b))
    candidates = []
    for identity, (kind, start, end) in documents.items():
        if kind != 1839735485 or b'0.788188' not in raw[start:end]:
            continue
        data = load(identity)['Tilemap']
        if same_palette(data['m_TileColorArray'], before['m_TileColorArray']):
            candidates.append((identity, data, start, end))
    identity, data, start, end = candidates[0]
    assert len(candidates) == 1, 'Require a unique complete original palette match'
    owner = data['m_GameObject']['fileID']
    local_path = []
    while owner:
        go = load(owner)['GameObject']
        local_path.append(go['m_Name'])
        transforms = [row['component']['fileID'] for row in go['m_Component'] if documents[row['component']['fileID']][0] in (4, 224)]
        transform_id, = transforms
        transform = next(iter(load(transform_id).values()))
        father = transform['m_Father']['fileID']
        owner = next(iter(load(father).values()))['m_GameObject']['fileID'] if father else 0
    origin = item['historical_source']
    old_raw = (ROOT / ('.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle')).read_bytes()
    assert sha(old_raw) == origin['bundle_sha256']
    old_env = UnityPy.load(Apk.decode(old_raw))
    native, = [obj for obj in old_env.objects if str(obj.path_id) == difference['path_id']]
    owner = native.assets_file.objects[before['m_GameObject']['m_PathID']]
    native_path = []
    while owner:
        go = owner.read()
        native_path.append(go.m_Name)
        transform, = [pair.component.read() for pair in go.m_Component if pair.component.type.name in ('Transform', 'RectTransform')]
        owner = transform.m_Father.read().m_GameObject.deref() if transform.m_Father.path_id else None
    assert native_path == local_path, 'Native and installed tilemap hierarchy paths must match'
    text = raw[start:end]
    palette, = list(re.finditer(rb'(?ms)^  m_TileColorArray:\r?\n.*?(?=^  [A-Za-z_]|\Z)', text))
    color_rows = list(re.finditer(rb'(?m)^    m_Data: \{([^}\r\n]+)\}\r?$', palette[0]))
    assert len(color_rows) == len(before['m_TileColorArray'])
    color = color_rows[9]
    updated_color = ', '.join(channel + ': ' + format(current_color[channel], '.9g') for channel in ('r', 'g', 'b', 'a')).encode()
    begin, finish = start + palette.start() + color.start(1), start + palette.start() + color.end(1)
    replacement = raw[:begin] + updated_color + raw[finish:]
    changed_doc = yaml.load(text[:palette.start() + color.start(1)] + updated_color + text[palette.start() + color.end(1):], Loader=yaml.CSafeLoader)['Tilemap']
    assert same_palette(changed_doc['m_TileColorArray'], after['m_TileColorArray'])
    changed_doc['m_TileColorArray'][9]['m_Data'] = data['m_TileColorArray'][9]['m_Data']
    assert changed_doc == data, 'Preserve all other installed tilemap fields and references'
    (folder / 'current-ground.prefab').write_bytes(replacement)
    (folder / 'palette-plan.json').write_bytes(json_bytes(dict(manifest=plan['manifest'], apk_sha256=plan['apk_sha256'],
        graph_plan_sha256=sha(plan_raw), format_changed=False,
        native_tilemap_path_id=difference['path_id'], local_file_id=identity, owner_path=list(reversed(native_path)),
        property='m_TileColorArray[9].m_Data', previous=previous_color, current=current_color,
        inputs={Path(__file__).relative_to(ROOT).as_posix(): sha(Path(__file__).read_bytes())},
        output=dict(path=item['path'], previous_sha256=sha(raw), sha256=sha(replacement), meta_sha256=item['meta_sha256']))))
    print('Staged exact current Tilemap RGB values:', '/'.join(reversed(native_path)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
