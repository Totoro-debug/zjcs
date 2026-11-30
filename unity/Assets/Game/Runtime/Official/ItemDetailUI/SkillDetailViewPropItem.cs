namespace Zjcs.Official.ItemDetailUI
{
	public class SkillDetailViewPropItem
	{
		public int PropSkillEcentityId;

		public string PropName;

		public Zjcs.Official.ProfessionUI.ProfessionPropertyConfig.PropItemValue PropValue = new Zjcs.Official.ProfessionUI.ProfessionPropertyConfig.PropItemValue();

		public static SkillDetailViewPropItem operator -(SkillDetailViewPropItem viewProp, SkillDetailViewPropItem nextViewProp)
		{
			return new SkillDetailViewPropItem
			{
				PropName = "",
				PropValue = viewProp.PropValue - nextViewProp.PropValue
			};
		}
	}
}
