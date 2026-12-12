"""Stage the current material source hash in the existing battle HUD catalog."""
from official_source import current_version
import argparse, copy, hashlib, json, re, subprocess
from pathlib import Path
from official_apk import ROOT

CATALOG='unity/Assets/Official/Combat/HudMaterials/Resources/Combat/OfficialBattleHudMaterialAssets.asset'
SOURCE='unity/Assets/Official/Combat/HudMaterials/Resources/Combat/battle-hud-materials.json'
HISTORY='assets/reference/battle-hud/materials-native-source-manifest.json'
CURRENT='assets/reference/current-material-png-dependencies-source-manifest.json'
PNG='assets/reference/current-single-mip-png-materials-source-manifest.json'
REVISION='e9ecd4000d'

def sha(raw): return hashlib.sha256(raw).hexdigest()

def stage(work):
    work=work.resolve(); assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    dest=work/'current-hud-material-binding-stage'; assert not dest.exists()
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0')); inputs={}
    def read(path):
        assert path not in dirty,('Concurrent edit',path)
        raw=(ROOT/path).read_bytes(); inputs[path]=sha(raw); return raw
    old_proof,current,png=json.loads(read(HISTORY)),json.loads(read(CURRENT)),json.loads(read(PNG))
    assert current['manifest']==png['manifest']==current_version()
    old_raw=subprocess.check_output(['git','show',REVISION+':'+SOURCE],cwd=ROOT)
    raw=read(SOURCE); record,=[r for r in current['outputs'] if r['path']==SOURCE]
    assert sha(old_raw)==old_proof['input_sha256'] and sha(raw)==record['sha256']
    assert record['changed_fields']==['/textures/0']
    old,new=json.loads(old_raw),json.loads(raw); assert len(old['textures'])==len(new['textures'])==1 and len(old['shaders'])==len(new['shaders'])==3
    expected=copy.deepcopy(old)
    for key in ('textures','shaders'):
        for before,after in zip(expected[key],new[key]):
            path='unity/'+after['path']; assert sha(read(path))==after['sha256']
            before['sha256']=after['sha256']
    assert expected==new,'Unexpected HUD material source changes'
    assert new['textures'][0]['sha256'] in json.dumps(png)
    asset,meta=read(CATALOG),read(CATALOG+'.meta'); prior,=[r for r in old_proof['outputs'] if r['path']==CATALOG]
    assert sha(asset)==prior['sha256']
    match=re.search(rb'(?m)^  SourceSha256: ([0-9a-f]{64})$',asset)
    assert match and match[1].decode()==sha(old_raw)
    updated=asset[:match.start(1)]+sha(raw).encode()+asset[match.end(1):]
    read('scripts/stage_current_hud_material_binding.py')
    for name,digest in inputs.items(): assert sha((ROOT/name).read_bytes())==digest,name
    dest.mkdir();(dest/'OfficialBattleHudMaterialAssets.asset').write_bytes(updated)
    plan=dict(manifest=current_version(),inputs=inputs,historical_revision=REVISION,historical_source_sha256=sha(old_raw),
              output=dict(path=CATALOG,previous_sha256=sha(asset),sha256=sha(updated),meta_sha256=sha(meta)),
              operation='Update the existing HUD material catalog source hash after verified current shader and PNG replacements; preserve all other fields and bindings.')
    (dest/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Staged current HUD material source binding; project files are unchanged.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work)
