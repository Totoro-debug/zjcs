"""Install the validated current native view used by the local route-leave flow."""
import argparse
import json
from pathlib import Path
import re
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from conversion_provenance import verify_recorded_source

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json'


def discard_isolated_font_cache(work,proof,expected):
    relative='unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    staged,=[r['staged'] for r in proof['outputs'] if r['path']==relative]
    source=ROOT/staged['path'];target=work/'movement-effects-unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    if expected['path']!=target.relative_to(ROOT).as_posix() or expected['sha256']!=staged['sha256'] or identity(source)!=staged:
        raise ValueError('Review the isolated dynamic font input')
    from prepare_current_partner_native import documents
    before=documents(source.read_text('utf-8-sig'));after=documents(target.read_text('utf-8-sig'))
    if before.keys()!=after.keys():raise ValueError('Dynamic font object structure changed')
    changed=[]
    for key in before:
        if before[key].keys()!=after[key].keys():raise ValueError('Dynamic font object type changed')
        for kind,fields in before[key].items():
            if fields.keys()!=after[key][kind].keys():raise ValueError('Dynamic font fields changed')
            changed.extend(str(key)+':'+field for field in fields if fields[field]!=after[key][kind][field])
    allowed={'11400000:m_GlyphTable','11400000:m_CharacterTable','11400000:m_UsedGlyphRects','11400000:m_FreeGlyphRects',
        '6670640831013375213:_typelessdata','8666714696072708842:m_SavedProperties'}
    if not set(changed)<=allowed:raise ValueError('Unexpected validated font mutation: '+str(changed))
    receipt=dict(source=staged,post_play=identity(target),changes=changed,
        operation='Discard isolated dynamic TMP glyph cache and shader material initialization after successful play validation; preserve the exact original validated input.')
    target.write_bytes(source.read_bytes());receipt['restored']=identity(target)
    (work/'current-dungeon-leave/dynamic-font-reset.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')


def install(work,refresh=False):
    work=work_directory(work);folder=work/'current-dungeon-leave';source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes())
    binding_path=folder/'bindings-source-manifest.json';binding=json.loads(binding_path.read_bytes())
    result=work/'dungeon-leave-result.json'
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current leave source differs')
    if validation['source']!=identity(proof_path) or validation['bindings']!=identity(binding_path):raise ValueError('Validate these exact current leave fields first')
    if json.loads(result.read_bytes()).get('passed') is not True:raise ValueError('Actual current leave flow has not passed')
    for row in (proof['generator'],binding['generator'],binding['mapper'],validation['generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source'] or identity(ROOT/row['compiled']['path'])!=row['compiled'] or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Actual compiled current leave view differs')
    for row in validation.get('consumers',[]):
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated current confirmation consumer changed')
    for row in validation['outputs']:
        if row['path'].endswith('/Assets/Official/Dungeons/Confirmation/LanguageFont.asset') and identity(ROOT/row['path'])!=row:
            discard_isolated_font_cache(work,proof,row)
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated current leave dependency changed: '+row['path'])
    original_code=[source.prepared_path/'official-code/client-source'/(name+'.cs') for name in ('DailyDungeonConfirmEnterPanel','TeamMemberConfirmPanel')]
    source.verify_code_files(original_code)
    if not refresh:
        canonical={}
        for name in ('current-room-source-manifest.json','current-window-source-manifest.json','current-fragments-source-manifest.json'):
            document=json.loads((RECEIPT.parent/name).read_bytes())
            for row in document['installed_outputs']:
                if row['path'].endswith('.meta') and (ROOT/row['path'][:-5]).is_file():
                    tokens=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                    if tokens:canonical[tokens[0]]=row['path'][:-5]
        all_outputs={r['path']:r for r in proof['outputs']};selected=[];reused=[]
        for row in proof['outputs']:
            if row['path'].endswith('.meta'):continue
            meta=all_outputs[row['path']+'.meta'];token,=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/meta['staged']['path']).read_text(),re.M)
            if token in canonical and canonical[token]!=row['path']:
                target=ROOT/canonical[token]
                if target.read_bytes()!=(ROOT/row['staged']['path']).read_bytes():raise ValueError('Shared leave dependency differs')
                reused.append(dict(path=row['path'],canonical=identity(target),guid=token))
            else:selected.extend((row,meta))
        selected.append(binding['output'])
        for row in selected:
            if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Current staged leave view changed')
            target=ROOT/row['path']
            if row['previous'] is None:
                if target.exists():raise ValueError('Preserve existing native leave dependency: '+row['path'])
            elif identity(target)!=row['previous']:raise ValueError('Preserve another session change: '+row['path'])
        old='unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonConfirmEnterPanel.prefab'
        retire=[identity(ROOT/(old+suffix)) for suffix in ('','.meta')]
        folders=set();base=ROOT/'unity/Assets/Official/Dungeons'
        for row in selected:
            parent=(ROOT/row['path']).parent
            while parent.is_relative_to(base) and parent!=base:
                if not Path(str(parent)+'.meta').is_file():folders.add(parent)
                parent=parent.parent
        for row in selected:
            target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
        metadata=[]
        for target in sorted(folders):
            meta=Path(str(target)+'.meta');token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+target.relative_to(ROOT).as_posix()).hex
            meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode());metadata.append(identity(meta))
        installed=dict(proof,bindings=binding,original_code=[identity(p) for p in original_code],reused=reused,
            validation=identity(validation_path),validation_result=identity(result),installation_generator=identity(Path(__file__).resolve()),
            installed_outputs=[identity(ROOT/r['path']) for r in selected]+metadata,retire=retire,retired=False)
        RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        print('Installed current native leave view and fields. Update its host, delete old runtime files, then refresh consumers.',flush=True)
        return
    installed=json.loads(RECEIPT.read_bytes())
    validated_code={row['source']['path']:row['source'] for row in validation['runtime']}
    validated_code.update({row['path']:row for row in validation.get('consumers',[])})
    for row in installed['installed_outputs']:
        actual=identity(ROOT/row['path'])
        if actual!=row and validated_code.get(row['path'])!=actual:raise ValueError('Installed current leave view changed')
    if any((ROOT/r['path']).exists() for r in installed['retire']):raise ValueError('Retire the two superseded confirmation files first')
    host=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Dungeons.cs';text=host.read_text('utf-8-sig')
    if 'Dungeons/UI/884_156692/DailyDungeonConfirmEnterPanel' in text or 'World.OfficialDungeonLeaveView.Open(' not in text:
        raise ValueError('Wire the current native leave view into the existing local host first')
    travel=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Travel.cs';travel_text=travel.read_text('utf-8-sig')
    if 'Dungeons/UI/884_156692/DailyDungeonConfirmEnterPanel' in travel_text or 'OfficialDungeonLeaveView.Open(' not in travel_text:
        raise ValueError('Wire the current native confirmation into the travel host')
    view=ROOT/'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonLeaveView.cs'
    outputs={r['path']:r for r in installed['installed_outputs']}
    for path in (host,travel,view,Path(str(view)+'.meta')):outputs[path.relative_to(ROOT).as_posix()]=identity(path)
    installed['installed_outputs']=list(outputs.values())
    installed['retired']=True;installed['installation_generator']=identity(Path(__file__).resolve())
    installed['validation']=identity(validation_path);installed['validation_result']=identity(result)
    for row in installed['runtime_scripts'].values():
        if row['path']==view.relative_to(ROOT).as_posix():row.update(identity(view))
    installed['scope']='Current native confirmation hierarchy installed at a generic path for local route-leave and travel refresh/recall hosts. The shared factory binds text, callbacks and placement before activation. Native import/font/material, show/hide clips and opening sound, route save/cold restore and settlement, travel text and cancel/confirm callback boundaries passed. Travel transaction rules remain owned by the existing host; online team coordination is outside this local view.'
    RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    changed={r['path'] for r in installed['installed_outputs']}
    image_path=RECEIPT.parent/'current-images-source-manifest.json';images=json.loads(image_path.read_bytes());existing={r['path'] for r in images['outputs']}
    for row in images['outputs']:
        if row['path'] in changed:row.update(identity(ROOT/row['path']))
    for path in sorted(changed-existing):
        if path.endswith('.prefab') or path.endswith('.cs'):images['outputs'].append(identity(ROOT/path))
    image_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    for name in ('current-grade-source-manifest.json','current-room-source-manifest.json','current-window-source-manifest.json','current-fragments-source-manifest.json'):
        path=RECEIPT.parent/name;document=json.loads(path.read_bytes())
        for row in document['installed_outputs']:
            if row['path'] in changed:row.update(identity(ROOT/row['path']))
        document['shared_consumer_update']=RECEIPT.relative_to(ROOT).as_posix()
        path.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers();print('Finalized current native leave view and source consumers.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--refresh-consumers',action='store_true');args=parser.parse_args();install(args.work.resolve(),args.refresh_consumers)
