"""Prepare exact current result-grade geometry, texture GPU and UI checks."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-result-grades';project=work/'movement-effects-unity'
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes());compiled=[];runtime=[]
    (work/'dungeon-result-grades-result.json').write_text('{"passed":false,"pending":true}\n',encoding='utf-8')
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Staged current result grade changed')
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);compiled.append(identity(target))
    for row in proof['runtime']:
        if row['path'].endswith('DailyDungeonResultPanelAdapter.cs'):continue
        source=ROOT/row['path'];target=project/source.relative_to(ROOT/'unity');shutil.copyfile(source,target);runtime.append(dict(source=identity(source),compiled=identity(target)))
    fixture=dict(sprites=[dict(row['expected'],guid=row['guid']) for row in proof['sprites']],textures=[],bindings=proof['bindings'])
    for row in proof['textures']:
        fields=row['original_fields'];fixture['textures'].append(dict(path=row['path'].removeprefix('unity/'),pixels_sha256=row['pixels_sha256'],format=row['format'],
            width=fields['m_Width'],height=fields['m_Height'],readable=fields['m_IsReadable'],mips=row['mips'],settings=fields['m_TextureSettings']))
    fixture_path=work/'dungeon-result-grades-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    template=ROOT/'scripts/fixtures/current_npc_icons_validation.cs';text=template.read_text('utf-8-sig')
    text=text.replace('CurrentNpcIconsValidation','CurrentDungeonResultGradesAssetsValidation').replace('Current NPC images:','Current result grades:').replace('npc-icons-fixture.json','dungeon-result-grades-fixture.json')
    start=text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>');end=text.index('        ContactSheet(sprites);',start)
    text=text[:start]+text[end:];text=text.replace('        ContactSheet(sprites);','')
    start=text.index('    static void ContactSheet(');text=text[:start]+'}\n'
    text=text.replace('Current NPC image GPU validation passed:','Current result grade GPU validation passed:').replace('real battle and partner catalogs.','all current grade assets.')
    editor=project/'Assets/Editor/CurrentDungeonResultGradesAssetsValidation.cs';editor.write_text(text,encoding='utf-8');compiled.append(identity(editor))
    runner=ROOT/'scripts/fixtures/current_dungeon_result_grades_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonResultGradesRunner.cs';shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs';text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonResultGradesValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonResultGradesRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonResultGradesAssetsValidation').replace('dungeon-window-flow','dungeon-result-grades')
    wrapper_target=project/'Assets/Editor/CurrentDungeonResultGradesValidation.cs';wrapper_target.write_text(text,encoding='utf-8')
    validation=dict(source=identity(proof_path),generator=identity(Path(__file__).resolve()),template=identity(template),editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),
                    wrapper=identity(wrapper_target),runtime=runtime,outputs=compiled,fixture=identity(fixture_path),consumers=[row for row in proof['runtime'] if row['path'].endswith('DailyDungeonResultPanelAdapter.cs')])
    (folder/'validation-inputs.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared current result grades: exact geometry/GPU payload and actual typed catalog UI.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
