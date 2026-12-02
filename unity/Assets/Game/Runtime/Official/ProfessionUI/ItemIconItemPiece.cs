// Original ItemIconItemPiece body; parser/player owners are explicit services.
namespace Zjcs.Official.ProfessionUI
{
public interface IProfessionItemPieceIconServices
{
    int? PieceMergeCount(int itemId);
    bool CanMergeItemPiece(int itemId);
}

public class ItemIconItemPiece : ItemIcon
{
	private int? mMergeCount;
	public IProfessionItemPieceIconServices Services { get; set; }

	private bool mShowProgress;

	public override ItemIcon Init(IProfessionItemInfo info)
	{
		mMergeCount = Services.PieceMergeCount(info.ClassId);
		base.Init(info);
		return this;
	}

	public override ItemIcon Init(IProfessionItemData itemData)
	{
		mMergeCount = Services.PieceMergeCount(itemData.Id);
		base.Init(itemData);
		return this;
	}

	public void ShowProgress()
	{
		mShowProgress = true;
		RefreshProgress();
	}

	private void RefreshProgress()
	{
		if (mShowProgress)
		{
			SetRequireCount(mMergeCount.Value);
		}
	}

	protected override bool SetCenterHintUIText()
	{
		if (Services.CanMergeItemPiece(myInfo.ClassId))
		{
			SetCenterHintText("ui_ItemIcon_centerHint_canMerge");
			return true;
		}
		return false;
	}

	protected override void OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		base.OnItemCountUpdate(itemData, preCount, sourceData);
		RefreshProgress();
		RefreshCenterHintUI();
	}

	public override void Clear()
	{
		mShowProgress = false;
		base.Clear();
	}
}

}
