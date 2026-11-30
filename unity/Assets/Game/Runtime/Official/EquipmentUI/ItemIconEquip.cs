// Complete current official declaration; local player/resource/service boundaries only.
using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.EquipmentUI
{
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class ItemIconEquip : ItemIcon
{
	public GameObject EquipedGo;

	public GameObject LevelLimit;

	public GameObject SubRankLimit;

	public GameObject EquipedIconObj;

	public Image EquipedIconImage;

	public BlessLevelTextViewChanger mBlessViewChanger;

	[Header("装备图标上的宝石情况示意")]
	public GameObject MiniGemsContent;

	public ItemIconMiniGem IteIconMiniGemPrefab;

	private bool mShowUpgradeLevel;

	private bool mShowMiniGems;

	private EquipmentIconInfo mEquipInfo;

	private List<ItemIconMiniGem> mItemIconMiniGems;

	private bool mCanIsShowBetterTip;

	private bool mCanIsShowUpgradeTip;


	public IEquipmentIconServices Services { get; set; }
	private readonly List<IDisposable> resourceHandles = new List<IDisposable>();
	private T Keep<T>(IProfessionAssetOperation<T> handle) where T : UnityEngine.Object { resourceHandles.Add(handle); return handle.Result; }
	private void ReleaseResources() { foreach (var handle in resourceHandles) handle.Dispose(); resourceHandles.Clear(); }

	public override ItemIcon Init(ItemInfo info)
	{
		mEquipInfo = ((IEquipmentIconInfo)info).PartInfo as EquipmentIconInfo;
		if ((Object)(object)EquipedGo != (Object)null)
		{
			EquipedGo.SetActive(false);
		}
		IsCanShowBetterTip(isCanShowBetterTip: false);
		IsCanShowUpgradeTip(isCanShowUpgradeTip: false);
		ShowLocked(show: false);
		SetIsEquipedIconActive(isActive: false);
		return base.Init(info);
	}

	public override ItemIcon Init(PlayerItemDataWrap itemData)
	{
		base.Init(itemData);
		ShowEquiped();
		SetIsEquipedIconActive(isActive: false);
		IsCanShowBetterTip(isCanShowBetterTip: true);
		IsCanShowUpgradeTip(isCanShowUpgradeTip: false);
		if (((IEquipmentIconItem)itemData).PlayerId != Services.Player.Id)
		{
			ShowLocked(show: false);
		}
		else
		{
			EquipLockUI attachment = GetAttachment<EquipLockUI>(ItemIconAttachmentType.LockTip);
			if ((Object)(object)attachment != (Object)null)
			{
				attachment.Init(((IEquipmentIconItem)itemData).ItemIndex);
			}
			ShowLocked(show: true);
		}
		return this;
	}

	public void ShowEuiqedIcon()
	{
		bool flag = Services.Player.IsEquipWorn(((IEquipmentIconItem)myItemData).ItemIndex);
		SetIsEquipedIconActive(flag);
		if (flag)
		{
			int equipPosByItemType = Services.PositionForItemType(((IEquipmentIconInfo)myItemData.Info).ItemType);
			EquipedIconImage.sprite = Keep(Services.LoadSprite(Services.InlaidIconPath(equipPosByItemType)));
		}
	}

	public bool IsEquipWorn()
	{
		return Services.Player.IsEquipWorn(((IEquipmentIconItem)myItemData).ItemIndex);
	}

	public void ShowMiniGemIcon()
	{
		ShowMiniGemIcon(Services.Player.GetGemsByEquipItem(myItemData));
	}

	public void IsCanShowBetterTip(bool isCanShowBetterTip)
	{
		mCanIsShowBetterTip = isCanShowBetterTip;
		SetAttachment(ItemIconAttachmentType.BetterTip, mCanIsShowBetterTip && NeedShowBetter());
	}

	public void IsCanShowUpgradeTip(bool isCanShowUpgradeTip)
	{
		mCanIsShowUpgradeTip = isCanShowUpgradeTip;
		SetAttachment(ItemIconAttachmentType.Upgrade, mCanIsShowUpgradeTip && NeedShowUpgrade());
	}

	protected override void OnEnableAndInited()
	{

		base.OnEnableAndInited();
		if (myItemData != null)
		{
			Services.Player.OnEquipUpgrade += PlayerOnEquipUpgrade;
			if ((Object)(object)MiniGemsContent != (Object)null)
			{
				Services.Player.OnInlayGem += PlayerOnInlayGem;
				Services.Player.OnTakeOffGem += PlayerOnTakeOffGem;
				Services.Player.OnEquipUpdate += PlayerOnEquipUpdate;
			}
		}
	}

	protected override void OnDisableAndInited()
	{
		RemoveListener();
		ReleaseResources();
		base.OnDisableAndInited();
	}

	private void RemoveListener()
	{
		if (Services.Player != null)
		{
			Services.Player.OnEquipUpgrade -= PlayerOnEquipUpgrade;
			if ((Object)(object)MiniGemsContent != (Object)null)
			{
				Services.Player.OnInlayGem -= PlayerOnInlayGem;
				Services.Player.OnTakeOffGem -= PlayerOnTakeOffGem;
				Services.Player.OnEquipUpdate -= PlayerOnEquipUpdate;
			}
		}
	}

	private void PlayerOnEquipUpgrade(int arg1, int arg2)
	{
		if (mShowUpgradeLevel && Services.Player.TryGetEquip(arg1, out var itemData) && myItemData != null && ((IEquipmentIconItem)myItemData).ItemIndex == ((IEquipmentIconItem)itemData).ItemIndex)
		{
			SetUpgradeLevel();
		}
	}

	private void PlayerOnTakeOffGem(int pos, int index, int classId)
	{
		RefreshMiniGemIcon(pos);
	}

	private void PlayerOnInlayGem(int pos, int index, int classId)
	{
		RefreshMiniGemIcon(pos);
	}

	private void RefreshMiniGemIcon(int pos)
	{
		if (mShowMiniGems && pos == mEquipInfo.TypeInfo.EquipPos)
		{
			ShowMiniGemIcon();
		}
	}

	private void PlayerOnEquipUpdate(int pos, ulong fromItemIndex, ulong toItemIndex)
	{
		if (mShowMiniGems && myItemData != null && (((IEquipmentIconItem)myItemData).ItemIndex == fromItemIndex || ((IEquipmentIconItem)myItemData).ItemIndex == toItemIndex))
		{
			ShowMiniGemIcon();
		}
	}

	private ItemIconEquip SetLevelLimitActive(bool isActive)
	{
		if ((Object)(object)LevelLimit != (Object)null)
		{
			LevelLimit.SetActive(isActive);
		}
		return this;
	}

	private ItemIconEquip SetSubRankLimitActive(bool isActive)
	{
		if ((Object)(object)SubRankLimit != (Object)null)
		{
			SubRankLimit.SetActive(isActive);
		}
		return this;
	}

	public ItemIconEquip SetSubRankAndLevelLimit()
	{
		((IEquipmentIconItem)myItemData).ValidateEquipmentParameters();
		if (mEquipInfo.Rank > Services.Player.Rank)
		{
			SetSubRankLimitActive(isActive: true);
			SetLevelLimitActive(isActive: false);
			return this;
		}
		SetLevelLimitActive(isActive: true);
		return this;
	}

	private ItemIconEquip SetIsEquipedIconActive(bool isActive)
	{
		if ((Object)(object)EquipedIconObj != (Object)null)
		{
			EquipedIconObj.SetActive(isActive);
		}
		return this;
	}

	private ItemIconEquip SetUpgradeLevelActive(bool isActive)
	{
		mShowUpgradeLevel = isActive;
		return this;
	}

	private ItemIconEquip SetMiniGemActive(bool isActive)
	{
		mShowMiniGems = isActive;
		if (mItemIconMiniGems == null && mShowMiniGems)
		{
			InitMiniGemsIcon();
		}
		MiniGemsContent.SetActive(isActive);
		return this;
	}

	private void InitMiniGemsIcon()
	{
		mItemIconMiniGems = new List<ItemIconMiniGem>();
		for (int i = 0; i < Services.EquipInlayCountLimit; i++)
		{
			mItemIconMiniGems.Add(Services.InstantiateMiniGem(((Component)IteIconMiniGemPrefab).gameObject, MiniGemsContent.transform));
		}
	}

	public ItemIconEquip SetUpgradeLevel()
	{
		int equipPos = mEquipInfo.TypeInfo.EquipPos;
		int equipUpgradeLevel = Services.Player.GetEquipUpgradeLevel(equipPos, Services.PlanesRank, out var blessLevel);
		return SetUpgradeLevel(equipUpgradeLevel, blessLevel > 0);
	}

	public ItemIconEquip SetUpgradeLevel(int level, bool isBless = false)
	{
		SetUpgradeLevelActive(isActive: true);
		SetTextArg($"+{level}");
		mBlessViewChanger.Refresh(isBless);
		return this;
	}

	public override void Clear()
	{
		SetUpgradeLevelActive(isActive: false);
		ShowLocked(show: false);
		SetSubRankLimitActive(isActive: false);
		SetLevelLimitActive(isActive: false);
		SetIsEquipedIconActive(isActive: false);
		if ((Object)(object)MiniGemsContent != (Object)null)
		{
			SetMiniGemActive(isActive: false);
		}
		RemoveListener();
		base.Clear();
	}

	public ItemIconEquip ShowLocked(bool show)
	{
		SetAttachment(ItemIconAttachmentType.LockTip, show);
		return this;
	}

	private void ShowEquiped()
	{
		if (!((Object)(object)EquipedGo == (Object)null))
		{
			bool active = Services.Player.IsEquipWorn(((IEquipmentIconItem)myItemData).ItemIndex);
			EquipedGo.SetActive(active);
		}
	}

	public void ShowMiniGemIcon(Dictionary<int, int> gemInlayDic, bool isSelf = true)
	{
		if ((Object)(object)MiniGemsContent == (Object)null)
		{
			return;
		}
		SetMiniGemActive(isActive: true);
		for (int i = 0; i < Services.EquipInlayCountLimit && i < mItemIconMiniGems.Count; i++)
		{
			bool flag = gemInlayDic.ContainsKey(i);
			if (isSelf)
			{
				flag = flag && !Services.Player.IsLimitInlayGem(i, mEquipInfo.TypeInfo.EquipPos, mEquipInfo.Rank);
			}
			((Component)mItemIconMiniGems[i]).gameObject.SetActive(flag);
			if (flag)
			{
				if (!gemInlayDic.TryGetValue(i, out var value))
				{
					mItemIconMiniGems[i].Init();
				}
				else
				{
					mItemIconMiniGems[i].Init(value);
				}
			}
		}
	}

	private bool NeedShowBetter()
	{
		if (myItemData == null)
		{
			return false;
		}
		long scoreDiff;
		return Services.Player.IsBetterEquipItem(myItemData, out scoreDiff);
	}

	private bool NeedShowUpgrade()
	{
		if (myItemData == null)
		{
			return false;
		}
		return Services.Player.CanUpgradeEquip(mEquipInfo.TypeInfo.EquipPos);
	}

	public ItemIconEquip SetProfession(int profession)
	{
		bool flag = Services.CanEquip(profession, ((IEquipmentIconInfo)myInfo).ItemType, mEquipInfo.TypeInfo.EquipPos) == 0;
		SetAttachment(ItemIconAttachmentType.ProfessionMismatchTip, !flag);
		return this;
	}
}

}
