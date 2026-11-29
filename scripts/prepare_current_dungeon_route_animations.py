"""Recover every original split animation referenced by the current route skeleton."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import Apk,ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity,work_directory
from prepare_current_partner_native import documents


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-route';source=OfficialSource()
    static=json.loads((folder/'resources-source-manifest.json').read_bytes())
    if static['manifest']!=source.version or static['apk_sha256']!=source.apk_sha256:raise ValueError('Recover current route skeleton metadata first')
    selected,=[r for r in static['outputs']if r['output']['path'].endswith('/npc_middle_model_SkeletonData_SplitBinarySO.asset')]
    split=ROOT/selected['output']['path']
    if identity(split)!=selected['output']:raise ValueError('Current route split metadata changed')
    body=next(iter(documents(split.read_text('utf-8-sig')).values()))['MonoBehaviour'];clips=body['ListAnimationContent']
    if len({r['ContentName']for r in clips})!=len(clips):raise ValueError('Resolve duplicate current split animation names')
    outputs=[];bundles={};names=set();destination=folder/'animations-staged';destination.mkdir(parents=True,exist_ok=True)
    with Apk.current()as apk:
        assets=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));by_guid={r['guid']:r for r in assets if r['guid']}
        for row in clips:
            asset_guid=row['TextAsset']['mAssetGuid']
            if asset_guid in names:raise ValueError('Resolve reused original split animation GUID')
            names.add(asset_guid);asset=by_guid[asset_guid];bundle=asset['bundle']
            if bundle not in bundles:
                bundles[bundle]={}
                for path,pointer in apk.container(bundle):bundles[bundle].setdefault(path.casefold(),[]).append(pointer)
            pointer,=bundles[bundle][asset['path'].casefold()];obj=pointer.deref()
            if obj.type.name!='TextAsset':raise ValueError('Current split animation is not an original TextAsset')
            raw=obj.read(check_read=False).m_Script.encode('utf-8','surrogateescape')
            path=destination/(asset_guid+'.bytes');path.write_bytes(raw)
            guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-route-animation:'+asset_guid).hex
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+guid+'\nTextScriptImporter:\n  externalObjects: {}\n',encoding='utf-8')
            outputs.append(dict(name=row['ContentName'],asset_guid=asset_guid,address=asset['path'],resource='Dungeons/RouteAnimations/'+asset_guid,
                source=apk.provenance(obj),original=obj.assets_file.name.lower()+':'+str(obj.path_id),
                object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),payload=identity(path),meta=identity(Path(str(path)+'.meta')),guid=guid))
            if len(outputs)%100==0:print('Recovered current split animations',len(outputs),'/',len(clips),flush=True)
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,split_metadata=identity(split),outputs=outputs,
        string_pool=body['StringArray'],unsplit_names=body['ListNoSplitAnimationNames'],generator=identity(Path(__file__).resolve()),
        scope='Exact original split animation payloads and source GUID/name membership recovered only; resource catalog, original split-binary decoding, pose/render validation and installation remain pending.')
    (folder/'animations-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Recovered exact current route split animation payloads:',len(outputs),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
