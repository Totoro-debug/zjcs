// Complete original gem icon; explicit local resource and item-rank services.
using UnityEngine;
using UnityEngine.UI;
namespace Zjcs.Official.ProfessionUI {

public class ItemIconGem : ItemIcon
{
	[Header("已镶嵌")]
	public bool ShowInlaidIcon;

	public GameObject InlaidObj;

	public Image InlaidIconImage;

	private ProfessionResourceOperationBag mDisposableBag;

	public IGemItemIconServices Services { get; set; }

	public override ItemIcon Init(IProfessionItemInfo info)
	{
		//IL_000e: Unknown result type (might be due to invalid IL or missing references)
		base.Init(info);
		mDisposableBag = new ProfessionResourceOperationBag();
		return this;
	}

	public ItemIconGem SetRank(int rank)
	{
		SetText(new ProfessionItemText { Key = "GemItem.Rank", Args = new object[] { rank } });
		return this;
	}

	public ItemIconGem SetBottmRank(int rank)
	{
		SetBottomText(new ProfessionItemText { Key = "GemItem.Rank", Args = new object[] { rank } });
		return this;
	}

	public ItemIconGem SetRank()
	{
		int rank = Services.GetRank(myInfo);
		return SetRank(rank);
	}

	public ItemIconGem SetBottmRank()
	{
		int rank = Services.GetRank(myInfo);
		return SetBottmRank(rank);
	}

	public ItemIconGem ShowInlaid(EquipPos pos, bool inlaid)
	{
		InlaidObj.SetActive(inlaid);
		if (inlaid)
		{
			InlaidIconImage.sprite = mDisposableBag.Add(Services.Resources.LoadAsset<Sprite>("Assets/Image/" + GemItemIconLanguage.GetInlaidIcon(pos))).Result;
		}
		return this;
	}

	public override void Clear()
	{
		base.Clear();
		InlaidObj.SetActive(false);
		mDisposableBag?.Dispose();
	}
}

}
