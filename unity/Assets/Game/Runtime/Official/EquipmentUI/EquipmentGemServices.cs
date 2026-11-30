using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipmentGemDefinition
    {
        public int ClassId, ItemRank, Rank, PropId;
        public ProfessionPropertyType PropType;
        public string Icon;
        public bool IsSpecialProp;
    }
    public interface IEquipmentGemServices
    {
        IProfessionImageResourceLoader Resources { get; }
        EquipmentGemDefinition Gem(int itemId);
        string Text(string key, params object[] arguments);
        string ItemNameKey(int itemId);
        string PropertyName(ProfessionPropertyType type);
        long PropertyValue(int propId, int level, ProfessionPropertyType type);
        object DisplayPropertyValue(ProfessionPropertyType type, long value);
        object SpecialPropertyDescription(int itemId);
        void PopupRankMismatch(PlayerGemBlessPropItem owner, string key);
        void PopupBless(PlayerGemBlessPropItem owner, int rank, string description, bool effect);
    }
}
