"""Recover exact animation clip objects referenced by current Home actor graphs."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_battle_game_animators import documents, GUID
from validation_workspace import validation_root

DEST=ROOT/'unity/Assets/Official/Home/NativeAnimators/Resources/Home/NativeAnimators'
CATALOG=ROOT/'unity/Assets/Game/Resources/Home/ActorGraphs/animation-clips.json'
RECEIPT=ROOT/'assets/reference/home-actor-animation-clips-source-manifest.json'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def workspace(value):
    value=Path(value).resolve()
    if value==validation_root() or not value.is_relative_to(validation_root()) or not value.is_dir():
        raise ValueError('Use an existing isolated validation session')
    return value


def prepare(stage):
    stage=workspace(stage)
    with Apk.current() as apk:
        if apk.version!=current_version(): raise ValueError('Use selected current actor animation source')
        graph_path=ROOT/'unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json'
        graph_receipt_path=ROOT/'assets/reference/home-actor-graphs-source-manifest.json'
        graph_proof=json.loads(graph_receipt_path.read_bytes())
        if graph_proof['manifest']!=apk.version or graph_proof['outputs'][graph_path.relative_to(ROOT).as_posix()]!=sha(graph_path.read_bytes()):
            raise ValueError('Current actor graph data changed')
        graph=json.loads(graph_path.read_bytes())
        cache=apk.source.prepared_path/'native-conversion'
        native_receipt=cache/'native-export-source-manifest.json'
        conversion=json.loads(native_receipt.read_bytes())
        if conversion['manifest']!=apk.version or conversion['input_manifest_sha256']!=sha((cache/'source-manifest.json').read_bytes()) or \
            conversion['code_manifest_sha256']!=sha((apk.source.prepared_path/'code-manifest.json').read_bytes()):
            raise ValueError('Current native conversion source identity changed')
        export=cache/conversion['export_directory']
        verified={row['path']:row['sha256'] for row in conversion['outputs']}
        root=export/'ExportedProject/Assets/AppearanceAssets/Character/Model'
        outputs={};clips={};objects=[];inputs={}
        def emit(target,raw):
            relative=target.relative_to(ROOT).as_posix()
            staged=stage/'payload'/relative;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs[relative]=sha(raw)
        for identity,item in graph['resources'].items():
            if item['kind']!='AnimationClip': continue
            source=item['source']
            original,=[obj for obj in apk.objects(source['bundle']) if obj.type.name=='AnimationClip' and str(obj.path_id)==source['path_id']]
            if sha(original.get_raw_data())!=graph_proof['objects'][identity]['object_sha256'] or original.read().m_Name!=item['name']:
                raise ValueError('Original graph clip identity differs: '+identity)
            bundle=source['bundle']
            sex='Male_1' if 'character_model_male_1_' in bundle else 'Female_1' if 'character_model_female_1_' in bundle else None
            if sex is None: raise ValueError('Resolve original clip model directory: '+identity)
            path=root/sex/'Anim'/(item['name'].replace('/','_')+'.anim')
            raw=path.read_bytes();metadata=Path(str(path)+'.meta').read_bytes()
            for selected,content in ((path,raw),(Path(str(path)+'.meta'),metadata)):
                if verified.get(selected.relative_to(export).as_posix())!=sha(content):
                    raise ValueError('Native clip payload lacks its verified conversion receipt: '+str(selected))
                inputs[selected.relative_to(ROOT).as_posix()]=sha(content)
            fields=next(iter(documents(raw).values()))
            value=original.read();settings=fields['m_AnimationClipSettings']
            if fields['m_Name']!=value.m_Name or abs(settings['m_StopTime']-value.m_MuscleClip.m_StopTime)>.000001 or \
                bool(settings['m_LoopTime'])!=bool(value.m_MuscleClip.m_LoopTime) or fields['m_SampleRate']!=value.m_SampleRate:
                raise ValueError('Converted original clip timing differs: '+identity)
            if GUID.findall(raw.decode()): raise ValueError('Recover animation clip external dependencies: '+identity)
            guid=sha(('zjcs:home-animators:'+path.relative_to(root).as_posix()).encode())[:32]
            target=DEST/path.relative_to(root)
            emit(target, ('\n'.join(line.rstrip() for line in raw.decode().splitlines())+'\n').encode())
            converted_meta=GUID.sub(lambda match:'guid: '+guid,metadata.decode())
            emit(Path(str(target)+'.meta'),('\n'.join(line.rstrip() for line in converted_meta.splitlines())+'\n').encode())
            clips[identity]=dict(name=value.m_Name,resource='Home/NativeAnimators/'+path.relative_to(root).with_suffix('').as_posix(),
                duration=value.m_MuscleClip.m_StopTime,loop=bool(value.m_MuscleClip.m_LoopTime),sample_rate=value.m_SampleRate,
                path=target.relative_to(ROOT).as_posix(),guid=guid)
            objects.append(dict(identity=identity,source=apk.provenance(original),sha256=sha(original.get_raw_data())))
        emit(CATALOG,(json.dumps(dict(clips=clips),ensure_ascii=False,indent=2)+'\n').encode())
        token=hashlib.md5(('zjcs:home-actor-animation-clips:'+CATALOG.relative_to(ROOT).as_posix()).encode()).hexdigest()
        emit(Path(str(CATALOG)+'.meta'),('fileFormatVersion: 2\nguid: '+token+'\nTextScriptImporter:\n  externalObjects: {}\n').encode())
        for path in (Path(__file__),graph_path,graph_receipt_path,native_receipt,ROOT/'scripts/prepare_battle_game_animators.py'):
            inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
        proof=dict(manifest=apk.version,inputs=inputs,objects=objects,outputs=outputs,
            native_export_completed=conversion['completed'],scope='Exact original clip objects for all serialized actor graph AnimationClip references. Playable prefabs and formal actor presentation remain pending.')
        (stage/RECEIPT.name).write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Recovered exact original actor clip objects:',len(clips),'; outputs:',len(outputs))


def install(stage):
    stage=workspace(stage);proof=json.loads((stage/RECEIPT.name).read_bytes())
    if proof['manifest']!=OfficialSource().version or proof['manifest']!=current_version(): raise ValueError('Selected clip source differs')
    prior=json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    for name,digest in proof['inputs'].items():
        if sha((ROOT/name).read_bytes())!=digest: raise ValueError('Clip extraction input changed: '+name)
    staged={}
    for name,digest in proof['outputs'].items():
        target=ROOT/name
        if not target.is_relative_to(DEST) and target not in (CATALOG,Path(str(CATALOG)+'.meta')):
            raise ValueError('Unexpected clip output: '+name)
        raw=(stage/'payload'/name).read_bytes()
        if sha(raw)!=digest: raise ValueError('Staged original clip changed: '+name)
        if target.exists() and target.read_bytes()!=raw and sha(target.read_bytes())!=prior.get(name):
            raise ValueError('Preserve modified original actor clip: '+name)
        staged[target]=raw
    for target,raw in staged.items(): target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    RECEIPT.write_bytes((stage/RECEIPT.name).read_bytes())
    print('Installed verified current actor clip outputs:',len(staged))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',required=True);parser.add_argument('--install',action='store_true')
    args=parser.parse_args();install(args.stage) if args.install else prepare(args.stage)
