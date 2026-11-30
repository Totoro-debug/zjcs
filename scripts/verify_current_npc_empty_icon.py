"""Verify the entire current native empty skill-icon declaration."""
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from verify_current_npc_skill_grid import declaration


def verify():
    source=OfficialSource()
    original=source.prepared_path/'official-code/client-source/ItemIconEmpty.cs'
    source.verify_code_files([original])
    text=original.read_text('utf-8-sig')
    before='LanguageUtils.TextKeyArgWrap text = new LanguageUtils.TextKeyArgWrap("ui_common_level_style_3", level);'
    after='Zjcs.Official.ProfessionUI.ProfessionItemText text = new Zjcs.Official.ProfessionUI.ProfessionItemText { Key = "ui_common_level_style_3", Args = new object[] { level } };'
    if text.count(before)!=1:
        raise ValueError('Review the current native level-text adapter')
    text=text.replace(before,after)
    port=ROOT/'unity/Assets/Game/Runtime/Official/NpcAdventureUI/ItemIconEmpty.cs'
    if declaration(text,'ItemIconEmpty')!=declaration(port.read_text('utf-8-sig'),'ItemIconEmpty'):
        raise ValueError('Retain the complete current native empty-slot icon declaration')
    return dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        original=identity(original),port=identity(port),
        operation='Whole native empty skill-icon declaration retained with namespace/type aliases and the existing key/argument text boundary.')


if __name__=='__main__':
    verify()
    print('Verified complete current native empty-slot icon declaration.')
