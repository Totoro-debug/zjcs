"""Replace the two historical round-title images by exact current prefab PPtrs."""
import argparse
import copy
import json
from pathlib import Path
import re
import shutil
import uuid

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_hud_images import CATALOG, CATALOG_ROW, HudSprites, external_consumers, guid, sha, write_receipt, compose_npc_consumer

HUD=ROOT/'assets/reference/battle-hud/current-images-source-manifest.json'
PANEL=ROOT/'assets/reference/battle-hud/current-panel-source-manifest.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-round-title-images-source-manifest.json'
SPRITES=ROOT/'unity/Assets/Official/Combat/HUD/Sprites'
PREFIX='/FightMainPanel/Content/Top/FixedContent/RoundTitle/'
ALIASES={
    PREFIX+'SaveToggle/Btn/Nor':'ImgRoundTitle__Video-4cc58ce759.png',
    PREFIX+'SaveToggle/Btn/Pre/Icon':'ImgRoundTitle_Start_Recording-30a55c0c42.png',
}


def fingerprint(proof):
    return sha(json.dumps(dict(outputs=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']],
        fixture=proof['fixture'],validation=proof['validation']),sort_keys=True).encode())


def prepare(work):
    work=work_directory(work);source=OfficialSource();panel=json.loads(PANEL.read_bytes());hud=json.loads(HUD.read_bytes())
    if any(p['manifest']!=source.version or p['apk_sha256']!=source.apk_sha256 for p in (panel,hud)):
        raise ValueError('Current round-title input differs')
    main,=[r for r in panel['prefabs']if r['name']=='FightMainPanel'];recovered=ROOT/main['output']
    if identity(recovered)['sha256']!=main['output_sha256']:raise ValueError('Current main prefab recovery differs')
    data=json.loads(recovered.read_bytes());docs=data['documents'];trans={int(k):v['RectTransform']for k,v in docs.items()if 'RectTransform'in v}
    def path(fid):
        row=trans[fid];parent=row['m_Father']['fileID'];name=docs[str(row['m_GameObject']['fileID'])]['GameObject']['m_Name']
        return (path(parent)if parent in trans else '')+'/'+name
    hierarchy={path(k):r for k,r in trans.items()};catalog=CATALOG.read_bytes();old_bindings={r[1].decode():r[2].decode()for r in CATALOG_ROW.findall(catalog)}
    old_runtime=json.loads((ROOT/'unity/Assets/Official/Combat/HUD/panels-runtime.json').read_bytes())
    old_nodes={r['path']:r for p in old_runtime['prefabs']if p['key']=='main'for r in p['nodes']}
    bindings=[];removals=[];inputs=[identity(PANEL),identity(recovered)]
    with Apk.current() as apk:
        native=HudSprites(apk)
        for node,name in ALIASES.items():
            if Path(old_nodes[node]['image_sprite_file']).name!=name:raise ValueError('Review the retained round-title image node: '+node)
            old=SPRITES/name
            if guid(old)!=old_bindings[name]:raise ValueError('Old round-title binding differs')
            go=docs[str(hierarchy[node]['m_GameObject']['fileID'])]['GameObject']
            component,=[(r['component']['fileID'],docs[str(r['component']['fileID'])]['MonoBehaviour'])for r in go['m_Component']
                if 'm_Sprite'in docs[str(r['component']['fileID'])].get('MonoBehaviour',{})]
            pointer=component[1]['m_Sprite'];key,=[k for k,v in data['external'].items()if v==pointer]
            cab,path_id=key.rsplit(':',1);file=apk.env.get_cab(cab)or apk.env.find_file(cab)
            obj=file.objects[int(path_id)]
            if obj.type.name!='Sprite':raise ValueError('The exact native round-title pointer is not a Sprite')
            value=native.sprite(obj)
            bindings.append(dict(file=name,node=node,component=component[0],native_pointer=pointer,native_reference=key,original=value['identity'],
                original_sha256=sha(obj.get_raw_data()),source=apk.provenance(obj),previous_guid=old_bindings[name],
                pointer=dict(fileID=21300000,guid=value['guid'],type=2),
                selection='Exact current native Image.m_Sprite on the matching full main-panel node.'))
            removals.extend(identity(p)for p in (old,Path(str(old)+'.meta')))
        by_file={r['file']:r for r in bindings}
        def replace(match):
            row=by_file.get(match[2].decode())
            return match[1]+('{fileID: 21300000, guid: '+row['pointer']['guid']+', type: 2}').encode()if row else match[0]
        native.outputs[CATALOG]=CATALOG_ROW.sub(replace,catalog)
        if external_consumers(work,bindings):raise ValueError('Rebind other old round-title image consumers first')
        rows=[]
        for target,raw in native.outputs.items():
            if target.suffix=='.meta':raw=raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            if target!=CATALOG and target.exists()and target.read_bytes()!=raw:raise ValueError('Preserve another current native payload: '+str(target))
            staged=work/'round-title-images-staged'/target.relative_to(ROOT);staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            rows.append(dict(path=target.relative_to(ROOT).as_posix(),staged=staged.relative_to(ROOT).as_posix(),sha256=sha(raw),previous_sha256=sha(target.read_bytes())if target.exists()else None))
        fixture=dict(sprites=[s['expected']for s in native.sprites.values()],textures=[dict(path=t['path'].removeprefix('unity/'),
            width=t['original_fields']['m_Width'],height=t['original_fields']['m_Height'],readable=t['original_fields']['m_IsReadable'],
            settings=t['original_fields']['m_TextureSettings'],**{k:t[k]for k in ('format','mips','pixels_sha256')})for t in native.textures.values()],
            bindings=[dict(file=r['file'],node=r['node'],path=native.sprites[r['original']]['path'].removeprefix('unity/'))for r in bindings])
        fixture_path=work/'round-title-images-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,bindings=bindings,
            sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=rows,removals=removals,
            generator=identity(Path(__file__).resolve()),fixture=identity(fixture_path),previous_hud_receipt=identity(HUD),
            previous_consumer_layout=identity(ROOT/'unity/Assets/Official/Combat/HUD/panels-runtime.json'),
            validation=[identity(ROOT/'scripts/fixtures'/n)for n in ('current_round_title_images_validation.cs','current_npc_icons_validation.cs',
                'current_native_speed_integration_validation.cs','current_native_speed_integration_editor.cs')],
            scope='Only the two round-title image aliases and their full current native dependencies are replaced; round/record rules retain their actual separate sources.')
    project=work/'movement-effects-unity'
    for row in rows:
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged'],target)
    editor=project/'Assets/Editor';text=(ROOT/'scripts/fixtures/current_npc_icons_validation.cs').read_text('utf-8-sig')
    text=text.replace('CurrentNpcIconsValidation','CurrentRoundTitleImageObjects').replace('npc-icons-fixture.json','round-title-images-fixture.json')
    text=text.replace('Current NPC images:','Current round-title images:')
    start=text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>');end=text.index('    static void ContactSheet(',start)
    text=text[:start]+'        CurrentRoundTitleImagesValidation.Render();\n    }\n}\n'
    (editor/'CurrentRoundTitleImageObjects.cs').write_text(text,encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_round_title_images_validation.cs',editor/'CurrentRoundTitleImagesValidation.cs')
    # The real production controller/main HUD flow is reused without replacing its classes.
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'round-title-images-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'round-title-images-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting current round-title GPU and real main-HUD flow.')),encoding='utf-8')
    print('Prepared two current round-title images:',len(native.textures),'complete textures;',len(rows),'outputs.',flush=True)
    return proof


def check_inputs(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current round-title source differs')
    verify_recorded_source(proof['generator'])
    for row in proof['validation']:verify_recorded_source(row)
    for row in proof['inputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current round-title input changed: '+row['path'])


def activate(work,receipt=RECEIPT,channel='round-title-images'):
    work=work_directory(work);proof=json.loads((work/receipt.name).read_bytes());check_inputs(proof)
    result=json.loads((work/(channel+'-result.json')).read_bytes())
    if not result.get('passed')or result.get('inputs')!=fingerprint(proof):raise ValueError('Complete the exact native round-title GPU and production HUD flow first')
    if identity(HUD)!=proof['previous_hud_receipt'] or identity(ROOT/proof['previous_consumer_layout']['path'])!=proof['previous_consumer_layout']:
        raise ValueError('The shared HUD inputs changed before activation')
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path'];old=sha(path.read_bytes())if path.exists()else None
        if old!=row['previous_sha256']:raise ValueError('Preserve a changed shared image output: '+row['path'])
        if sha((ROOT/row['staged']).read_bytes())!=row['sha256']or sha((project/Path(row['path']).relative_to('unity')).read_bytes())!=row['sha256']:
            raise ValueError('Validate the exact current round-title payload: '+row['path'])
    if external_consumers(work,proof['bindings']):raise ValueError('Rebind all old round-title consumers before deletion')
    for row in proof['removals']:
        path=ROOT/row['path']
        if path.is_symlink()or path.parent.resolve()!=SPRITES.resolve()or identity(path)!=row:
            raise ValueError('Refusing an altered or unowned obsolete image: '+row['path'])
    status_path=ROOT/'assets/reference/battle-hud/status-item-source-manifest.json'
    tips_path=ROOT/'assets/reference/battle-hud/current-world-tip-images-source-manifest.json'
    status=json.loads(status_path.read_bytes());tips=json.loads(tips_path.read_bytes())
    for data in (status,tips):
        if data['current_hud_receipt']!=proof['previous_hud_receipt']:raise ValueError('Reconcile the current shared HUD dependency receipts first')
    previous_dependencies=[identity(status_path),identity(tips_path)]
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    for row in proof['removals']:(ROOT/row['path']).unlink()
    catalog,=[r for r in proof['outputs']if ROOT/r['path']==CATALOG]
    consumers=compose_npc_consumer(catalog['previous_sha256'],catalog['sha256'])
    hud=json.loads(HUD.read_bytes());hud['consumer_receipts']=consumers
    hud['bindings'].extend(proof['bindings']);retired={r['file']for r in proof['bindings']}
    hud['remaining']=[r for r in hud['remaining']if r['file']not in retired]
    for group in ('sprites','textures'):
        existing={r['identity']for r in hud[group]}
        hud[group].extend(r for r in proof[group]if r['identity']not in existing)
    for group in ('removals','previous_resources'):hud[group].extend(proof['removals'])
    installed={r['path']:r['sha256']for r in proof['outputs']}
    rows={r['path']:r for r in hud['outputs']}
    for path,digest in installed.items():
        if path in rows:rows[path]['sha256']=digest
        else:hud['outputs'].append(dict(path=path,sha256=digest))
        hud['installed'][path]=digest
    hud.setdefault('consumer_resource_updates',[]).append(dict(generator=proof['generator'],receipt=receipt.relative_to(ROOT).as_posix(),
        input_receipt=proof['previous_hud_receipt'],retired_resource_hashes=proof['removals'],operation=proof['scope']))
    write_receipt(HUD,hud)
    update=dict(generator=proof['generator'],receipt=receipt.relative_to(ROOT).as_posix(),previous=proof['previous_hud_receipt'],
        operation='Only the declared image aliases change; all status and world-tip payloads and bindings remain identical.')
    status['current_hud_receipt']=identity(HUD);status.setdefault('dependency_receipt_updates',[]).append(update);write_receipt(status_path,status)
    tips['current_hud_receipt']=identity(HUD)
    tips['consumer_receipts']=[identity(ROOT/r['path'])for r in tips['consumer_receipts']]
    tips.setdefault('dependency_receipt_updates',[]).append(update);write_receipt(tips_path,tips)
    if receipt!=RECEIPT and RECEIPT.exists():
        earlier=json.loads(RECEIPT.read_bytes())
        aliases={r[1].decode():r[2].decode()for r in CATALOG_ROW.findall(CATALOG.read_bytes())}
        for binding in earlier['bindings']:
            if aliases[binding['file']]!=binding['pointer']['guid']:raise ValueError('An earlier current image alias changed')
        for row in earlier['outputs']:
            if row['path']in installed:row['sha256']=installed[row['path']]
        earlier['consumer_receipts']=[identity(ROOT/r['path'])for r in earlier['consumer_receipts']]
        earlier.setdefault('dependency_receipt_updates',[]).append(update);write_receipt(RECEIPT,earlier)
    proof['previous_dependency_receipts']=previous_dependencies
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof['consumer_receipts']=[identity(HUD),*consumers,identity(status_path),identity(tips_path)]
    if receipt!=RECEIPT and RECEIPT.exists():proof['consumer_receipts'].append(identity(RECEIPT))
    write_receipt(receipt,proof);verify(receipt)


def verify(receipt=RECEIPT):
    proof=json.loads(receipt.read_bytes());check_inputs(proof)
    for row in proof['outputs']+proof['consumer_receipts']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed round-title image or shared receipt differs: '+row['path'])
    for row in proof['removals']:
        if (ROOT/row['path']).exists():raise ValueError('An obsolete round-title image remains')
    print('Verified',len(proof['bindings']),'complete current image aliases; old PNGs and metadata removed without backups.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(activate if args.activate else prepare)(args.work.resolve())
    else:parser.error('--work is required')
