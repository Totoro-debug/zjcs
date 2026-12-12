"""Port every current condition node serialized by the original MapPlayer graph."""
from official_source import current_version
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_requests import method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapPlayerTipDots'
NAMESPACE = 'Zjcs.Official.MapPlayerTipDots'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-player-tip-nodes-source-manifest.json'
NAMES = ('TipDotEquipMismatchConditionNode', 'TipDotEquipMissConditionNode',
         'TipDotHasSkillMismatchConditionNode', 'TipDotPlayerHpHasTipConditionNode',
         'TipDotSkillCanEquipConditionNode', 'TipDotSkillConditionNodeBase', 'SkillItemNodeInstanceInfo')

PORTS = '''using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BagTipDots;
using EquipPos = Zjcs.Official.BagTipDots.EquipPos;
namespace Zjcs.Official.MapPlayerTipDots
{
    // No predicates are implemented by these contracts. The map/UI owner must
    // supply the same original player's live state, parsers and event dispatch.
    public interface IMapPlayerTipDotContext
    {
        IMapTipPlayer MainPlayer { get; }
        IMapTipSettings GameSettings { get; }
        IMapTipProfessionParser ProfessionBaseInfoParser { get; }
        IMapTipEquipParser EquipTypeInfoParser { get; }
        string GetItemNameText(int itemId);
    }
    public interface IMapTipPlayer
    {
        Profession Profession { get; }
        float HpPercent { get; }
        event Action<Profession,Profession> OnProfessionChange;
        event Action<Profession> OnProfessionPromote;
        event Action<int,ItemType,int,ulong,ulong> OnSkillUpdate;
        event Action<int,ItemType,int,int> OnSkillExchange;
        event Action<EquipPos,ulong,ulong> OnEquipUpdate;
        event Action<MapTipItem,long,object> OnItemCountUpdate;
        event Action<float> OnHpUpdate;
        bool TryGetEquip(EquipPos pos, out MapTipItem item);
        bool HasItemByType(List<ItemType> types);
        MapTipItem GetItem(ulong itemIndex);
        MapTipItem GetItemById(int itemId);
        Dictionary<ItemType,List<MapTipItem>> GetEquipSkills(int plan);
        void GetSkillItems(int plan, List<MapTipItem> output);
        IEnumerable<MapTipItem> FindItemsByType(ItemType type);
        Dictionary<int,ulong> GetSkillSlotData(int plan, ItemType type);
        bool IsSkillAvailableForCurProfession(int skillId);
        bool IsSkillEquippedInPlan(int skillId, int plan);
        bool HasCureItem();
    }
    public abstract class MapTipItem { public abstract int Id { get; } public abstract MapTipItemInfo Info { get; } }
    public abstract class MapTipItemInfo { public abstract int ClassId { get; } public abstract ItemType ItemType { get; } public abstract object PartInfo { get; } }
    public interface IMapTipSettings { int SkillPlanMaxCount { get; } float PlayerHpRedDotThreshold { get; } ISet<ItemType> EquipTypes { get; } }
    public interface IMapTipProfessionParser { MapTipProfessionInfo Get(Profession profession); bool IsSkillAvailableForProfession(int skill, Profession profession); }
    public abstract class MapTipProfessionInfo { public abstract int Rank { get; } }
    public interface IMapTipEquipParser
    {
        int CanEquip(Profession profession, ItemType type, EquipPos pos);
        EquipPos GetEquipPosByItemType(ItemType type);
        List<ItemType> GetSupportEquipTypeByProfession(EquipPos pos, Profession profession);
    }
    public abstract class MapTipCookingInfo { public abstract CookingType Type { get; } }
    public struct MapTipSkillInfo { public ItemType SkillKind; public int Slot; }
    public interface IMapTipNodeEventCenter { Action<int> OnSkillPlanChanged { get; set; } }
    internal static class EnumListClone
    {
        // Selected original ListCloner<T>.Fill enum/value branch. In particular,
        // self-fill creates a fresh list; it never clears its own source.
        public static void Fill<T>(ref List<T> target, List<T> source) where T:struct,Enum
        {
            if(source == null) { target = null; return; }
            if(target == null || target == source) target = new List<T>(); else target.Clear();
            target.AddRange(source);
        }
    }
}
'''


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Review changed map player tip source')
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / 'client-source' / (name + '.cs') for name in NAMES])
    cloner = code / 'cloneable-source/GFrameCore.Extensions.Cloneable/ListCloner.cs'
    inputs.update(source.verify_code_files([cloner]))
    equipment_enum = code / 'common-source/Common/EquipPos.cs'
    bag_enum = ROOT / 'unity/Assets/Game/Runtime/Official/BagTipDots/EquipPos.cs'
    def tokens(text): return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text))
    if tokens(method(equipment_enum.read_text('utf-8-sig'), 'public enum EquipPos')) != tokens(method(bag_enum.read_text('utf-8-sig'), 'public enum EquipPos')):
        raise ValueError('Original equipment-slot enum identity changed')
    inputs.update(source.verify_code_files([equipment_enum]))
    inputs[bag_enum.relative_to(ROOT).as_posix()] = sha(bag_enum.read_bytes())
    DEST.mkdir(exist_ok=True); meta(DEST)
    for name in NAMES:
        text = (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig')
        text = re.sub(r'(?m)^using (?:Common|Framework|GFrameCore.Extensions.Cloneable);\n', '', text)
        text = re.sub(r'(?m)^\[MenuPath\([^\n]*\n', '', text)
        text = text.replace(', IFillable<TipDotNodeBase>', '')
        text = text.replace('MeManager.MainPlayer', 'Context.MainPlayer')
        text = text.replace('Parsers.Instance.', 'Context.').replace('Parsers.GameSettings', 'Context.GameSettings')
        text = re.sub(r'\bPlayer\b(?= (?:mPlayer|mainPlayer))', 'IMapTipPlayer', text)
        text = text.replace('PlayerItemDataWrap', 'MapTipItem').replace('AwardSourceData', 'object')
        text = text.replace('ProfessionBaseInfo professionBaseInfo', 'MapTipProfessionInfo professionBaseInfo')
        text = text.replace('EquipTypeInfoParser equipTypeInfoParser', 'IMapTipEquipParser equipTypeInfoParser')
        text = text.replace('(itemData.Info.PartInfo as CookingInfo)', '(itemData.Info.PartInfo as MapTipCookingInfo)')
        text = text.replace('SkillPanelRedDotItem.SkillInfo', 'MapTipSkillInfo')
        text = text.replace('ITipDotNodeEventCenter', 'IMapTipNodeEventCenter')
        text = text.replace('Player.IsSkillEquippedInPlan', 'Context.MainPlayer.IsSkillEquippedInPlan')
        text = text.replace('CloneableHelper.ThrowException(source == null, GetType().Name);', 'throw new ArgumentException(GetType().Name, nameof(source));')
        text = re.sub(r'ClonerResolver.Instance.GetClonerWithVerify<List<(\w+)>>\(\).Fill', r'EnumListClone.Fill<\1>', text)
        text = text.replace('string itemNameKey = LanguageUtils.GetItemNameKey(SkillId);\n\t\tstring text = LanguageManager.Instance.GetText(itemNameKey);',
                            'string text = Context.GetItemNameText(SkillId);')
        start = re.search(r'(?m)^public (?:abstract )?class ', text).start(); body = text[start:]
        brace = body.index('{') + 1
        body = body[:brace] + '\n\tpublic IMapPlayerTipDotContext Context { get; set; }\n' + body[brace:]
        if name == 'TipDotSkillCanEquipConditionNode':
            # This class inherits its context from its original skill-node base.
            body = body.replace('\n\tpublic IMapPlayerTipDotContext Context { get; set; }\n', '', 1)
            brace = body.index('{') + 1
            body = body[:brace] + '\n\tpublic IMapTipNodeEventCenter EventCenter { get; set; }\n' + body[brace:]
        text = ('// Complete selected original node; only player/parser/clone SDK boundaries differ.\n'
            'using System;\nusing System.Collections;\nusing System.Collections.Generic;\nusing System.Linq;\n'
            'using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.BagTipDots;\n'
            'using EquipPos = Zjcs.Official.BagTipDots.EquipPos;\n'
            + '\nnamespace ' + NAMESPACE + '\n{\n[Serializable]\n' + body + '\n}\n')
        path = DEST / (name + '.cs'); path.write_text(text, 'utf8', newline='\n'); meta(path)
    for name in ('Profession', 'ItemType', 'CookingType'):
        path = code / 'common-source/Common' / (name + '.cs'); inputs.update(source.verify_code_files([path]))
        text = path.read_text('utf-8-sig'); prefix, body = text.split('namespace Common;', 1)
        # Description attributes are authoring/localization metadata; enum values
        # and aliases are retained verbatim and consumed by the original parser.
        body = re.sub(r'(?m)^\s*\[(?:Description|FieldDesc|EnumMember)[^\n]*\n', '', body)
        target = DEST / (name + '.cs')
        target.write_text('using System;\nnamespace ' + NAMESPACE + '\n{\n' + body.strip() + '\n}\n', 'utf8', newline='\n'); meta(target)
    ports = DEST / 'MapPlayerTipDotBindings.cs'; ports.write_text(PORTS, 'utf8', newline='\n'); meta(ports)
    assembly = DEST / (NAMESPACE + '.asmdef')
    assembly.write_text(json.dumps(dict(name=NAMESPACE, autoReferenced=False, references=[
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.BagTipDots']), indent=2) + '\n', 'utf8', newline='\n'); meta(assembly)
    for path in (Path(__file__), ROOT / 'scripts/prepare_current_map_root_views.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'), *DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs,
        scope='Complete selected original MapPlayer condition nodes and serialized enums. '
              'Formal player/parser/event owners must be injected before original graph activation; full player UI remains required.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__': prepare()
