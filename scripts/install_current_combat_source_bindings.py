"""Install verified current source hashes in the existing combat catalogs."""
from official_source import current_version
import argparse, hashlib, json, subprocess
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource

RECEIPT='assets/reference/battle-hud/current-native-source-bindings-source-manifest.json'
STAGES=(('current-timeline-binding-stage','OfficialBattleTimelineAssets.asset'),
        ('current-hud-material-binding-stage','OfficialBattleHudMaterialAssets.asset'))

def sha(raw): return hashlib.sha256(raw).hexdigest()

def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    assert not (ROOT/RECEIPT).exists()
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    plans=[]
    for folder,name in STAGES:
        directory=work/folder; plan=json.loads((directory/'plan.json').read_bytes()); row=plan['output']
        assert plan['manifest']==current_version() and row['path'] not in dirty and row['path']+'.meta' not in dirty
        for path,digest in plan['inputs'].items():
            assert path not in dirty and sha((ROOT/path).read_bytes())==digest,('Changed source',path)
        candidate=(directory/name).read_bytes()
        assert sha(candidate)==row['sha256'] and sha((ROOT/row['path']).read_bytes())==row['previous_sha256']
        assert sha((ROOT/(row['path']+'.meta')).read_bytes())==row['meta_sha256']
        plans.append((plan,candidate))
    source=OfficialSource(); assert source.version==current_version()
    generator='scripts/install_current_combat_source_bindings.py'; generator_hash=sha((ROOT/generator).read_bytes())
    for plan,candidate in plans:
        row=plan['output']; target=ROOT/row['path']
        assert sha(target.read_bytes())==row['previous_sha256']
        target.write_bytes(candidate)
        assert sha(target.read_bytes())==row['sha256']
    receipt=dict(manifest=source.version,apk_sha256=source.apk_sha256,
                 generator=dict(path=generator,sha256=generator_hash),
                 bindings=[plan for plan,_ in plans],
                 operation='Update only the existing timeline and HUD material catalog hashes to their already installed current texture and shader source configurations; preserve all other serialized fields and GUIDs.')
    (ROOT/RECEIPT).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed current timeline and HUD material source bindings.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);install(parser.parse_args().work)
