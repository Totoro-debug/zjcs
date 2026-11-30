using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public enum EquipAttributeType { None, Normal, SingleProp, MultipleProp, SpecialProp, PassiveSkill }
    public enum AttributeImplType { Prop, PassiveSkill }
    public enum SpecialPropSystemType { Suit, Equip, Gem }
    public enum PropState { UnAcitve, Mutex, NoBless, Effect, UnEffect }

    // Transient projections of original EquipInfo/ItemParamEquip. The formal
    // equipment subsystem owns the durable instance and every numeric rule.
    public sealed class EquipmentDetailInfo
    {
        public int ClassId, Rank, Level, BlessLevel, LevelExtension, AppendAppearanceItemId, Position;
        public IEquipmentIconInfo ItemInfo;
        public Dictionary<int, int> SuitId;
    }
    public class EquipmentPropBase
    {
        public int PropId;
        public EquipAttributeType AttributeType;
        public AttributeImplType ImplementationType;
        public object Source;
    }
    public sealed class EquipmentNormalPropValue : EquipmentPropBase
    {
        public ProfessionPropertyType PropType;
        public double PropFactor;
    }
    public sealed class EquipmentParam
    {
        public int Level, BlessLevel, EquipSuitId;
        public ProfessionPropertyType SecPropType;
        public bool HasSorted;
        public Dictionary<int, EquipmentPropBase> OtherProps;
        public Dictionary<int, int> InlayGems;
    }
    public sealed class PlayerEquipPropContext
    {
        public EquipmentParam EquipParam;
        public int UpgradeLevel, ServerRank, PutEquipOnPlayerProfession;
        public EquipmentDetailInfo EquipInfo;
        public List<int> EquipedSuitIds, EffectSpecialPropIdList;
        public IEquipmentIconItem EquipItemData;
        public bool IgnoreMutex;
        public bool IsBless => EquipParam.BlessLevel > 0 && IsRankMatch;
        public bool IsRankMatch => EquipInfo.Rank == ServerRank;
        public bool HasRandomProp
        {
            get
            {
                foreach (var prop in EquipParam.OtherProps.Values) if (prop == null) return true;
                return false;
            }
        }
    }
    public sealed class PlayerEquipValueContext
    {
        public EquipmentPropBase EquipPropBase;
        public bool IsActive;
        public PlayerEquipPropContext PlayerEquipPropContext;
        public PlayerEquipValueContext(EquipmentPropBase prop, PlayerEquipPropContext context, bool isActive)
        { EquipPropBase = prop; PlayerEquipPropContext = context; IsActive = isActive; }
    }
    public struct EquipmentPropertyValue
    {
        public ProfessionPropertyType Type;
        public long Value, BlessValue, RawBlessValue;
    }
    public sealed class EquipmentSpecialDescription
    {
        public object Description;
        public string RawDescription, MultipleBlessDescription;
        public IProfessionHyperLinkHandlerProvider Links;
    }
}
