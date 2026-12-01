"""Locate only installed animation object IDs in the verified current input union."""
import argparse
import gc
import json
from pathlib import Path

from bind_current_materials import sha
from official_apk import ROOT,UnityPy
from official_source import OfficialSource
from prepare_unity_bundle_inputs import serialized_files


def index(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    path=work/'candidates.json';raw_candidates=path.read_bytes();candidates=json.loads(raw_candidates)
    targets={(r['type'],str(r['source']['path_id']))for r in candidates}
    source=OfficialSource();base=source.prepared_path/'native-conversion'
    manifest_path=base/'source-manifest.json';manifest_raw=manifest_path.read_bytes();manifest=json.loads(manifest_raw)
    if manifest['manifest']!=source.version or manifest['apk_sha256']!=source.apk_sha256:raise ValueError('Input union source changed')
    bundles=sorted((r for r in manifest['inputs']if r.get('package')=='DefaultPackage'and r.get('format')=='UnityFS'),key=lambda r:((base/r['output']).stat().st_size,r['name']))
    found,scanned,errors={},[],[]
    print('Locate installed animation objects:',len(targets),'IDs in',len(bundles),'verified current bundles',flush=True)
    for ordinal,row in enumerate(bundles,1):
        raw=(base/row['output']).read_bytes()
        if sha(raw)!=row['decoded_sha256']:raise ValueError('Current input changed: '+row['name'])
        try:
            env=UnityPy.load(raw)
            for loaded in env.files.values():
                for file in serialized_files(loaded):
                    for obj in file.objects.values():
                        key=(obj.type.name,str(obj.path_id))
                        if key not in targets:continue
                        record=dict(type=key[0],path_id=key[1],cab=file.name,bundle=row['name'],input=row['output'],
                            decoded_sha256=row['decoded_sha256'],original_sha256=sha(obj.get_raw_data()),
                            name=obj.read().m_Name,source_manifest=row['source_manifest'],origin=row['source']['origin'])
                        found.setdefault(':'.join(key),[]).append(record)
            scanned.append(row['name'])
            del env
        except Exception as error:errors.append(dict(bundle=row['name'],reason=str(error)))
        if ordinal%750==0:
            gc.collect();print('Scanned',ordinal,'/',len(bundles),'found',len(found),'/',len(targets),'errors',len(errors),flush=True)
    if path.read_bytes()!=raw_candidates or manifest_path.read_bytes()!=manifest_raw:raise ValueError('Animation lookup inputs changed')
    result=dict(manifest=source.version,apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()),inputs=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(raw))for p,raw in ((path,raw_candidates),(manifest_path,manifest_raw))],
        found=found,scanned_bundles=scanned,errors=errors,missing=sorted(':'.join(k)for k in targets if ':'.join(k)not in found),
        operation='Search metadata/raw hashes for installed animation IDs only; scan the complete online/latest-APK union so an old retained APK copy cannot hide its current online counterpart. No unused animation assets are converted.')
    (work/'current-used-animation-index.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    print('Current animation object lookup:',len(found),'found;',len(result['missing']),'missing;',len(errors),'input errors',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    index(parser.parse_args().work)
