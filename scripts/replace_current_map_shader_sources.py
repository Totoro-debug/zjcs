"""Replace existing map GLSL text assets by current programs with the same keyword identity."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from official_apk import Apk,ROOT
from official_source import OfficialSource


RECEIPTS = [f'assets/reference/official-map/{name}-source-manifest.json' for name in
    ('map13-entity-shaders','map14-entity-shaders','map13-environment-shader',
     'map13-text-shader','map14-native-butterflies')]


def program_key(row):
    return row.get('subshader',0),row.get('pass_index',0),tuple(sorted(row['keywords']))


def text_format(raw):
    text=raw.decode('utf8')
    return re.findall(r'^#version[^\r\n]*',text,re.M),re.findall(r'^#ifdef (VERTEX|FRAGMENT)\s*$',text,re.M)


def replace(work):
    if not work.resolve().is_relative_to((ROOT/'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True,exist_ok=True)
    destination=ROOT/'assets/reference/official-map/current-map-shader-source-texts-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    source=OfficialSource()
    cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json'
    cache_raw=cache_path.read_bytes()
    converted=json.loads(cache_raw)
    inventory_path=cache.parent/'inventory.json'
    inventory_raw=inventory_path.read_bytes()
    inventory=json.loads(inventory_raw)
    union_path=cache.parent.parent/'source-manifest.json'
    union_raw=union_path.read_bytes()
    union=json.loads(union_raw)
    if (converted['manifest']!=source.version or not converted['completed'] or converted['unresolved']
        or converted['inventory_sha256']!=sha(inventory_raw) or not inventory['completed']
        or inventory['manifest']!=source.version or inventory['input_manifest_sha256']!=sha(union_raw)
        or union['manifest']!=source.version or union['apk_sha256']!=source.apk_sha256):
        raise ValueError('Current shader input/conversion identity differs')
    current={r['source']['path_id']:r for r in converted['shaders']
             if r['source']['input']=='inputs/DefaultPackage/defaultpackage_unityshaders.bundle'}
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    tracked=set(subprocess.check_output(['git','ls-files','-z','unity'],cwd=ROOT).decode().split('\0'))
    inputs=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(raw)) for p,raw in
            ((cache_path,cache_raw),(inventory_path,inventory_raw),(union_path,union_raw))]
    plans,pending,shaders={},[],{}
    with Apk.current() as apk:
        objects={str(o.path_id):o for o in apk.objects('defaultpackage_unityshaders.bundle') if o.type.name=='Shader'}
        for path in RECEIPTS:
            raw=(ROOT/path).read_bytes()
            inputs.append(dict(path=path,sha256=sha(raw)))
            old=json.loads(raw)
            for holder in old.get('shaders',old.get('inputs',[])):
                if 'programs'not in holder:continue
                original=holder.get('original',holder.get('source',{}))
                if original.get('input',original.get('bundle'))!='defaultpackage_unityshaders.bundle':
                    raise ValueError('Bind another shader package explicitly')
                pid=str(original['path_id'])
                shader=current.get(pid)
                if shader is None:raise ValueError('Current map shader object is absent: '+pid)
                obj=objects[pid]
                if sha(obj.get_raw_data())!=shader['source']['object_sha256']:
                    raise ValueError('Current shader object differs from the complete cache')
                if obj.read().m_ParsedForm.m_Name!=shader['source']['name']:
                    raise ValueError('Current shader name differs from the complete cache')
                old_name=original.get('name',holder.get('original_shader'))
                if old_name is not None and old_name!=shader['source']['name']:
                    raise ValueError('Shader identity changed')
                old_passes=original.get('subshader_passes')
                changed_pass_layout=(old_passes is not None and old_passes!=[shader['source']['passes']])
                changed_pass_layout|=max(p.get('pass_index',0) for p in holder['programs'])>=shader['source']['passes']
                if changed_pass_layout:
                    for previous in holder['programs']:
                        if (ROOT/previous['path']).is_file():
                            pending.append(dict(path=previous['path'],shader_path_id=pid,previous=previous,
                                reason='Shader pass layout changed; recover pass identities before replacing stored programs'))
                    continue
                shaders[pid]=dict(source=apk.provenance(obj),cab=obj.assets_file.name,
                    name=shader['source']['name'],object_sha256=shader['source']['object_sha256'])
                by_key=defaultdict(list)
                for program in shader['programs']:by_key[program_key(program)].append(program)
                for previous in holder['programs']:
                    name=previous['path']
                    target=ROOT/name
                    if not target.is_file():continue
                    if 'pass_index'not in previous and not (pid=='-4286560471751938018'
                            and name.startswith('unity/Assets/Official/World/Map/13/Source/Shaders/WorldText-')
                            and shader['source']['subshaders']==1 and shader['source']['passes']==1):
                        raise ValueError('Only the retained single-pass world-text format omits its pass index')
                    if not name.startswith('unity/Assets/') or not name.endswith('.glsl.txt'):
                        raise ValueError('Only replace installed GLSL text assets')
                    matches=by_key[program_key(previous)]
                    if len(matches)!=1:
                        pending.append(dict(path=name,shader_path_id=pid,previous=previous,
                            reason='No unique current program with the same subshader, pass and keywords'))
                        continue
                    program,=matches
                    payload=(cache/program['path']).read_bytes()
                    if sha(payload)!=program['sha256']:raise ValueError('Cached GLSL text changed')
                    before,meta=target.read_bytes(),Path(str(target)+'.meta').read_bytes()
                    if name in dirty or name+'.meta'in dirty:raise ValueError('Concurrent source text edit: '+name)
                    if name not in tracked or name+'.meta'not in tracked:raise ValueError('Only replace existing tracked assets')
                    if not matching_hash(before,previous['sha256']):raise ValueError('Retained GLSL text changed: '+name)
                    if not text_format(before)[0] or text_format(before)!=text_format(payload):
                        raise ValueError('GLSL text format changed; replace and validate separately: '+name)
                    if b'\r\n'in before:payload=payload.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
                    if name in plans:
                        if plans[name]['payload']!=payload or plans[name]['record']['shader_path_id']!=pid:
                            raise ValueError('Conflicting source text mappings: '+name)
                        plans[name]['record']['historical_receipts'].append(path)
                        continue
                    record=dict(path=name,sha256=sha(payload),meta_sha256=sha(meta),
                        previous_sha256=sha(before),shader_path_id=pid,
                        subshader=program.get('subshader',0),pass_index=program['pass_index'],
                        keywords=program['keywords'],previous_program_index=previous['index'],
                        current_program_index=program['index'],current_gpu_type=program['gpu_type'],
                        current_source=dict(path=(cache/program['path']).relative_to(ROOT).as_posix(),sha256=program['sha256']),
                        historical_receipts=[path],format='GLSL UTF-8 text; existing version and vertex/fragment sections retained')
                    plans[name]=dict(payload=payload,before=before,meta=meta,record=record)
        apk_sha256=apk.source.apk_sha256
    if not plans:raise ValueError('No existing map GLSL sources selected')
    changed=[]
    for name,plan in plans.items():
        target=ROOT/name
        if target.read_bytes()!=plan['before'] or Path(str(target)+'.meta').read_bytes()!=plan['meta']:
            raise ValueError('Source text changed before installation: '+name)
    for name,plan in plans.items():
        if plan['payload']==plan['before']:continue
        backup=work/'before'/name
        backup.parent.mkdir(parents=True,exist_ok=True)
        backup.write_bytes(plan['before'])
        (ROOT/name).write_bytes(plan['payload'])
        changed.append(name)
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=apk_sha256,
        inputs=inputs,generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())),
        shaders=list(shaders.values()),outputs=[p['record']for p in plans.values()],
        unresolved=list({p['path']:p for p in pending}.values()),
        operation='Replace only existing GLSL source text assets by the current program with identical subshader, pass and keyword identity. Preserve original local paths, metadata and line endings; retain matching current payloads without copying.',
        scope='These are stored GLSL text sources, not Windows shader assets. Native shader assets, filtering configuration, materials and dependent resources retain their own current-source receipts.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=changed+[Path(__file__).relative_to(ROOT).as_posix(),destination.relative_to(ROOT).as_posix()]
    (work/'own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print(json.dumps(dict(outputs=len(plans),changed=len(changed),shaders=len(shaders),unresolved=len(proof['unresolved']))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    replace(parser.parse_args().work)
