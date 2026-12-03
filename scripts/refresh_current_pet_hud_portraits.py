"""Replace only the already installed pet-HUD portrait sprites and geometry."""
import argparse
from io import BytesIO
from pathlib import Path
import json

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/battle-hud/pet-widget-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-pet-hud-portraits-source-manifest.json'
CONFIG = 'unity/Assets/Game/Resources/Combat/battle-pet-hud.json'


def refresh(work, install=False):
    import subprocess
    assert work.resolve().is_relative_to((ROOT/'output/validation').resolve())
    assert not (ROOT/RECEIPT).exists()
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z']).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit',path)
        raw = (ROOT/path).read_bytes(); inputs[path] = sha(raw);return raw
    source = OfficialSource()
    history = json.loads(read(HISTORY))
    prior = {r['path']:r['sha256'] for r in history['visuals']['outputs']}
    targets = {Path(p).stem:p for p in prior if p.endswith('.png')}
    assert len(targets)==60
    config_raw = read(CONFIG);config = json.loads(config_raw)
    jobs = [r for key in ('evolutions','supportIcons') for r in config[key] if r.get('resource')]
    assert {Path(r['resource']).name for r in jobs}==targets.keys()
    outputs,objects = [],{}
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        # Historical IDs bind original Sprite objects; textures and atlases in
        # the same input list never become candidates merely by name.
        for origin in history['visuals']['inputs']:
            key = origin['bundle'],origin['path_id']
            if key in objects:continue
            candidates = [o for o in apk.objects(origin['bundle']) if str(o.path_id)==origin['path_id'] and o.type.name=='Sprite']
            if not candidates:continue
            obj, = candidates;data = obj.read()
            if data.m_Name not in targets:continue
            assert data.m_Name not in objects, ('Duplicate sprite name',data.m_Name)
            objects[data.m_Name] = (obj,data,origin)
            objects[key] = True
        assert targets.keys() <= objects.keys(), ('Missing current source objects',targets.keys()-objects.keys())
        for name,path in targets.items():
            obj,data,origin = objects[name]
            atlas = data.m_SpriteAtlas.deref() if data.m_SpriteAtlas.path_id else None
            packed = dict(atlas.read().m_RenderDataMap)[data.m_RenderDataKey] if atlas else data.m_RD
            assert not ((packed.settingsRaw>>2)&15) and not packed.alphaTexture.path_id, ('Sprite packing format changed',name)
            texture = packed.texture.deref()
            image = data.image
            buffer = BytesIO();image.save(buffer,format='PNG',optimize=False)
            payload = buffer.getvalue();old = read(path);meta = read(path+'.meta')
            assert sha(old)==prior[path] and sha(meta)==prior[path+'.meta'],path
            with Image.open(BytesIO(old)) as before:
                assert before.format=='PNG' and before.mode==image.mode, ('PNG format changed',name)
            rect = packed.textureRect
            geometry = dict(sourceSize=dict(x=data.m_Rect.width,y=data.m_Rect.height),
                trimOffset=dict(x=packed.textureRectOffset.x,y=packed.textureRectOffset.y),
                trimSize=dict(x=rect.width,y=rect.height),
                uvMin=dict(x=(rect.x-round(rect.x))/image.width,y=(rect.y-round(rect.y))/image.height),
                uvMax=dict(x=(rect.x+rect.width-round(rect.x))/image.width,y=(rect.y+rect.height-round(rect.y))/image.height))
            for row in jobs:
                if Path(row['resource']).name==name:
                    assert set(geometry)<=row.keys();row.update(geometry)
            staged = work/'staged'/path;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(payload)
            native = [dict(source=apk.provenance(o),object_sha256=sha(o.get_raw_data())) for o in (obj,atlas,texture) if o is not None]
            outputs.append(dict(path=path,previous_sha256=sha(old),sha256=sha(payload),meta_sha256=sha(meta),
                source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()),historical_object=origin,
                sources=native,geometry=geometry,staged=staged.relative_to(ROOT).as_posix(),
                format='Existing PNG mode and importer retained; current native Sprite rectangle/UV geometry recorded in existing configuration fields. No rotated packing or split alpha.'))
            inputs.pop(path)
            print('Staged existing pet portrait',name,'changed',sha(old)!=sha(payload),flush=True)
        read(apk.native_union_identity['path'])
    # The widget and animation source remains separately attributed. This field
    # identifies only the replaced existing portrait closure.
    config['portraitManifest'] = source.version
    updated = encode(config)
    if b'\r\n' in config_raw:updated = updated.replace(b'\n',b'\r\n')
    dest = work/'staged'/CONFIG;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(updated)
    outputs.append(dict(path=CONFIG,manifest=config['manifest'],portrait_manifest=source.version,
        previous_sha256=sha(config_raw),sha256=sha(updated),meta_sha256=sha(read(CONFIG+'.meta')),
        staged=dest.relative_to(ROOT).as_posix(),format='Existing portrait geometry fields; add explicit portraitManifest provenance without changing widget/animation attribution.'))
    inputs.pop(CONFIG)
    companion = CONFIG.removesuffix('.json')+'-source-manifest.json'
    companion_raw = read(companion)
    companion_data = json.loads(companion_raw)
    assert companion_data['output_sha256']==sha(config_raw)
    companion_data['output_sha256']=sha(updated)
    companion_data['portraitManifest']=source.version
    companion_payload=encode(companion_data)
    if b'\r\n' in companion_raw:companion_payload=companion_payload.replace(b'\n',b'\r\n')
    dest=work/'staged'/companion;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(companion_payload)
    outputs.append(dict(path=companion,manifest=companion_data['manifest'],portrait_manifest=source.version,
        previous_sha256=sha(companion_raw),sha256=sha(companion_payload),meta_sha256=sha(read(companion+'.meta')),
        staged=dest.relative_to(ROOT).as_posix(),format='Update existing output checksum and separately attribute current portraits; retain historical widget/animation manifest.'))
    inputs.pop(companion)
    read('scripts/refresh_current_pet_hud_portraits.py')
    for p,digest in inputs.items():assert sha((ROOT/p).read_bytes())==digest,p
    result = dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=outputs,
        validation_required=False,operation='Only sixty historically installed pet-HUD PNG sprites. Authenticate the same original bundle/object identity in current official inputs, follow current atlas/texture references, preserve importers and paths; update existing crop/UV configuration. No unused sprite is converted. Same PNG and configuration format: no runtime validation per user instruction.')
    (work/'pet-hud-portraits-plan.json').write_bytes(encode(result))
    if install:
        for row in outputs:assert sha((ROOT/row['path']).read_bytes())==row['previous_sha256']
        for row in outputs:(ROOT/row['path']).write_bytes((ROOT/row.pop('staged')).read_bytes())
        (ROOT/RECEIPT).write_bytes(encode(result))
    print('Current existing pet portraits:',len(targets),'installed:',install,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--install',action='store_true')
    args = parser.parse_args();refresh(args.work.resolve(),args.install)
