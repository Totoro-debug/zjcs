using ElementType=Zjcs.Official.TreasureSlots.ElementType;
using PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;
namespace Zjcs.Official.TreasurePanelUI
{
public static class TreasureElementTabRules
{
public static ElementType ToElementType(this TreasureTabCatalog catalog)
	{
		switch (catalog)
		{
		case TreasureTabCatalog.Light:
			return ElementType.Light;
		case TreasureTabCatalog.Dark:
			return ElementType.Dark;
		case TreasureTabCatalog.Wind:
			return ElementType.Wind;
		case TreasureTabCatalog.Fire:
			return ElementType.Fire;
		case TreasureTabCatalog.Water:
			return ElementType.Water;
		case TreasureTabCatalog.Summary:
		case TreasureTabCatalog.Piece:
			return ElementType.None;
		default:
		{
			UnityEngine.Debug.LogError("未知的宝具标签类型！TreasureTabCatalog: "+catalog);
			return ElementType.None;
		}
		}
	}
public static (PropType addPercentProp, PropType reducePercentProp) ToElementFriendPropType(this ElementType elementType)
	{
		return elementType switch
		{
			ElementType.Light => (addPercentProp: PropType.LightDamageAdd, reducePercentProp: PropType.LightDamageReduce), 
			ElementType.Dark => (addPercentProp: PropType.DarkDamageAdd, reducePercentProp: PropType.DarkDamageReduce), 
			ElementType.Wind => (addPercentProp: PropType.WindDamageAdd, reducePercentProp: PropType.WindDamageReduce), 
			ElementType.Fire => (addPercentProp: PropType.FireDamageAdd, reducePercentProp: PropType.FireDamageReduce), 
			ElementType.Water => (addPercentProp: PropType.WaterDamageAdd, reducePercentProp: PropType.WaterDamageReduce), 
			_ => (addPercentProp: PropType.None, reducePercentProp: PropType.None), 
		};
	}
}
public enum TreasureElementFunction
{ChestGacha=24,TreasureFastActive=100,TreasureFastPromotion=101}
}
