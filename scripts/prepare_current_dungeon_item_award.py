"""Stage the current ordinary award container with the complete shared controller."""
import argparse
import json
from pathlib import Path
import re
from official_apk import ROOT
from official_source import OfficialSource
from home_native_prefab import register_script
from prepare_current_battle_hud import identity
from prepare_current_dungeon_controls import ControlResources,stage
from prepare_home_award_queue_runtime import clean,diagnostics


def verify_current_port():
    source=OfficialSource();original=source.prepared_path/'official-code/client-source/ItemAwardIcon.cs'
    source.verify_code_files([original]);text=diagnostics(clean(original.read_text('utf-8-sig')))
    text=re.sub(r'\bItemAwardIcon\b','HomeAwardIcon',text)
    for old,new in (
        ('private IItemIconManager ItemIconManager { get; set; }','public IHomeAwardIconServices Services { get; set; }'),
        ('ItemIconManager != null','Services != null'),('ItemIconManager.','Services.'),
        ('Parsers.Instance.ItemInfoParser.Get','Services.GetItemInfo'),
        ('MeManager.MainPlayer.GetItem','Services.GetItem'),('PlayerItemDataWrap item','IProfessionItemData item'),
        ('mItemInfo = item.Info;','mItemInfo = Services.GetItemInfo(item.Id);'),
        ('CultureNumberArg.Compact','Services.Compact'),
        ('ItemIconAppendAppearance','IHomeAwardAppearanceIcon'),('ItemIconTreasure','IHomeAwardTreasureIcon'),
        ('ItemIconAttachmentOutputAddition attachment = ItemIcon.GetAttachment<ItemIconAttachmentOutputAddition>(ItemIconAttachmentType.OutputAddition);','IHomeAwardOutputAddition attachment = Services.GetOutputAddition(ItemIcon);'),
        ('(Object)attachment == (Object)null','attachment == null'),('LanguageManager.Instance.GetText','Services.Text'),
    ):text=text.replace(old,new)
    port=ROOT/'unity/Assets/Game/Runtime/Official/HomeAwardUI/HomeAwardIcon.cs'
    body=port.read_text('utf-8-sig').split('namespace Zjcs.Official.HomeAwardUI\n{\n',1)[1].rstrip()
    def normalized_lines(value):return '\n'.join(line.rstrip() for line in value.strip().splitlines())
    if not body.endswith('}') or normalized_lines(text)!=normalized_lines(body[:-1]):
        raise ValueError('Review changed current original award controller before reusing the shared port')
    return dict(original=identity(original),port=identity(port),adapter=identity(Path(__file__).resolve()),
        shared_converter=identity(ROOT/'scripts/prepare_home_award_queue_runtime.py'),
        operation='Complete current original controller body equals the existing shared port after explicit dependency adapters, class/namespace renaming, diagnostic logging and trailing-line whitespace normalization. String literals are preserved. No ordinary-award-only restriction.')


class ItemAwardResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self,'ItemAwardIcon',ROOT/'unity/Assets/Game/Runtime/Official/HomeAwardUI/HomeAwardIcon.cs')


def prepare(work):
    compatibility=verify_current_port()
    stage(work,names=('ItemAwardIcon',),folder_name='current-dungeon-item-award',resources=ItemAwardResources,recovered_folder='current-dungeon-result-window-native')
    path=work/'current-dungeon-item-award/source-manifest.json';proof=json.loads(path.read_bytes());proof['controller_compatibility']=compatibility
    path.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
