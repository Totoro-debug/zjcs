"""Recover installed Sprite identities from their recorded native generation inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import stage


BASE = 'assets/reference/'
TIMELINE = BASE + 'battle-hud/timeline-source-manifest.json'
ELEMENT = BASE + 'battle-hud/element-feedback-source-manifest.json'
REPORT = BASE + 'battle-hud/report-graphics-source-manifest.json'
PREPARATION = BASE + 'battle-rules/preparation-source-manifest.json'
SUMMON = BASE + 'battle-rules/summon-models-source-manifest.json'
SNOW = BASE + 'official-map/map13-native-prop-parts-source-manifest.json'
TARGET = 'unity/Assets/Official/World/Map/12/Source/native-team-ui-prefabs.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work, history, texture_paths):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    source = OfficialSource()
    read_inputs = {}

    def read(name):
        raw = (ROOT / name).read_bytes()
        read_inputs[name] = sha(raw)
        return json.loads(raw)

    selected = []

    def add(path, receipt, pointer, record, hash_field):
        assert (ROOT / path).is_file() and isinstance(record[hash_field], str) and len(record[hash_field]) == 64
        selected.append(dict(path=path, source_identity=dict(receipt=receipt, pointer=pointer,
            record=record, hash_field=hash_field)))

    timeline = read('unity/Assets/Official/Combat/Timeline/Resources/Combat/battle-timeline.json')
    receipt = read(TIMELINE)
    for item in timeline['sprites']:
        pid = item['key'].rsplit(':', 1)[1]
        index, row = next((i, r) for i, r in enumerate(receipt['inputs']) if r['path_id'] == pid)
        add('unity/Assets/Official/Combat/Timeline/Native/Sprites/' + item['name'] + '.asset',
            TIMELINE, '/inputs/' + str(index), row, 'object_sha256')
    receipt = read(ELEMENT)
    for prefix in ('3b304bd55b9428e1', 'ab0ba418a29e66a5', 'e9f07f5f7e9b5f36'):
        index, row = next((i, r) for i, r in enumerate(receipt['inputs']) if r.get('sha256', '').startswith(prefix))
        add('unity/Assets/Official/Combat/ElementFeedback/Resources/Combat/ElementFeedback/Sprite_' + prefix + '.asset',
            ELEMENT, '/inputs/' + str(index), row, 'sha256')
    receipt = read(REPORT)
    index, row = next((i, r) for i, r in enumerate(receipt['inputs']) if r.get('object_sha256', '').startswith('e372c6541c0d19be'))
    add('unity/Assets/Official/Combat/BattleReport/Graphics/Sprite_e372c6541c0d19be.asset', REPORT,
        '/inputs/' + str(index), row, 'object_sha256')
    receipt = read(PREPARATION)
    index, row = next((i, r) for i, r in enumerate(receipt['inputs']) if r.get('type') == 'Sprite')
    add('unity/Assets/Official/Combat/Preparation/ImgChangeBattlePosArea.asset', PREPARATION,
        '/inputs/' + str(index), row, 'object_sha256')
    receipt = read(SUMMON)
    add('unity/Assets/Official/Combat/Summons/G_3181.sprite.asset', SUMMON,
        '/portrait_uv_recovery', receipt['portrait_uv_recovery'], 'sprite_object_sha256')
    receipt = read(SNOW)
    add('unity/Assets/Official/World/Map/13/NativePropPartsArt/Building_tree_snow.sprite.asset', SNOW,
        '/sprite_sources/0', receipt['sprite_sources'][0], 'payload_sha256')
    receipt = read(TARGET)
    geometry = read('unity/Assets/Official/World/Map/12/Source/team-target-sprite-geometry.json')
    target, = [r for r in geometry['sprites'] if r['name'] == 'ImgArrow']
    index, row = next((i, r) for i, r in enumerate(receipt['externalReferences']) if r['identity'] == target['identity'])
    add('unity/' + target['path'], TARGET, '/externalReferences/' + str(index), row, 'payload_sha256')
    assert len(selected) == len({r['path'] for r in selected}) == 18
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for item in selected:
            original = item['source_identity']['record']
            previous = original.get('source', original)
            obj, = [o for o in apk.objects(previous['bundle']) if str(o.path_id) == previous['path_id']]
            assert obj.type.name == 'Sprite'
            fields = obj.read_typetree(check_read=True)
            key, local = fields['m_RenderDataKey']
            item['current'] = [dict(cab=obj.assets_file.name.lower(), path_id=str(obj.path_id), name=fields['m_Name'],
                render_key=''.join(f"{key['data[' + str(i) + ']']:08x}"[::-1] for i in range(4)),
                render_local_id=local, object_sha256=sha(obj.get_raw_data()), source=apk.provenance(obj))]
    selection = work / 'selection.json'
    selection.write_bytes((json.dumps(dict(selected=selected), ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    stage(selection, history, texture_paths, work, allow_png_container_change=True, allow_sprite_format_change=True)
    path = work / 'sprite-plan.json'
    plan = json.loads(path.read_bytes())
    for name, digest in read_inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
        plan['inputs'][name] = digest
    name = 'scripts/prepare_current_aliased_sprite_selection.py'
    plan['tools'][name] = sha((ROOT / name).read_bytes())
    plan['operation'] += ' Historical source identity records recover generated aliases; current object name, complete render key and raw hash are independently checked before conversion.'
    path.write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recovered current native identities:', len(selected), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--history', required=True, type=Path)
    parser.add_argument('--texture-paths', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.history, args.texture_paths)
