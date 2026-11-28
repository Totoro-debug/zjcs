"""Migrate retained bitmap-font loading keys to complete current native fonts."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_partner_native import documents
from prepare_current_hud_images import CATALOG,CATALOG_ROW,guid,sha,write_receipt

DAMAGE=ROOT/'assets/reference/battle-hud/damage-ui-native-source-manifest.json'
HUD=ROOT/'assets/reference/battle-hud/current-images-source-manifest.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-number-fonts-source-manifest.json'
NUMBERS=ROOT/'unity/Assets/Official/Combat/Numbers/Resources/Combat/Numbers'
DEPENDENCIES=ROOT/'unity/Assets/Official/Combat/Numbers/Dependencies'
RUNTIME=ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleHudCatalog.cs'
EDITOR=ROOT/'unity/Assets/Game/Editor/Combat/OfficialBattleWorldDamageAssetTools.cs'
HUD_EDITOR=ROOT/'unity/Assets/Game/Editor/Combat/OfficialBattleHudAssetTools.cs'


def fingerprint(proof):
    return sha(json.dumps(dict(outputs=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']],
        fixture=proof['fixture'],validation=proof['validation']),sort_keys=True).encode())


def stage(work):
    work=work_directory(work);source=OfficialSource();damage=json.loads(DAMAGE.read_bytes());installed=damage['installed']
    revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if damage['manifest']!=source.version or damage['apk_sha256']!=source.apk_sha256:raise ValueError('Current native font source differs')
    outputs={};inputs=[identity(DAMAGE)];canonical_inputs=[];closure={};guid_index={}
    def canonical(path):
        name=path.relative_to(ROOT).as_posix();expected=installed[name];raw=path.read_bytes()
        if sha(raw)==expected:origin='working_tree'
        else:
            commit=revision
            blob=subprocess.check_output(['git','show',commit+':'+name]);variants=(blob,blob.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
            raw=next((v for v in variants if sha(v)==expected),None)
            if raw is None:raise ValueError('Recover the exact current native font dependency: '+name)
            origin='verified_git_blob:'+commit
        record=dict(path=name,sha256=expected,origin=origin,commit=revision)
        if record not in canonical_inputs:canonical_inputs.append(record)
        return raw
    for name in installed:
        if name.endswith('.meta'):
            match=re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/name).read_bytes())
            if match:guid_index[match[1].decode()]=ROOT/name[:-5]
    def dependency(old_guid):
        if old_guid.startswith('0000000000000000'):return old_guid
        if old_guid in closure:return closure[old_guid]['guid']
        source_path=guid_index[old_guid];raw=canonical(source_path);meta=canonical(Path(str(source_path)+'.meta'))
        relative=source_path.relative_to(ROOT/'unity/Assets/Official/Combat/DamageUI');target=DEPENDENCIES/relative
        key=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-number-font:'+old_guid).hex
        closure[old_guid]=dict(source=source_path.relative_to(ROOT).as_posix(),path=target.relative_to(ROOT).as_posix(),guid=key)
        for value in set(re.findall(rb'\bguid: ([a-f0-9]{32})',raw)):
            replacement=dependency(value.decode());raw=raw.replace(b'guid: '+value,b'guid: '+replacement.encode())
        outputs[target]=raw;outputs[Path(str(target)+'.meta')]=meta.replace(old_guid.encode(),key.encode())
        return key
    world=json.loads((ROOT/'unity/Assets/Official/Combat/HUD/world-ui.json').read_bytes());aliases=[];removals=[];hud_files=[]
    for old in sorted(NUMBERS.glob('*.fontsettings')):
        name,original_prefix=old.stem.rsplit('_',1)
        row,=[(k,v)for k,v in damage['resources'].items()if v.get('type')=='Font'and Path(v['output'].replace('\\','/')).stem==name]
        key,record=row
        if not record['original_sha256'].startswith(original_prefix):raise ValueError('The retained font loading key refers to another original font')
        native=ROOT/'unity/Assets/Official/Combat/DamageUI'/record['output'].replace('\\','/')
        raw=canonical(native);font=next(iter(documents(raw.decode('utf-8-sig').replace('\r\n','\n')).values()))['Font'];before=next(iter(documents(old.read_text('utf-8-sig')).values()))['Font']
        if font['m_CharacterRects']!=before['m_CharacterRects']:raise ValueError('Review a changed current font glyph mapping before replacing it: '+name)
        for value in set(re.findall(rb'\bguid: ([a-f0-9]{32})',raw)):
            raw=raw.replace(b'guid: '+value,b'guid: '+dependency(value.decode()).encode())
        outputs[old]=raw;outputs[Path(str(old)+'.meta')]=Path(str(old)+'.meta').read_bytes()
        world_key,=[k for k in world['fonts']if k.lower()==key.lower()];image=ROOT/'unity/Assets/Official/Combat/HUD/Sprites'/Path(world['fonts'][world_key]['file']).name
        hud_files.append(image.name)
        retired=[image,Path(str(image)+'.meta')]
        for suffix in ('.png','.png.meta','.mat','.mat.meta'):retired.append(old.with_name(old.stem+suffix))
        removals.extend(identity(p)for p in retired)
        material_guid=font['m_DefaultMaterial']['guid'];material_path=ROOT/closure[material_guid]['path']
        aliases.append(dict(path=old.relative_to(ROOT).as_posix(),resource='Combat/Numbers/'+old.stem,name=font['m_Name'],
            original=key,original_sha256=record['original_sha256'],native=identity(native),font=font,material=material_path.relative_to(ROOT).as_posix(),
            previous=identity(old),retired_image=image.name))
    if len(aliases)!=5 or len(set(hud_files))!=5:raise ValueError('Review the current number-font migration scope')
    raw=CATALOG.read_bytes();matched=[]
    def retire(match):
        if match[2].decode()in hud_files:matched.append(match[2].decode());return b''
        return match[0]
    outputs[CATALOG]=re.compile(CATALOG_ROW.pattern+rb'\r?\n').sub(retire,raw)
    if set(matched)!=set(hud_files):raise ValueError('The obsolete font Sprite aliases are not fully bound')
    raw=RUNTIME.read_bytes()
    if raw.count(b'sprites.Length != 701')!=1:raise ValueError('Review the current HUD Sprite count guard')
    outputs[RUNTIME]=raw.replace(b'sprites.Length != 701',b'sprites.Length != 696')
    raw=HUD_EDITOR.read_bytes();outputs[HUD_EDITOR]=raw.replace(b'701',b'696')
    outputs[EDITOR]=(ROOT/'scripts/templates/OfficialBattleNumberFontAssetTools.cs').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
    folders=set()
    for path in list(outputs):
        parent=path.parent
        while parent.is_relative_to(ROOT/'unity/Assets')and not parent.exists():folders.add(parent);parent=parent.parent
    for path in folders:
        meta=Path(str(path)+'.meta');key=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-number-font-folder:'+path.relative_to(ROOT).as_posix()).hex
        outputs[meta]=('fileFormatVersion: 2\r\nguid: '+key+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    rows=[]
    for path,raw in outputs.items():
        target=work/'number-fonts-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=sha(raw),previous_sha256=sha(path.read_bytes())if path.exists()else None))
    textures=[]
    for entry in closure.values():
        path=ROOT/entry['path'];raw=outputs[path]
        if b'\nTexture2D:'not in raw:continue
        match=re.search(rb'(?m)^  _typelessdata: ([a-fA-F0-9]+)\r?$',raw)
        if match is None:raise ValueError('Review native bitmap texture serialization')
        pixels=bytes.fromhex(match[1].decode());small=raw[:match.start()]+b'  _typelessdata: PIXELS\n'+raw[match.end():]
        data=next(iter(documents(small.decode('utf-8-sig').replace('\r\n','\n')).values()))['Texture2D'];width=data['m_Width'];height=data['m_Height']
        if data['m_TextureFormat']!=4 or data['m_MipCount']!=1 or len(pixels)!=width*height*4:raise ValueError('Review current font texture topology')
        textures.append(dict(path=path.relative_to(ROOT/'unity').as_posix(),pixels_sha256=sha(pixels),format=4,width=width,height=height,
            readable=bool(data['m_IsReadable']),settings=data['m_TextureSettings'],mips=[dict(level=0,width=width,height=height,rgba_size=len(pixels),rgba_sha256=sha(pixels))]))
    fixture=dict(sprites=[],textures=textures,fonts=[dict(path=r['path'].removeprefix('unity/'),resource=r['resource'],name=r['name'],
        font=r['font'],material=r['material'].removeprefix('unity/'))for r in aliases],retired_aliases=hud_files)
    fixture_path=work/'number-fonts-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,canonical_inputs=canonical_inputs,aliases=aliases,
        dependencies=list(closure.values()),outputs=rows,removals=removals,fixture=identity(fixture_path),generator=identity(Path(__file__).resolve()),
        previous_hud_receipt=identity(HUD),
        validation=[identity(ROOT/'scripts'/name)for name in ('templates/OfficialBattleNumberFontAssetTools.cs','fixtures/current_number_fonts_validation.cs',
            'fixtures/current_round_title_images_validation.cs','fixtures/current_npc_icons_validation.cs','fixtures/current_native_speed_integration_validation.cs')],
        scope='Complete current bitmap fonts and independent native material/texture/shader dependencies retain existing font loading keys; old PNGs, approximate materials and unused font Sprite aliases are retired.')
    proof['previous_receipts']=[identity(ROOT/'assets/reference'/name)for name in (
        'npc-icons-source-manifest.json','battle-hud/npc-portraits-source-manifest.json','partner-npc-icons-source-manifest.json',
        'battle-hud/status-item-source-manifest.json','battle-hud/current-world-tip-images-source-manifest.json',
        'battle-hud/current-round-title-images-source-manifest.json','battle-hud/current-embedded-images-source-manifest.json',
        'battle-hud/current-native-speed-integration-source-manifest.json','battle-hud/world-damage-source-manifest.json')]
    project=work/'movement-effects-unity';editor=project/'Assets/Editor'
    for row in rows:
        if ROOT/row['path']in (EDITOR,HUD_EDITOR):continue
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged'],target)
    text=(ROOT/'scripts/fixtures/current_npc_icons_validation.cs').read_text('utf-8-sig').replace('CurrentNpcIconsValidation','CurrentNumberFontObjects')
    text=text.replace('npc-icons-fixture.json','number-fonts-fixture.json').replace('Current NPC images:','Current number-font texture:')
    start=text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>')
    (editor/'CurrentNumberFontObjects.cs').write_text(text[:start]+'        CurrentNumberFontsValidation.Render();\n    }\n}\n',encoding='utf-8')
    text=(ROOT/'scripts/fixtures/current_round_title_images_validation.cs').read_text('utf-8-sig')
    text=text.replace('CurrentRoundTitleImagesValidation','CurrentNumberFontsValidation').replace('CurrentRoundTitleImageObjects','CurrentNumberFontObjects')
    text=text.replace('round-title-images','number-fonts').replace('public static class CurrentNumberFontsValidation','public static partial class CurrentNumberFontsValidation')
    a=text.index('    public static void Render()');b=text.index('    static void Finish(',a);text=text[:a]+text[b:]
    (editor/'CurrentNumberFontsValidation.cs').write_text(text,encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_number_fonts_validation.cs',editor/'CurrentNumberFontsValidation.Render.cs')
    shutil.copyfile(ROOT/next(r['staged']for r in rows if ROOT/r['path']==EDITOR),editor/'OfficialBattleWorldDamageAssetTools.cs')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    editor_receipt=work/'assets/reference/battle-hud'/RECEIPT.name;editor_receipt.parent.mkdir(parents=True,exist_ok=True)
    editor_receipt.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'number-fonts-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'number-fonts-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting actual native number-font and main-HUD validation.')),encoding='utf-8')
    print('Prepared five complete current number fonts:',len(closure),'independent native dependencies;',len(removals),'obsolete files scheduled for removal.',flush=True)
    return proof


def check_sources(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current number-font source differs')
    verify_recorded_source(proof['generator'])
    for row in proof['validation']:verify_recorded_source(row)
    for row in proof['inputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current number-font input differs: '+row['path'])
    for row in proof['canonical_inputs']:
        if sha((ROOT/row['path']).read_bytes())==row['sha256']:continue
        raw=subprocess.check_output(['git','show',row['commit']+':'+row['path']])
        if not any(sha(v)==row['sha256']for v in (raw,raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))):
            raise ValueError('The exact recorded native font input differs: '+row['path'])


def retire_consumers(work,proof):
    patterns=work/'number-fonts-retired-guids.txt';values=[]
    for row in proof['removals']:
        if row['path'].endswith('.meta'):values.append(re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/row['path']).read_bytes())[1].decode())
    patterns.write_text('\n'.join(values)+'\n',encoding='utf-8')
    command=['rg','-l','-F','-f',str(patterns),'unity/Assets']
    for suffix in ('asset','fontsettings','mat','prefab','controller','anim','cs','json'):command.extend(['-g','*.'+suffix])
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    if result.returncode not in (0,1):raise ValueError(result.stderr)
    allowed={CATALOG.relative_to(ROOT).as_posix(),*[r['path']for r in proof['aliases']],*[r['path']for r in proof['removals']]}
    actual={Path(p).as_posix()for p in result.stdout.splitlines()}
    if not actual<=allowed:raise ValueError('Rebind all remaining obsolete font consumers: '+str(sorted(actual-allowed)))


def activate(work):
    from prepare_current_hud_images import compose_npc_consumer
    work=work_directory(work);proof=json.loads((work/RECEIPT.name).read_bytes());check_sources(proof)
    result=json.loads((work/'number-fonts-result.json').read_bytes())
    if not result.get('passed')or result.get('inputs')!=fingerprint(proof):raise ValueError('Complete the exact original font/GPU and production main-HUD checks first')
    if identity(HUD)!=proof['previous_hud_receipt']:raise ValueError('The shared HUD image receipt changed')
    for row in proof['previous_receipts']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Preserve a changed shared font consumer receipt: '+row['path'])
    project=work/'movement-effects-unity';previous={r['path']:r['previous_sha256']for r in proof['outputs']}
    integration=ROOT/'assets/reference/battle-hud/current-native-speed-integration-source-manifest.json'
    integration_data=json.loads(integration.read_bytes());runtime_key=RUNTIME.relative_to(ROOT).as_posix()
    prior_catalog,=[r for r in integration_data['runtime']if r['path']==runtime_key]
    if prior_catalog['sha256']!=previous[runtime_key]:raise ValueError('The preceding speed catalog source differs')
    for row in proof['outputs']:
        path=ROOT/row['path'];old=sha(path.read_bytes())if path.exists()else None
        if old!=row['previous_sha256']or sha((ROOT/row['staged']).read_bytes())!=row['sha256']:raise ValueError('Preserve a changed number-font output: '+row['path'])
        if path==HUD_EDITOR:continue
        validated=project/Path(row['path']).relative_to('unity')
        if path==EDITOR:validated=project/'Assets/Editor/OfficialBattleWorldDamageAssetTools.cs'
        if sha(validated.read_bytes())!=row['sha256']:raise ValueError('Validate the exact current number-font output: '+row['path'])
    if (project/'Assets/Editor/CurrentNumberFontsValidation.Render.cs').read_bytes()!=(ROOT/'scripts/fixtures/current_number_fonts_validation.cs').read_bytes():
        raise ValueError('Validate the exact native number-font fixture')
    for row in proof['removals']:
        path=ROOT/row['path']
        if path.is_symlink()or path.parent.resolve()not in (NUMBERS.resolve(),(ROOT/'unity/Assets/Official/Combat/HUD/Sprites').resolve())or identity(path)!=row:
            raise ValueError('Refusing a changed or unowned obsolete font resource: '+row['path'])
    retire_consumers(work,proof)
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    for row in proof['removals']:(ROOT/row['path']).unlink()
    installed={r['path']:r['sha256']for r in proof['outputs']};catalog=next(r for r in proof['outputs']if ROOT/r['path']==CATALOG)
    consumers=compose_npc_consumer(catalog['previous_sha256'],catalog['sha256'])
    hud=json.loads(HUD.read_bytes());hud['consumer_receipts']=consumers
    retired_names={r['retired_image']for r in proof['aliases']};hud['remaining']=[r for r in hud['remaining']if r['file']not in retired_names]
    retired_hud=[r for r in proof['removals']if '/HUD/Sprites/'in r['path']]
    for group in ('removals','previous_resources'):hud[group].extend(retired_hud)
    for row in hud['outputs']:
        if row['path']==catalog['path']:row['sha256']=catalog['sha256']
    hud['installed'][catalog['path']]=catalog['sha256']
    update=dict(generator=proof['generator'],receipt=RECEIPT.relative_to(ROOT).as_posix(),previous=proof['previous_hud_receipt'],
        operation=proof['scope'])
    hud.setdefault('consumer_resource_updates',[]).append(update);write_receipt(HUD,hud)
    consumers.append(identity(HUD))
    # Keep the existing source-receipt dependency order; no receipt points to a later receipt's hash.
    for name in ('status-item-source-manifest.json','current-world-tip-images-source-manifest.json',
                 'current-round-title-images-source-manifest.json','current-embedded-images-source-manifest.json'):
        path=ROOT/'assets/reference/battle-hud'/name;data=json.loads(path.read_bytes())
        if 'current_hud_receipt'in data:data['current_hud_receipt']=identity(HUD)
        for row in data['outputs']:
            if row['path']in installed:row['sha256']=installed[row['path']]
        if 'consumer_receipts'in data:data['consumer_receipts']=[identity(ROOT/r['path'])for r in data['consumer_receipts']]
        data.setdefault('dependency_receipt_updates',[]).append(update);write_receipt(path,data);consumers.append(identity(path))
    data=integration_data
    for row in data['runtime']:
        if row['path']==runtime_key:
            if row['sha256']!=previous[runtime_key]:raise ValueError('The preceding speed catalog source differs')
            row['sha256']=installed[runtime_key]
    data.setdefault('dependency_receipt_updates',[]).append(update);write_receipt(integration,data);consumers.append(identity(integration))
    legacy=ROOT/'assets/reference/battle-hud/world-damage-source-manifest.json';data=json.loads(legacy.read_bytes())
    retired={r['path']for r in proof['removals']}
    data['outputs']=[r for r in data['outputs']if r['path']not in retired]
    for row in data['outputs']:
        if row['path']in installed:row['sha256']=installed[row['path']]
    for row in data.get('runtime',[]):
        if row['path']in installed:row['sha256']=installed[row['path']]
    data.setdefault('font_resource_updates',[]).append(update);write_receipt(legacy,data);consumers.append(identity(legacy))
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof['consumer_receipts']=consumers;write_receipt(RECEIPT,proof);verify()


def verify():
    proof=json.loads(RECEIPT.read_bytes());check_sources(proof)
    for row in proof['outputs']+proof['consumer_receipts']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed number-font output or shared receipt differs: '+row['path'])
    for row in proof['removals']:
        if (ROOT/row['path']).exists():raise ValueError('An obsolete bitmap-font dependency remains: '+row['path'])
    print('Verified five complete current number fonts; thirty obsolete image/material files removed without backups.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(activate if args.activate else stage)(args.work.resolve())
    else:parser.error('--work is required')
