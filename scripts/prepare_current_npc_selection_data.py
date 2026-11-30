"""Stage current NPC selection/loadout tables using their exact generated constructors."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity, work_directory


TABLES = ('npc', 'npc_level_detail', 'npc_profession_detail', 'player_robot_invite', 'item', 'skill_rank', 'game_settings')


def stage(work):
    work = work_directory(work)
    folder = work / 'current-npc-selection-data'
    folder.mkdir(exist_ok=True)
    apk = Apk.current()
    try:
        code = apk.source.prepared_path / 'official-code'
        constructors = Constructors(code)
        mapping = {name.rsplit('/',1)[-1]:kind for kind,name in
            re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        missing = set(TABLES)-mapping.keys()
        if missing: raise ValueError('Locate exact current selection table names: '+str(sorted(missing)))
        objects = {}
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset': continue
            name = obj.read(check_read=False).m_Name.rsplit('/',1)[-1]
            if name[:-2] in TABLES and name.endswith('.g'):
                if name in objects: raise ValueError('Ambiguous native selection input: '+name)
                objects[name] = obj
        tables = {}; inputs = {}
        for name in TABLES:
            obj = objects[name+'.g']; raw=obj.read(check_read=False).m_Script.encode('utf-8','surrogateescape')
            tables[name] = constructors.table(raw,mapping[name])
            if not tables[name]: raise ValueError('Empty current selection table: '+name)
            inputs[name]=dict(source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
                payload_sha256=hashlib.sha256(raw).hexdigest(),constructor=mapping[name])
            print('Decoded current selection input:',name,flush=True)
        sources=[]
        for name,text in constructors.sources.items():
            if not text: continue
            path=code/'common-source/Common'/(name+'.cs')
            if not path.is_file() or name in ('Pos2d','Vector2','Vector3'):
                path=code/'common-source/Common.LubanGen'/(name+'.cs')
            sources.append(path)
        apk.source.verify_code_files(sources)
        output=folder/'selection-data.json'
        output.write_bytes((json.dumps(dict(manifest=apk.version,tables=tables),ensure_ascii=False,separators=(',',':'))+'\n').encode())
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            decoder=identity(ROOT/'scripts/official_tables.py'),inputs=inputs,constructors=[identity(path)for path in sources],
            metadata=identity(code/'global-metadata.dat'),output=identity(output),
            scope='Current native tables staged for the existing local NPC selection presenter. No production catalog or gameplay state changed; selection/skill providers still require explicit binding and runtime validation.')
        (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged exact current NPC selection inputs without changing production data.')
    finally:
        apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
