"""Bind retained native payloads whose complete official bundles are byte-identical."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(*, additional=False):
    source=OfficialSource()
    input_path=source.prepared_path/'native-conversion/source-manifest.json'
    inventory=json.loads(input_path.read_bytes())
    if inventory['manifest']!=source.version or inventory['apk_sha256']!=source.apk_sha256:
        raise ValueError('Current native input inventory differs from the selected source')
    bundles={row['name']:row for row in inventory['inputs']if row.get('package')=='DefaultPackage'}
    receipts={};outputs={};wanted={}
    previous_path=ROOT/'assets/reference/current-identical-native-assets-source-manifest.json'
    previous_raw=previous_path.read_bytes() if additional else None
    previous=json.loads(previous_raw) if additional else {}
    if additional and previous['manifest']!=source.version:
        raise ValueError('Additional identical bindings must extend the selected current source')
    retained={row['path'] for row in previous.get('outputs',[])}
    for path in sorted((ROOT/'assets/reference').rglob('*source-manifest.json')):
        raw=path.read_bytes();document=json.loads(raw)
        if document.get('manifest')in(None,source.version):continue
        installed=document.get('installed_output_sha256',document.get('installed',document.get('outputs',{}) if additional else {}))
        objects=document.get('objects',document.get('resources',{}))
        if not isinstance(installed,dict)or not isinstance(objects,dict):continue
        suffixes={}
        for name,digest in installed.items():
            if not isinstance(digest,str) or not name.startswith('unity/Assets/'):continue
            # Output paths in these conversion receipts are relative to the
            # module root, while installed paths are repository-relative.
            for index in range(1,len(Path(name).parts)):
                suffixes.setdefault('/'.join(Path(name).parts[index:]),[]).append(name)
        for row in objects.values():
            if not isinstance(row,dict)or not row.get('output')or not isinstance(row.get('source'),dict):continue
            previous=row['source'];current=bundles.get(previous.get('bundle'))
            digest=previous.get('raw_sha256')or previous.get('bundle_sha256')
            if not current or current['hash']!=previous.get('bundle_hash')or current['raw_sha256']!=digest:continue
            matches=suffixes.get(row['output'].replace('\\','/'),[])
            if len(matches)!=1:continue
            name=matches[0];target=ROOT/name
            if name in retained:continue
            if not target.is_file():continue
            payload=target.read_bytes()
            if sha(payload)!=installed[name]:continue  # Retain concurrent/current conversions separately.
            meta=Path(str(target)+'.meta');meta_name=name+'.meta'
            if not meta.is_file()or meta_name not in installed or sha(meta.read_bytes())!=installed[meta_name]:continue
            key=(name,previous['bundle'],str(previous['path_id']))
            if key in outputs:continue
            receipt_name=path.relative_to(ROOT).as_posix();receipts[receipt_name]=sha(raw)
            wanted[previous['bundle']]=current
            outputs[key]=dict(path=name,sha256=sha(payload),meta_sha256=sha(meta.read_bytes()),
                              type=row.get('type'),original_path_id=str(previous['path_id']),
                              bundle=previous['bundle'],previous_receipt=receipt_name)
    current_sources={}
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for index,(name,row)in enumerate(sorted(wanted.items()),1):
            if name in apk.retained:
                apk.load(name)  # Verifies the real latest APK entry and its decoded cache.
                provenance=apk.retained_inputs[name]
                digest=provenance['raw_sha256']
            else:
                verified=apk.reader.read('DefaultPackage',name)
                provenance=verified.provenance
                digest=sha(verified.data)
            if digest!=row['raw_sha256']:
                raise ValueError('Current bundle differs from its conversion input: '+name)
            current_sources[name]=dict(provenance,sha256=digest,bundle_hash=row['hash'])
            if index%32==0:print('Bound byte-identical current bundles:',index,'/',len(wanted),flush=True)
    for name,digest in receipts.items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Legacy receipt changed during binding: '+name)
    for row in outputs.values():
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']or sha((ROOT/(row['path']+'.meta')).read_bytes())!=row['meta_sha256']:
            raise ValueError('Native payload changed during binding: '+row['path'])
    result=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator_sha256=sha(Path(__file__).read_bytes()),
                input_inventory=dict(path=input_path.relative_to(ROOT).as_posix(),sha256=sha(input_path.read_bytes())),
                operation='Current official complete-bundle MD5 and SHA256 equal the retained source; native output and metadata still equal the original conversion receipt. Identical bytes require no replacement or runtime validation. Changed or concurrently edited outputs are excluded.',
                legacy_receipts=[dict(path=name,sha256=digest)for name,digest in sorted(receipts.items())],
                bundles=current_sources,outputs=list(outputs.values()))
    if additional:
        if previous_path.read_bytes()!=previous_raw:raise ValueError('Base identical native binding changed during extension')
        result['previous_binding']=dict(path=previous_path.relative_to(ROOT).as_posix(),sha256=sha(previous_raw))
    path=ROOT/('assets/reference/current-identical-native-assets-additional-source-manifest.json' if additional else 'assets/reference/current-identical-native-assets-source-manifest.json')
    if path.exists():raise FileExistsError('Retain the existing identical native asset binding receipt')
    path.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print('Bound retained native payloads to current byte-identical inputs:',len(outputs),'in',len(wanted),'bundles',flush=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--additional',action='store_true',help='Also bind dictionary outputs while retaining the existing current receipt')
    build(additional=parser.parse_args().additional)
