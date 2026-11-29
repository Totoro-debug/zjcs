"""Validate the current row's real icon initialization across native pool lifetimes."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_award_item import verify


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-award-item';folder.mkdir(exist_ok=True);project=work/'movement-effects-unity'
    runtime=[]
    base=ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI'
    for name in ('AwardPanelItem.cs','AwardPanelItem.cs.meta','Zjcs.Official.BattleResultUI.asmdef'):
        source=base/name;target=project/source.relative_to(ROOT/'unity');shutil.copyfile(source,target)
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    fixture=ROOT/'scripts/fixtures/current_dungeon_award_item_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonAwardItemRunner.cs';shutil.copyfile(fixture,target)
    template=ROOT/'scripts/fixtures/current_dungeon_shared_confirm_editor.cs'
    text=template.read_text('utf-8-sig').replace('SharedConfirm','AwardItem').replace('shared-confirm','award-item')
    text=text.replace('CurrentDungeonAwardItemAssetsValidation.Check();','')
    driver=project/'Assets/Editor/CurrentDungeonAwardItemValidation.cs';driver.write_bytes(text.encode())
    source=OfficialSource();proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        compatibility=verify(),runtime=runtime,runner=identity(fixture),compiled_runner=identity(target),template=identity(template),driver=identity(driver))
    (folder/'validation-inputs.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    (work/'dungeon-award-item-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared full current award-row initialization and native icon lifetime checks.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
