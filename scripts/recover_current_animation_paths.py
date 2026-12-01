"""Recover compiled animation paths from actual current animator-owned hierarchies."""
import argparse
import json
from pathlib import Path
import zlib

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT,UnityPy
from official_source import OfficialSource
from UnityPy.classes.PPtr import PPtr


def recover(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    plan_path=work/'current-animation-plan.json';plan_raw=plan_path.read_bytes();plan=json.loads(plan_raw)
    targets={};bundles=set();inputs={}
    for changed in plan['changed']:
        row=changed['input'];raw=(ROOT/row['path']).read_bytes()
        if sha(raw)!=row['sha256']:raise ValueError('Animation native input changed')
        env=UnityPy.load(raw);obj,=env.objects;fields=obj.read_typetree(check_read=True)
        targets[changed['original_sha256']]={r['path']for r in fields['m_ClipBindingConstant']['genericBindings']}
        for target in changed['targets']:
            path=ROOT/target['historical_receipt'];raw=path.read_bytes();inputs[path.relative_to(ROOT).as_posix()]=sha(raw)
            def scan(value):
                if isinstance(value,dict):
                    for key,child in value.items():
                        if key=='bundle'and isinstance(child,str)and '_assets_prefabs_'in child:bundles.add(child)
                        if isinstance(child,(dict,list)):scan(child)
                elif isinstance(value,list):
                    for child in value:scan(child)
            scan(json.loads(raw))
    source=OfficialSource();results={};errors=[];matches=0
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        def reference(obj):return dict(source=apk.provenance(obj),cab=obj.assets_file.name,path_id=str(obj.path_id),type=obj.type.name,raw_sha256=sha(obj.get_raw_data()))
        for bundle in sorted(bundles):
            try:objects=apk.objects(bundle)
            except (FileNotFoundError,KeyError)as error:errors.append(dict(bundle=bundle,reason=str(error)));continue
            for obj in objects:
                if obj.type.name!='Animator':continue
                data=obj.read()
                if not data.m_Controller.path_id:continue
                controller=data.m_Controller.deref()
                if controller.type.name!='AnimatorController':continue
                linked={}
                for ptr in controller.read_typetree(check_read=True)['m_AnimationClips']:
                    if not ptr['m_PathID']:continue
                    clip=PPtr(**ptr,assetsfile=controller.assets_file).deref();digest=sha(clip.get_raw_data())
                    if digest in targets:linked[digest]=clip
                if not linked:continue
                go=data.m_GameObject.deref();transform=go.read().m_Component[0].component.deref()
                stack=[('',transform,[])]
                while stack:
                    path,node,ancestors=stack.pop();crc=zlib.crc32(path.encode())
                    for digest,clip in linked.items():
                        if crc not in targets[digest]:continue
                        key=digest+':'+str(crc);matches+=1
                        by_name=results.setdefault(key,{})
                        if path not in by_name:
                            by_name[path]=dict(path=path,crc32=crc,clip_sha256=digest,clip=reference(clip),
                                animator=reference(obj),controller=reference(controller),
                                owner_game_object=reference(go),target_transform=reference(node),hierarchy=ancestors)
                    for child in node.read().m_Children:
                        child=child.deref();child_go=child.read().m_GameObject.deref();name=child_go.read().m_Name
                        stack.append((path+'/'+name if path else name,child,ancestors+[dict(name=name,transform=reference(child),game_object=reference(child_go))]))
            print('Checked current original animator context',bundle,'matches',matches,flush=True)
        recovered=[]
        for digest,crcs in targets.items():
            for crc in crcs:
                choices=results.get(digest+':'+str(crc),{})
                if len(choices)!=1:raise ValueError('Current animation path is absent/ambiguous: '+str(crc))
                recovered.append(next(iter(choices.values())))
        output=dict(manifest=source.version,apk_sha256=source.apk_sha256,
            inputs=[dict(path=p,sha256=s)for p,s in inputs.items()]+[apk.native_union_identity],
            generator_sha256=sha(Path(__file__).read_bytes()),recovered=recovered,errors=errors,
            operation='Follow each current Animator controller to the exact current clip content. Recover a path only when one actual descendant path has the exact compiled CRC32; retain original object hashes and hierarchy references.')
        (work/'current-animation-path-recovery.json').write_bytes((json.dumps(output,ensure_ascii=False,indent=2)+'\n').encode())
        print('Recovered exact current original animation paths:',[r['path']for r in recovered],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    recover(parser.parse_args().work)
