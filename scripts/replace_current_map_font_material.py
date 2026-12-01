"""Replace the retained generic number-font material by its current exact default data."""
import copy
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from bind_current_map_entity_materials import matching_hash
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
import yaml


TARGET = 'unity/Assets/Official/World/Map/13/NativeEntityMaterials/8c8e2801b91c7ccbeefb690d1890b867/-5998763778731073322.mat'
SHADER = 'unity/Assets/Game/Resources/Treasure/NativeElement/Converted/15fcb399b1d18df1.shader'


def replace(work):
    destination = ROOT / 'assets/reference/official-map/current-map13-default-font-material-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    selected = OfficialSource()
    binding_path = ROOT / 'unity/Assets/Official/World/Map/13/Source/native-entity-material-bindings.json'
    binding_raw = binding_path.read_bytes()
    entry, = [r for r in json.loads(binding_raw)['entries'] if r['output']['path'] == TARGET]
    if entry['name'] != 'Font Material' or entry['textures'] != [dict(name='_MainTex', path='', state='empty_dynamic_atlas',
            original=entry['textures'][0]['original'], scale=dict(x=1.0,y=1.0), offset=dict(x=0.0,y=0.0))]:
        raise ValueError('Retained generic dynamic-font Material contract changed')
    before, meta = (ROOT / TARGET).read_bytes(), (ROOT / (TARGET + '.meta')).read_bytes()
    if not matching_hash(before, entry['output']['sha256']) or not matching_hash(meta, entry['output']['meta_sha256']):
        raise ValueError('Retained font Material changed')
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode().split('\0'))
    if TARGET in dirty or TARGET + '.meta' in dirty:
        raise ValueError('Font Material has concurrent edits')
    cache = selected.prepared_path / 'native-conversion/all-assets/windows-shaders'
    cache_path = cache / 'source-manifest.json'
    cache_raw = cache_path.read_bytes()
    cached = json.loads(cache_raw)
    if cached['manifest'] != selected.version or not cached['completed'] or cached['unresolved']:
        raise ValueError('Current Windows shader conversion is incomplete')
    shader_record, = [r for r in cached['shaders'] if r['source']['input'] == 'inputs/DefaultPackage/defaultpackage_unityshaders.bundle'
                      and r['source']['path_id'] == '8439006551645622092' and r['source']['name'] == 'UI/Default']
    converted = (cache / shader_record['path']).read_bytes()
    shader, shader_meta = (ROOT / SHADER).read_bytes(), (ROOT / (SHADER + '.meta')).read_bytes()
    if sha(converted) != shader_record['sha256'] or shader.replace(b'\r\n',b'\n') != converted.replace(b'\r\n',b'\n'):
        raise ValueError('Existing UI/Default shader differs from the complete current conversion')
    shader_guid, = re.findall(rb'^guid: ([0-9a-f]{32})', shader_meta, re.M)
    docs = documents(before.decode().replace('\r\n','\n'))
    if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
        raise ValueError('Default font Material root format changed')
    native = docs[2100000]['Material']
    if native['serializedVersion'] != 8 or native['m_SavedProperties']['serializedVersion'] != 3:
        raise ValueError('Default font Material version changed; validation required')
    inputs = {binding_path.relative_to(ROOT).as_posix():sha(binding_raw), cache_path.relative_to(ROOT).as_posix():sha(cache_raw),
              SHADER:sha(shader), SHADER+'.meta':sha(shader_meta),
              'scripts/prepare_unity_profession_reward_sprites.py':sha((ROOT/'scripts/prepare_unity_profession_reward_sprites.py').read_bytes())}
    with Apk.current() as apk:
        objects = apk.objects('defaultpackage_assets_textmesh_pro_fonts.bundle')
        fonts = [o for o in objects if o.type.name == 'Font' and o.read().m_Name in ('CureNumber','CritDamageNumber','DamageNumber')]
        if len(fonts) != 3:
            raise ValueError('Current generic number-font consumer set changed')
        materials = {str(o.path_id):o for o in objects if o.type.name == 'Material'}
        defaults, consumers = [], []
        for font in fonts:
            fields = font.read_typetree()
            pointer = fields['m_DefaultMaterial']
            if pointer['m_FileID'] or fields['m_Texture']['m_PathID']:
                raise ValueError('Current font has additional atlas/material dependencies')
            obj = materials[str(pointer['m_PathID'])]
            if obj.read().m_Name != 'Font Material':
                raise ValueError('Current font no longer uses the generic default material')
            defaults.append(obj)
            consumers.append(dict(source=apk.provenance(font), original_sha256=sha(font.get_raw_data()),
                                  name=fields['m_Name'], default_material_path_id=str(obj.path_id)))
        if len({sha(o.get_raw_data()) for o in defaults}) != 1:
            raise ValueError('Current default materials have different complete contents; explicit identity recovery required')
        current = defaults[0].read_typetree()
        if current['m_Shader']['m_PathID'] != int(shader_record['source']['path_id']):
            raise ValueError('Current default font shader identity changed')
        shader_obj = next(o for o in apk.objects('defaultpackage_unityshaders.bundle') if str(o.path_id)==shader_record['source']['path_id'])
        if sha(shader_obj.get_raw_data()) != shader_record['source']['object_sha256']:
            raise ValueError('Current UI/Default shader source changed')
        for program in shader_record['programs']:
            if sha((cache/program['path']).read_bytes()) != program['sha256']:
                raise ValueError('Current UI GPU program changed')

        def project(value):
            if isinstance(value,dict):
                if set(value)=={'m_FileID','m_PathID'}:
                    if value['m_PathID']:
                        raise ValueError('Bind another current default-font dependency explicitly')
                    return dict(fileID=0)
                return {k:project(v) for k,v in value.items()}
            if isinstance(value,(list,tuple)):
                return [project(v) for v in value]
            return int(value) if isinstance(value,bool) else value

        for key,value in current.items():
            if key=='m_Shader':
                native[key]=dict(fileID=4800000,guid=shader_guid.decode(),type=3)
            elif key=='stringTagMap':
                native[key]=dict(value)
            elif key=='m_SavedProperties':
                old=native[key]
                replacement=dict(serializedVersion=3)
                for name,rows in value.items():
                    mapped={k:project(v) for k,v in rows}
                    if len(mapped)!=len(rows):raise ValueError('Duplicate current font Material property')
                    replacement[name]=[{k:v}for k,v in mapped.items()] if isinstance(old[name],list) else mapped
                native[key]=replacement
            else:native[key]=project(value)
        body=yaml.dump({'Material':native},Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
        payload=('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n'+body).encode()
        if b'\r\n'in before:payload=payload.replace(b'\n',b'\r\n')
        if documents(payload.decode().replace('\r\n','\n'))[2100000]['Material']!=native:
            raise ValueError('Font Material values changed during serialization')
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,
                   generator_sha256=sha(Path(__file__).read_bytes()),inputs=inputs,
                   current_content_sources=[dict(source=apk.provenance(o),original_sha256=sha(o.get_raw_data()))for o in defaults],
                   current_font_consumers=consumers,
                   shader=dict(path=SHADER,source=apk.provenance(shader_obj),original_sha256=sha(shader_obj.get_raw_data())),
                   outputs=[dict(path=TARGET,previous_sha256=sha(before),sha256=sha(payload),meta_sha256=sha(meta))],
                   replacement_policy='The old local ID denotes a generic dynamic-number-font default Material whose atlas slot was explicitly deferred. All three current generic number-font defaults have byte-identical complete contents. Migrate that unique current content, including UI/Default and stencil properties, without inventing an old-to-new font-object identity. Reuse the already installed byte-identical current Windows shader. Preserve local GUID, loader key, Material version 8, property version 3 and existing property container styles. Same-format direct replacement without runtime validation.')
    for name,expected in inputs.items():
        if sha((ROOT/name).read_bytes())!=expected:raise ValueError('Default font input changed: '+name)
    if (ROOT/TARGET).read_bytes()!=before or (ROOT/(TARGET+'.meta')).read_bytes()!=meta:
        raise ValueError('Font Material changed during preparation')
    (work/'current-default-font.mat').write_bytes(payload)
    temporary=(ROOT/TARGET).with_name(Path(TARGET).name+'.current.tmp')
    temporary.write_bytes(payload);temporary.replace(ROOT/TARGET)
    destination.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Replaced exact current generic number-font Material content')


if __name__=='__main__':
    replace(ROOT/'output/validation/default-map-font-material-d9720a42e58d41baa6d593ef35a56acd')
