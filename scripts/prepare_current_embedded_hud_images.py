"""Resolve current embedded/builtin HUD Sprites through their real consumers."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import Apk,ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images import CATALOG,CATALOG_ROW,HudSprites,external_consumers,guid,sha
from prepare_current_round_title_images import HUD,PANEL,SPRITES,fingerprint,activate,verify

RECEIPT=ROOT/'assets/reference/battle-hud/current-embedded-images-source-manifest.json'
DAMAGE=ROOT/'assets/reference/battle-hud/damage-ui-native-source-manifest.json'
CASES=[dict(file='UIMask-eb1b1ef6f1.png',prefab='main',native='FightMainPanel',
    node='/FightMainPanel/Content/Bottom/Anim/RightBtnContent/FunctionEntryChatQuick/Content/Panel/Scroll View/Viewport',
    current='/FightMainPanel/Content/Bottom/Anim/RightBtnContentSlot/RightBtnContent/FunctionEntryChatQuick/Content/Panel/Scroll View/Viewport'),
    dict(file='light__4_-fdad172ef5.png',prefab='boss_item',native='FightMainPanelBossUIItem',
    node='/FightMainPanelBossUIItem/ImgeHead/FireGlow',current='/FightMainPanelBossUIItem/ImgeHead/FireGlow'),
    dict(file='Imprint-1ea76c191c.png',prefab='',node='',resource='cab-483c259097bc410347811379035157cd:8794428860178931394')]


def prepare(work):
    work=work_directory(work);source=OfficialSource();panel=json.loads(PANEL.read_bytes());damage=json.loads(DAMAGE.read_bytes())
    if any(p['manifest']!=source.version or p['apk_sha256']!=source.apk_sha256 for p in (panel,damage)):
        raise ValueError('Current embedded image source differs')
    inputs=[identity(PANEL),identity(DAMAGE)];bindings=[];removals=[];catalog=CATALOG.read_bytes()
    old_bindings={r[1].decode():r[2].decode()for r in CATALOG_ROW.findall(catalog)}
    with Apk.current() as apk:
        native=HudSprites(apk)
        for case in CASES:
            record=dict(case)
            if case.get('native'):
                prefab,=[r for r in panel['prefabs']if r['name']==case['native']];path=ROOT/prefab['output']
                if sha(path.read_bytes())!=prefab['output_sha256']:raise ValueError('Current embedded-image prefab recovery differs')
                inputs.append(identity(path));data=json.loads(path.read_bytes());docs=data['documents']
                transforms={int(k):v['RectTransform']for k,v in docs.items()if 'RectTransform'in v}
                def node_path(k):
                    row=transforms[k];parent=row['m_Father']['fileID'];name=docs[str(row['m_GameObject']['fileID'])]['GameObject']['m_Name']
                    return(node_path(parent)if parent in transforms else '')+'/'+name
                transform,=[v for k,v in transforms.items()if node_path(k)==case['current']]
                go=docs[str(transform['m_GameObject']['fileID'])]['GameObject']
                component,=[(v['component']['fileID'],docs[str(v['component']['fileID'])]['MonoBehaviour'])for v in go['m_Component']
                    if 'm_Sprite'in docs[str(v['component']['fileID'])].get('MonoBehaviour',{})]
                pointer=component[1]['m_Sprite'];key,=[k for k,v in data['external'].items()if v==pointer]
                record.update(component=component[0],native_pointer=pointer,selection='Exact current native Image.m_Sprite at the declared prefab node.')
            else:
                key=case['resource'];row=damage['resources'][key]
                if row['type']!='Sprite' or row['source']['manifest']!=source.version:raise ValueError('Current damage Sprite source differs')
                record['selection']='Exact current Imprint Sprite in the complete native damage-prefab resource closure.'
            cab,path_id=key.rsplit(':',1);file=apk.env.get_cab(cab)or apk.env.find_file(cab);obj=file.objects[int(path_id)]
            if obj.type.name!='Sprite':raise ValueError('An embedded HUD source is not a Sprite')
            if case.get('resource')and sha(obj.get_raw_data())!=damage['resources'][key]['original_sha256']:
                raise ValueError('Current Imprint source object differs')
            old=SPRITES/case['file']
            if old_bindings[case['file']]!=guid(old):raise ValueError('Previous embedded image binding differs')
            value=native.sprite(obj);record.update(original=value['identity'],native_reference=key,original_sha256=sha(obj.get_raw_data()),
                source=apk.provenance(obj),previous_guid=old_bindings[case['file']],pointer=dict(fileID=21300000,guid=value['guid'],type=2))
            bindings.append(record);removals.extend(identity(p)for p in (old,Path(str(old)+'.meta')))
        if external_consumers(work,bindings):raise ValueError('Rebind all other old embedded image consumers first')
        replacements={r['file']:r['pointer']['guid']for r in bindings}
        native.outputs[CATALOG]=CATALOG_ROW.sub(lambda m:m[1]+('{fileID: 21300000, guid: '+replacements[m[2].decode()]+', type: 2}').encode()if m[2].decode()in replacements else m[0],catalog)
        rows=[]
        for path,raw in native.outputs.items():
            if path.suffix=='.meta':raw=raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            if path!=CATALOG and path.exists()and path.read_bytes()!=raw:raise ValueError('Preserve a changed native image: '+str(path))
            staged=work/'embedded-images-staged'/path.relative_to(ROOT);staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=staged.relative_to(ROOT).as_posix(),sha256=sha(raw),previous_sha256=sha(path.read_bytes())if path.exists()else None))
        fixture=dict(sprites=[r['expected']for r in native.sprites.values()],textures=[dict(path=r['path'].removeprefix('unity/'),
            width=r['original_fields']['m_Width'],height=r['original_fields']['m_Height'],readable=r['original_fields']['m_IsReadable'],
            settings=r['original_fields']['m_TextureSettings'],**{k:r[k]for k in ('format','mips','pixels_sha256')})for r in native.textures.values()],
            bindings=[dict(file=r['file'],prefab=r['prefab'],node=r['node'],path=native.sprites[r['original']]['path'].removeprefix('unity/'))for r in bindings])
        fixture_path=work/'embedded-hud-images-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,bindings=bindings,
            sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=rows,removals=removals,
            generator=identity(Path(__file__).resolve()),fixture=identity(fixture_path),previous_hud_receipt=identity(HUD),
            previous_consumer_layout=identity(ROOT/'unity/Assets/Official/Combat/HUD/panels-runtime.json'),
            validation=[identity(ROOT/'scripts'/name)for name in ('prepare_current_round_title_images.py','fixtures/current_embedded_hud_images_validation.cs',
                'fixtures/current_round_title_images_validation.cs','fixtures/current_npc_icons_validation.cs',
                'fixtures/current_native_speed_integration_validation.cs','fixtures/current_native_speed_integration_editor.cs')],
            scope='Only the declared built-in mask, boss glow and damage imprint image aliases are replaced; their full current Sprite and texture data are retained.')
    project=work/'movement-effects-unity';editor=project/'Assets/Editor'
    for row in rows:
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged'],target)
    text=(ROOT/'scripts/fixtures/current_npc_icons_validation.cs').read_text('utf-8-sig').replace('CurrentNpcIconsValidation','CurrentEmbeddedHudImageObjects')
    text=text.replace('npc-icons-fixture.json','embedded-hud-images-fixture.json').replace('Current NPC images:','Current embedded HUD images:')
    start=text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>')
    (editor/'CurrentEmbeddedHudImageObjects.cs').write_text(text[:start]+'        CurrentEmbeddedHudImagesValidation.Render();\n    }\n}\n',encoding='utf-8')
    text=(ROOT/'scripts/fixtures/current_round_title_images_validation.cs').read_text('utf-8-sig')
    text=text.replace('CurrentRoundTitleImagesValidation','CurrentEmbeddedHudImagesValidation').replace('CurrentRoundTitleImageObjects','CurrentEmbeddedHudImageObjects')
    text=text.replace('round-title-images','embedded-hud-images').replace('public static class CurrentEmbeddedHudImagesValidation','public static partial class CurrentEmbeddedHudImagesValidation')
    text=text.replace('public string file,node,path;','public string file,node,path,prefab;')
    a=text.index('    public static void Render()');b=text.index('    static void Finish(',a)
    text=text[:a]+text[b:]
    (editor/'CurrentEmbeddedHudImagesValidation.cs').write_text(text,encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_embedded_hud_images_validation.cs',editor/'CurrentEmbeddedHudImagesValidation.Render.cs')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'embedded-hud-images-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'embedded-hud-images-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting exact embedded image GPU and production flow.')),encoding='utf-8')
    print('Prepared three current embedded HUD images:',len(proof['textures']),'complete textures;',len(rows),'outputs.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify(RECEIPT)
    elif args.work:
        if args.activate:activate(args.work.resolve(),RECEIPT,'embedded-hud-images')
        else:prepare(args.work.resolve())
    else:parser.error('--work is required')
