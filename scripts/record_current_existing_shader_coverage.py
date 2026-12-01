"""Record exact coverage of the pre-existing remaining shader selection."""
import argparse
import json
from pathlib import Path

from bind_current_materials import sha
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode


def record(selection):
    selection=selection.resolve()
    if not selection.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use the captured existing shader selection')
    selection_raw=selection.read_bytes();original=json.loads(selection_raw)
    selected=[r['path']for r in original['selected']+original['pending']]
    if len(selected)!=len(set(selected)):raise ValueError('Captured selection contains duplicate paths')
    source=OfficialSource();outputs={};inputs=[]
    receipts=['current-remaining-shader-programs','current-shader-supplements','current-mapped-shaders',
        'current-remaining-native-shaders','current-ui-shader-catalogs','current-changed-shader-formats',
        'current-remaining-changed-shaders','current-timeline-particle-shader','current-pipeline-shader-programs']
    for name in receipts:
        path='assets/reference/'+name+'-source-manifest.json';raw=(ROOT/path).read_bytes();receipt=json.loads(raw)
        if receipt['manifest']!=source.version or receipt['apk_sha256']!=source.apk_sha256:raise ValueError('Current shader receipt source differs: '+path)
        inputs.append(dict(path=path,sha256=sha(raw)))
        for row in receipt['outputs']:
            name=row['path']
            if not name.endswith('.shader'):continue
            if name in outputs or name not in selected:raise ValueError('Shader receipts overlap or expand the existing scope: '+name)
            if sha((ROOT/name).read_bytes())!=row['sha256']or sha((ROOT/(name+'.meta')).read_bytes())!=row['meta_sha256']:raise ValueError('Current selected shader output changed: '+name)
            outputs[name]=dict(path=name,type='Shader',sha256=row['sha256'],meta_sha256=row['meta_sha256'],
                source=row['source'],source_receipt=path)
    if outputs.keys()!=set(selected):raise ValueError('Existing shader selection remains incomplete')
    destination=ROOT/'assets/reference/current-existing-shaders-coverage-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    destination.write_bytes(encode(dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        selection_sha256=sha(selection_raw),inputs=inputs,generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())),
        outputs=[outputs[p]for p in sorted(outputs)],pending=[],
        scope='Exact captured selection of remaining pre-existing shader files after the map/native-inline batches. Each source receipt distinguishes direct same-format replacement, unchanged selected engine programs, fixed particle-program scope, and validated changed-format replacement. This index does not claim completion of other resource types or add unused shaders.')))
    print('Exact current existing shader coverage:',len(outputs),'pending: 0',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--selection',type=Path,required=True)
    record(parser.parse_args().selection)
