"""Bind existing daily challenge battle stages to the current official source."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import unpack
from prepare_unity_npc_adventure_battle_data import source_tables
import prepare_unity_daily_challenge_battles as generator

DATA = 'unity/Assets/Game/Resources/DailyChallenges/battle-stages.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/World/OfflineDailyChallengeBattleCatalog.cs'
HISTORY = 'assets/reference/daily-challenges/battle-stages-serialization-source-manifest.json'
RECEIPT = 'assets/reference/daily-challenges/current-battle-stages-source-manifest.json'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (DATA, DATA+'.meta', LOADER, HISTORY): assert path not in dirty, path
    assert not (ROOT/RECEIPT).exists()
    old_raw=(ROOT/DATA).read_bytes(); old=json.loads(old_raw)
    history_raw=(ROOT/HISTORY).read_bytes(); history=json.loads(history_raw)
    meta_raw=(ROOT/(DATA+'.meta')).read_bytes(); loader_raw=(ROOT/LOADER).read_bytes()
    assert old['manifest']==history['manifest']=='854_156383'
    assert history['outputs'][DATA]['sha256']==sha(old_raw)
    folder=work/'daily-battle-stage';folder.mkdir(exist_ok=False)
    with Apk.current() as apk:
        assert apk.version=='911_156995'
        tables,inputs=source_tables(apk,apk.source.prepared_path)
        ids=set(generator.STAGE_IDS);stages=[row for row in tables['stage'] if row['Id'] in ids]
        assert len(stages)==len(ids) and {x['Id'] for x in stages}==ids
        games={int(x['GameId']) for x in stages}; arrays=tables['stage_monster_array']['InfoDict']
        bank=apk.bundle_records['defaultpackage_assets_config_ec.bundle']
        verified=apk.reader.read('DefaultPackage',bank['name']);raw=verified.data
        assert raw is not None and len(raw)==bank['size'] and hashlib.md5(raw).hexdigest()==bank['hash']
        formats=Formats(apk.source.prepared_path/'official-code')
        loaded=apk.env.load_file(apk.decode(raw),name='current-daily-challenge-battles')
        container={path:pointer for asset in loaded.files.values() if hasattr(asset,'container') for path,pointer in asset.container.items()}
        scenes={};sources=[]
        for path,pointer in container.items():
            if not re.search(r'/FightStage_part\d+\.g\.bytes$',path): continue
            payload=pointer.deref().read().m_Script.encode('utf-8','surrogateescape')
            for parent,identity,components in unpack(payload)[0]:
                if int(identity) not in games: continue
                assert not parent and str(identity) not in scenes
                scenes[str(identity)]={kind.removeprefix('Common.'):formats.component(kind,value) for kind,value in components}
            sources.append({'asset':path,'sha256':sha(payload)})
        assert {int(x) for x in scenes}==games
        formatter_sources=apk.source.verify_code_files(sorted(set(formats.sources.values())))
        bundle_source=dict(verified.provenance);apk_hash=apk.source.apk_sha256
    generator.RULES=folder/'rules.json';generator.BATTLES=folder/'battles.json'
    generator.OUTPUT=folder/'battle-stages.json';generator.RECEIPT=folder/'generated-receipt.json'
    generator.RULES.write_text(json.dumps({'stage':stages}),encoding='utf-8')
    generator.BATTLES.write_text(json.dumps({'stages':scenes,'formations':arrays}),encoding='utf-8')
    generator.main()
    current=json.loads(generator.OUTPUT.read_bytes());current['manifest']='911_156995'
    assert set(old)==set(current) and all(old[k]==current[k] for k in old if k!='manifest')
    payload=(json.dumps(current,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8')
    before=b'public const string ExpectedManifest = "854_156383";'
    after=b'public const string ExpectedManifest = "911_156995";'
    assert loader_raw.count(before)==1;new_loader=loader_raw.replace(before,after)
    assert (ROOT/DATA).read_bytes()==old_raw and (ROOT/(DATA+'.meta')).read_bytes()==meta_raw
    assert (ROOT/LOADER).read_bytes()==loader_raw and (ROOT/HISTORY).read_bytes()==history_raw
    for row in inputs:
        if 'path' in row and 'sha256' in row: assert sha((ROOT/row['path']).read_bytes())==row['sha256'],row['path']
    for path,digest in formatter_sources.items(): assert sha((ROOT/path).read_bytes())==digest,path
    proof={'manifest':'911_156995','apk_sha256':apk_hash,'inputs':inputs,
           'ec_bundle':bundle_source,'ec_assets':sources,'formatter_sources':formatter_sources,
           'history':{'path':HISTORY,'sha256':sha(history_raw)},
           'generator':{'path':'scripts/prepare_unity_daily_challenge_battles.py','sha256':sha(Path(generator.__file__).read_bytes())},
           'binding_tool':{'path':Path(__file__).relative_to(ROOT).as_posix(),'sha256':sha(Path(__file__).read_bytes())},
           'stage_ids':sorted(ids),'game_ids':sorted(games),
           'operation':'Reconstruct only the existing daily stages, scenes and formations from the current source; all data fields and serialization match.',
           'outputs':{DATA:sha(payload),LOADER:sha(new_loader)},
           'previous_outputs':{DATA:sha(old_raw),LOADER:sha(loader_raw)},'meta_sha256':sha(meta_raw)}
    (ROOT/DATA).write_bytes(payload);(ROOT/LOADER).write_bytes(new_loader)
    (ROOT/RECEIPT).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('Bound the four existing daily battle stages to identical current data.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    bind(parser.parse_args().work)
