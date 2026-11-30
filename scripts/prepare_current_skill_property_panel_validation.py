"""Prepare the complete current native property panel in the owned rendered Unity validation."""
import argparse
import json
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);project=work/'source/unity'
    if not(work/'committed-source-snapshot.json').is_file():raise ValueError('Use the owned existing isolated Unity snapshot')
    sources=[];compiled=[]
    for name in ('current-skill-detail-property-panel','current-skill-property-panel-resources'):
        path=work/name/'source-manifest.json';proof=json.loads(path.read_bytes());sources.append(identity(path))
        for row in proof['outputs']:
            source=ROOT/row['staged']['path']
            if identity(source)!=row['staged']:raise ValueError('Changed original property-panel validation input')
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);compiled.append(identity(target))
    folder=project/'Assets/CurrentSkillPropertyPanelValidation';editor=folder/'Editor';editor.mkdir(parents=True,exist_ok=True)
    runner=ROOT/'scripts/fixtures/current_skill_property_panel_validation.cs';compiled_runner=folder/'CurrentSkillPropertyPanelRunner.cs';shutil.copyfile(runner,compiled_runner)
    refs=['Zjcs.Official.ItemDetailUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI',
          'Zjcs.Official.World.NativeLabelUI','Zjcs.Presentation.Home','Unity.ugui','Unity.TextMeshPro']
    (folder/'CurrentSkillPropertyPanelValidation.asmdef').write_text(json.dumps(dict(name='CurrentSkillPropertyPanelValidation',references=refs),indent=2),encoding='utf-8')
    (editor/'CurrentSkillPropertyPanelValidation.Editor.asmdef').write_text(json.dumps(dict(name='CurrentSkillPropertyPanelValidation.Editor',
        references=['CurrentSkillPropertyPanelValidation'],includePlatforms=['Editor']),indent=2),encoding='utf-8')
    template=project/'Assets/CurrentSkillDetailWidgetsValidation/Editor/CurrentSkillDetailWidgetsValidation.cs'
    text=template.read_text('utf-8-sig').replace('CurrentSkillDetailWidgetsValidation','CurrentSkillPropertyPanelValidation').replace(
        'CurrentSkillDetailWidgetsRunner','CurrentSkillPropertyPanelRunner').replace('current-skill-detail-widgets','current-skill-property-panel')
    target=editor/'CurrentSkillPropertyPanelValidation.cs';target.write_bytes(text.encode())
    for path in (folder,*folder.rglob('*')):
        if path.suffix!='.meta'and not Path(str(path)+'.meta').is_file():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+('folderAsset: yes\n'if path.is_dir()else''),encoding='utf-8')
    proof=dict(generator=identity(Path(__file__).resolve()),sources=sources,compiled=compiled,runner=identity(runner),
        compiled_runner=identity(compiled_runner),editor_template=identity(template),editor=identity(target))
    (work/'current-skill-property-panel-validation-inputs.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('Prepared current native skill property panel, original row/effect components and explicit calculation probes.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);prepare(p.parse_args().work.resolve())
