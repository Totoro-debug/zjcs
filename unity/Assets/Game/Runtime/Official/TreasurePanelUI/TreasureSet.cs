// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using Zjcs.Official.ItemFilterListUI;
using System.Collections.Generic;

using UnityEngine;

public class TreasureSet : Zjcs.Official.ItemFilterListUI.BaseMultiLayerItemSet, ITreasureSetActor
{
    private ITreasureSetServices services;
    private ITreasureSetServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure set services before activation.");
    public void ConfigureSet(ITreasureSetServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	private bool mDisplayPieceMerge;

	[SerializeField]
	private GameObject mTreasureItemPrefab;

	private List<ItemIconTreasurePiece> mIconTreasurePieces = new List<ItemIconTreasurePiece>();

	protected void OnEnable()
	{
		Services.Icons.OnTreasureRefresh += MainPlayer_OnTreasureRefresh;
	}

	protected void OnDisable()
	{
		mIconTreasurePieces.Clear();
		if (Services.Icons.PlayerAvailable)
		{
			Services.Icons.OnTreasureRefresh -= MainPlayer_OnTreasureRefresh;
		}
	}

	private void MainPlayer_OnTreasureRefresh(IProfessionItemData obj, bool arg2)
	{
		if ((mIconTreasurePieces?.Count ?? 0) > 0)
		{
			int classId = obj.Info.ClassId;
			int pieceId = Services.GetPieceIdByTreasureId(classId);
			int num = mIconTreasurePieces.FindIndex((ItemIconTreasurePiece it) => it.myInfo.ClassId == pieceId);
			if (num >= 0)
			{
				ItemIconTreasurePiece itemIconTreasurePiece = mIconTreasurePieces[num];
				mIconTreasurePieces.RemoveAt(num);
				TreasureMultiLayerItem component = ((Component)((Component)itemIconTreasurePiece).transform.parent).GetComponent<TreasureMultiLayerItem>();
				InitTreasureIcon(classId, component.GetItemIcon());
			}
		}
	}

	public override GameObject OnRefreshItem(Transform trans, ShowMultiLayerItemInfo info)
	{
		TreasureMultiLayerItem component = ((Component)trans).GetComponent<TreasureMultiLayerItem>();
		int classId = info.ItemInfo.ClassId;
		return ((Component)((Services.IsTreasurePiece(classId)) ? InitTreasurePieceIcon(classId, component.GetItemIconPiece()) : InitTreasureIcon(classId, component.GetItemIcon()))).gameObject;
	}

	private ItemIcon InitTreasureIcon(int id, ItemIconTreasurePanel itemIcon)
	{
		IProfessionItemData itemData = Services.Icons.GetItemById(id);
		bool flag = itemData != null;
		itemIcon.HideText();
		itemIcon.SetCenterHint(show: true);
		if (!flag)
		{
			itemIcon.Init(id);
		}
		else
		{
			itemIcon.Init(itemData);
			itemIcon.SetLevel();
		}
		itemIcon.ShowStar().SetRedDot().SetAttachment(ItemIconAttachmentType.NotGotTip, !flag)
			.SetAttachment(ItemIconAttachmentType.Upgrade, show: true)
			.SetClickListener((ItemIcon itemIcon2) =>
			{
				if (Services.CanActivateTreasure(id) == 0)
				{
					Services.ActivateTreasure(id);
				}
				else
				{
					itemIcon2.PopupInfoDialog((GameObject go) =>
					{
						TreasureDetailDialog component = go.GetComponent<TreasureDetailDialog>();
						if ((Object)(object)component != (Object)null)
						{
							component.SetCanOperation(canOperation: true);
							component.SetCanShowReplace(canShow: true);
						}
					});
				}
			});
		itemIcon.UnhasShow(isShow: false);
		((Component)itemIcon).gameObject.SetActive(true);
		return itemIcon;
	}

	private ItemIcon InitTreasurePieceIcon(int id, ItemIconTreasurePiece itemIcon)
	{
		IProfessionItemData itemById = Services.Icons.GetItemById(id);
		if (itemById == null)
		{
			itemIcon.Init(id);
		}
		else
		{
			itemIcon.Init(itemById);
		}
		if (mDisplayPieceMerge)
		{
			itemIcon.SetRedDot().SetAttachment(ItemIconAttachmentType.PieceTip, show: false).SetCenterHintContent(show: true);
		}
		else
		{
			itemIcon.SetCount();
		}
		itemIcon.SetClickListener((ItemIcon icon) =>
		{
			int treasureIdByPieceId = Services.GetTreasureIdByPieceId(id);
			if (Services.CanMergeTreasure(treasureIdByPieceId) == 0)
			{
				Services.MergeTreasure(treasureIdByPieceId);
			}
			else
			{
				icon.PopupInfoDialog((GameObject go) =>
				{
					Services.ShowPieceDialogButtons(go);
				});
			}
		});
		mIconTreasurePieces.Add(itemIcon);
		return itemIcon;
	}

	public override void OnClearItem(Transform trans)
	{
	}
}

}
