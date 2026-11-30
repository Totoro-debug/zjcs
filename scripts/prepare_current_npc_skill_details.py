"""Recover current NPC skill-detail inputs without altering installed player UI data."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_current_battle_hud import identity, work_directory


TABLES = ('skill', 'profession_base', 'item_source', 'skill_rank', 'game_settings')


def stage(work):
    work = work_directory(work)
    folder = work / 'current-npc-skill-details'
    folder.mkdir(exist_ok=True)
    selection_path = work / 'current-npc-selection-data/selection-data.json'
    images_path = work / 'current-npc-selection-images/source-manifest.json'
    selection = json.loads(selection_path.read_bytes())
    images = json.loads(images_path.read_bytes())
    apk = Apk.current()
    try:
        if selection['manifest'] != apk.version or images['manifest'] != apk.version:
            raise ValueError('Use the selected current NPC input snapshot')
        if images['data'] != identity(selection_path):
            raise ValueError('NPC image/loadout source identities differ')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
            re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        missing = set(TABLES) - mapping.keys()
        if missing:
            raise ValueError('Resolve exact current detail tables: ' + str(sorted(missing)))
        objects = {}
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read(check_read=False).m_Name.rsplit('/', 1)[-1]
            if name.endswith('.g') and name[:-2] in TABLES:
                if name in objects:
                    raise ValueError('Ambiguous current detail table: ' + name)
                objects[name] = obj
        tables, inputs = {}, {}
        for name in TABLES:
            obj = objects[name + '.g']
            raw = obj.read(check_read=False).m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            inputs[name] = dict(source=apk.provenance(obj),
                object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
                payload_sha256=hashlib.sha256(raw).hexdigest(), constructor=mapping[name])
            print('Decoded current NPC detail input:', name, flush=True)
        profession_ids = set(images['profession_detail_ids'])
        skill_ids = {skill for row in selection['tables']['npc_profession_detail']
            if row['ClassId'] in profession_ids
            for key in ('ActiveSkills', 'PassiveSkills') for skill in row[key]}
        indexed = {row['ClassId']: row for row in tables['skill']}
        if skill_ids - indexed.keys():
            raise ValueError('Missing actual current NPC skill rows: ' + str(sorted(skill_ids - indexed.keys())))
        import msgpack
        obj = apk.asset('defaultpackage_assets_config_ec.bundle', '/SkillItemRangeInfos.g.bytes')
        raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        decoded = msgpack.unpackb(raw, raw=False, strict_map_key=False)
        if len(decoded) != 1 or not isinstance(decoded[0], dict):
            raise ValueError('Unexpected native skill range map')
        ranges = {str(key): value for key, value in decoded[0].items()}
        active_types = set(tables['game_settings']['ActiveSkillTypes'])
        item_rows = {row['ClassId']: row for row in selection['tables']['item'] if row['ClassId'] in skill_ids}
        active_ids = {key for key in skill_ids if item_rows[key]['ItemType'] in active_types}
        if active_ids - set(map(int, ranges)):
            raise ValueError('Resolve current active NPC skill ranges: ' + str(sorted(active_ids - set(map(int, ranges)))))
        inputs['ranges'] = dict(source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            payload_sha256=hashlib.sha256(raw).hexdigest())
        code = apk.source.prepared_path / 'official-code'
        paths = []
        for name, text in constructors.sources.items():
            if not text:
                continue
            path = code / 'common-source/Common' / (name + '.cs')
            if not path.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'):
                path = code / 'common-source/Common.LubanGen' / (name + '.cs')
            paths.append(path)
        paths.extend(code / 'client-source' / (name + '.cs') for name in (
            'SkillDetailDialog', 'ItemDetailDialog', 'SkillDetailDialogRangeUI',
            'SkillPanelPropPanel', 'SkillDetailDialogSkillTagGridLayout'))
        paths.append(code / 'common-source/Common/ESkillTag.cs')
        apk.source.verify_code_files(paths)
        output = folder / 'detail-data.json'
        payload = dict(manifest=apk.version, skill_ids=sorted(skill_ids),
            items=[item_rows[key] for key in sorted(skill_ids)],
            skills=[indexed[key] for key in sorted(skill_ids)],
            ranges={str(key): ranges[str(key)] for key in sorted(active_ids)}, tables=tables)
        output.write_bytes((json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            generator=identity(Path(__file__).resolve()), decoder=identity(ROOT / 'scripts/official_tables.py'),
            selection=identity(selection_path), images=identity(images_path), inputs=inputs,
            code=[identity(path) for path in paths], output=identity(output),
            scope='Exact current NPC skill-detail tables and active range data staged only. '
                  'No installed detail UI, formulas, player state or popup behavior is replaced by this extraction.')
        (folder / 'source-manifest.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
        print('Staged current NPC detail data:', len(skill_ids), 'skills;', len(active_ids), 'active ranges.', flush=True)
    finally:
        apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
