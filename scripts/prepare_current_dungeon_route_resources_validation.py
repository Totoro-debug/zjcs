"""Import the staged current route dependency graph and validate native deserialization."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_partner_native import documents


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-route';project=work/'movement-effects-unity'
    proof=json.loads((folder/'resources-source-manifest.json').read_bytes());assets=project/'Assets/CurrentDungeonNativeAssets'
    fixture=dict(assets=[],materials=[],controllers=[],highTextures=[]);mapping=[]
    outputs_by_guid={r['guid']:r for r in proof['outputs']}
    for material in proof.get('high_atlas',{}).get('materials',[]):
        for assignment in material['assignments']:
            row=outputs_by_guid[assignment['pointer']['guid']]
            body=next(iter(documents((ROOT/row['output']['path']).read_text('utf-8-sig')).values()))['Texture2D']
            fixture['highTextures'].append(dict(guid=row['guid'],width=body['m_Width'],height=body['m_Height'],mips=body['m_MipCount']))
    by_output={r['output']:r for r in proof['dependencies'].values()if r.get('output')}
    for row in proof['outputs']:
        source=ROOT/row['output']['path'];relative=source.relative_to(folder/'resources-staged');target=assets/relative
        if identity(source)!=row['output']:raise ValueError('Current route resource bytes changed')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        record=by_output.get(relative.as_posix());kind=record['type']if record else'AudioClip'
        file_id={'Texture2D':2800000,'Cubemap':8900000,'MonoBehaviour':11400000,'Material':2100000,'Shader':4800000,
            'AnimationClip':7400000,'AnimatorController':9100000,'Sprite':21300000,'TextAsset':4900000,'AudioClip':8300000}[kind]
        importer='NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
        if kind=='Shader':importer='ShaderImporter:\n  externalObjects: {}\n'
        elif kind=='TextAsset':importer='TextScriptImporter:\n  externalObjects: {}\n'
        elif kind=='AudioClip':importer='AudioImporter:\n  externalObjects: {}\n  serializedVersion: 7\n  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n'
        Path(str(target)+'.meta').write_text('fileFormatVersion: 2\nguid: '+row['guid']+'\n'+importer,encoding='utf-8')
        path=target.relative_to(project).as_posix();fixture['assets'].append(dict(path=path,type=kind,guid=row['guid']))
        if kind=='Material':
            body=next(iter(documents(source.read_text('utf-8-sig')).values()))['Material'];properties=body['m_SavedProperties']
            fixture['materials'].append(dict(path=path,shader=body['m_Shader'],floats=[dict(name=k,value=v)for r in properties['m_Floats']for k,v in r.items()],
                textures=[dict(name=k,guid=v['m_Texture'].get('guid'),scale=v['m_Scale'],offset=v['m_Offset'])for r in properties['m_TexEnvs']for k,v in r.items()]))
        if kind=='AnimatorController':fixture['controllers'].append(dict(path=path,layer=record['derived_editor_objects'][0]['layer']))
        mapping.append(identity(target))
    runtime=project/'Assets/CurrentDungeonNativeRuntime';runtime.mkdir(parents=True,exist_ok=True)
    for row in proof['runtime_sources']['files']:
        source=ROOT/row['path']
        if identity(source)!=row:raise ValueError('Current runtime source bytes changed')
        shutil.copyfile(source,runtime/source.name);mapping.append(identity(runtime/source.name))
    (work/'dungeon-route-resources-fixture.json').write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    source=ROOT/'scripts/fixtures/current_dungeon_route_resources_validation.cs'
    shutil.copyfile(source,project/'Assets/Editor/CurrentDungeonRouteResourcesValidation.cs')
    definition=project/'Assets/Editor/RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'Zjcs.Official.Dungeons.NativeUI','spine-unity','spine-csharp'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (folder/'resources-validation-inputs.json').write_text(json.dumps(dict(generator=identity(Path(__file__).resolve()),fixture=identity(source),
        source=identity(folder/'resources-source-manifest.json'),outputs=mapping),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared native import validation:',len(fixture['assets']),'assets and',len(fixture['materials']),'material property sets.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
