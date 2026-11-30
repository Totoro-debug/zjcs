namespace Zjcs.Official.NpcAdventureUI
{
using ItemIcon = Zjcs.Official.ProfessionUI.ItemIcon;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using BlessLevelTextViewChanger = Zjcs.Official.ProfessionUI.BlessLevelTextViewChanger;

public class ItemIconEmpty : ItemIcon
{
	public BlessLevelTextViewChanger CurLevelTextView;

	protected override void OnEnableAndInited()
	{
	}

	protected override void OnDisableAndInited()
	{
	}

	public override ItemIcon Init(PlayerItemDataWrap data)
	{
		InitWrapper(null);
		CurLevelTextView.Refresh(isBlessing: false);
		return this;
	}

	public override ItemIcon Init(ItemInfo info)
	{
		InitWrapper(null);
		return this;
	}

	public void ShowLevel(bool show, int level = 0, bool isBlessing = false)
	{
		if (show && level != 0)
		{
			Zjcs.Official.ProfessionUI.ProfessionItemText text = new Zjcs.Official.ProfessionUI.ProfessionItemText { Key = "ui_common_level_style_3", Args = new object[] { level } };
			SetText(text);
		}
		else
		{
			HideText();
		}
		CurLevelTextView.Refresh(isBlessing);
	}
}

}
