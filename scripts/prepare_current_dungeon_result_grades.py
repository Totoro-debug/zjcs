"""Stage all current official end-panel grade sprites and their typed catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_hud_images import HudSprites
from prepare_partner_card_native import guid

OLD=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native'
SCRIPT=ROOT/'unity/Assets/Game/Runtime/Official/DungeonImages/OfficialDungeonResultGradeCatalog.cs'
CONSUMER=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPanelAdapter.cs'


class GradeImages(HudSprites):
    def __init__(self,apk):
        super().__init__(apk);self.folder=ROOT/'unity/Assets/Official/Dungeons/ResultGrades'

    def write(self,kind,obj,native):
        row=super().write(kind,obj,native);meta=Path(str(ROOT/row['path'])+'.meta')
        old_meta=OLD/'GradeSprites'/(obj.read().m_Name+'.png.meta')
        token=guid(old_meta) if kind=='Sprite' else uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-result-grade:'+kind+':'+row['identity']).hex
        self.outputs[meta]=self.outputs[meta].replace(row['guid'].encode(),token.encode());row['guid']=token
        if 'expected' in row:row['expected']['guid']=token
        return row


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-result-grades';folder.mkdir(exist_ok=True)
    recovery,_=open_current_recovery(work)
    try:
        apk=recovery.apk;assets=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));by_guid={r['guid']:r for r in assets if r['guid']}
        selection,=[r for r in assets if r['path']=='Assets/ScriptableConfig/Modules/DailyDungeon/DailyDungeonSettings.asset']
        settings_obj=apk.asset(selection['bundle'],selection['path']);settings=recovery.fields(settings_obj);native=GradeImages(apk);entries=[];selected={}
        for grade in settings['GradeDatas']:
            token=grade['EndPanelGradeSpriteProxy']['mAssetGuid']
            if token not in selected:
                asset=by_guid[token];obj,=[p.deref() for name,p in apk.container(asset['bundle']) if name==asset['path'] and p.deref().type.name=='Sprite']
                row=native.sprite(obj);selected[token]=dict(row=row,address=asset,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            value=selected[token];entries.append(dict(grade=grade['GradeType'],asset_guid=token,sprite=dict(fileID=21300000,guid=value['row']['guid'],type=2),name=value['row']['expected']['name']))
        if len({e['grade'] for e in entries})!=len(entries):raise ValueError('Duplicate current grade mapping')
        catalog='unity/Assets/Game/Resources/Dungeons/ResultGrades/Catalog.asset'
        text=('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
              '  m_ObjectHideFlags: 0\n  m_Script: {fileID: 11500000, guid: '+guid(Path(str(SCRIPT)+'.meta'))+', type: 3}\n'
              '  m_Name: CurrentDungeonResultGradeCatalog\n  Manifest: '+apk.version+'\n  Entries:\n')
        for row in entries:text+='  - Grade: '+str(row['grade'])+'\n    Sprite: {fileID: 21300000, guid: '+row['sprite']['guid']+', type: 2}\n'
        native.outputs[ROOT/catalog]=text.replace('\n','\r\n').encode()
        native.outputs[ROOT/(catalog+'.meta')]=('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-result-grade-catalog').hex+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode()
        outputs=[]
        for path,raw in native.outputs.items():
            target=folder/'staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(),previous=identity(path) if path.is_file() else None,staged=identity(target)))
        retired=[p for p in (OLD/'GradeSprites').iterdir() if p.is_file()]+[Path(str(OLD/'GradeSprites')+'.meta'),OLD/'grade-sprites.json',OLD/'grade-sprites.json.meta']
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
                   settings=dict(source=apk.provenance(settings_obj),object_sha256=hashlib.sha256(settings_obj.get_raw_data()).hexdigest(),grades=settings['GradeDatas']),
                   bindings=entries,selected=selected,sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=outputs,
                   runtime=[identity(SCRIPT),identity(Path(str(SCRIPT)+'.meta')),identity(CONSUMER)],retire=[identity(p) for p in sorted(retired)],
                   converters=[identity(ROOT/'scripts'/name) for name in ('prepare_current_hud_images.py','prepare_unity_profession_skill_icons.py','prepare_unity_map12_team_panel_sprites.py')],
                   scope='Current native end-panel grade sprites, geometry, atlas textures and actual grade mapping staged at generic paths; import/GPU/runtime/render validation and installation pending.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current result grades:',len(entries),'grade mappings,',len(selected),'sprites,',len(native.textures),'complete textures.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work.resolve())
