"""Prepare native shared skill-detail widget rendering against current configured cases."""
import argparse
import json
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);project=work/'source/unity'
    if not(work/'committed-source-snapshot.json').is_file():raise ValueError('Use the existing owned isolated Unity snapshot')
    records=[]
    for name in ('current-skill-detail-widgets','current-skill-detail-widget-resources'):
        path=work/name/'source-manifest.json';source=json.loads(path.read_bytes());records.append(identity(path))
        for row in source['outputs']:
            path=ROOT/row['staged']['path']
            if identity(path)!=row['staged']:raise ValueError('Changed shared widget validation input')
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    data_path=work/'current-npc-skill-details/detail-data.json';data=json.loads(data_path.read_bytes())
    def pos(value):return dict(X=value[0],Y=value[1])
    fixture=dict(skills=[dict(id=row['ClassId'],tags=row['Tags'])for row in data['skills']],
        ranges=[dict(id=int(key),diameter=row[0],center=pos(row[1]),positions=[pos(v)for v in row[2]],types=row[3])for key,row in data['ranges'].items()],
        professions=[dict(id=row['Profession'],previous=row['PrePro'],icon=row['Icon1'])for row in data['tables']['profession_base']])
    fixture_path=work/'current-skill-detail-widgets-fixture.json';fixture_path.write_bytes((json.dumps(fixture,indent=2)+'\n').encode())
    folder=project/'Assets/CurrentSkillDetailWidgetsValidation';editor=folder/'Editor';editor.mkdir(parents=True,exist_ok=True)
    runner=ROOT/'scripts/fixtures/current_skill_detail_widgets_validation.cs';compiled=folder/'CurrentSkillDetailWidgetsRunner.cs';shutil.copyfile(runner,compiled)
    refs=['Zjcs.Official.ItemDetailUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.NpcAdventureUI',
          'Zjcs.Official.World.NativeTerrain','Zjcs.Presentation.Home','Unity.ugui','Unity.TextMeshPro']
    (folder/'CurrentSkillDetailWidgetsValidation.asmdef').write_text(json.dumps(dict(name='CurrentSkillDetailWidgetsValidation',references=refs),indent=2),encoding='utf-8')
    (editor/'CurrentSkillDetailWidgetsValidation.Editor.asmdef').write_text(json.dumps(dict(name='CurrentSkillDetailWidgetsValidation.Editor',
        references=['CurrentSkillDetailWidgetsValidation'],includePlatforms=['Editor']),indent=2),encoding='utf-8')
    template=project/'Assets/CurrentNpcSelectionItemValidation/Editor/CurrentNpcSelectionItemFlowValidation.cs'
    text=template.read_text('utf-8-sig').replace('CurrentNpcSelectionItemFlowValidation','CurrentSkillDetailWidgetsValidation').replace(
        'CurrentNpcSelectionItemFlowRunner','CurrentSkillDetailWidgetsRunner').replace('dungeon-npc-selection-item-flow','current-skill-detail-widgets')
    text=text.replace('CurrentNpcSelectionItemFlow','CurrentSkillDetailWidgets')
    compiled_editor=editor/'CurrentSkillDetailWidgetsValidation.cs';compiled_editor.write_bytes(text.encode())
    for path in (folder,*folder.rglob('*')):
        if path.suffix!='.meta'and not Path(str(path)+'.meta').exists():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+('folderAsset: yes\n'if path.is_dir()else''),encoding='utf-8')
    proof=dict(generator=identity(Path(__file__).resolve()),sources=records,data=identity(data_path),fixture=identity(fixture_path),
        runner=identity(runner),compiled=identity(compiled),editor_template=identity(template),editor=identity(compiled_editor))
    (work/'current-skill-detail-widgets-validation-inputs.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('Prepared current native shared detail widgets:',len(fixture['skills']),'tag sets,',len(fixture['ranges']),'ranges.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);prepare(p.parse_args().work.resolve())
