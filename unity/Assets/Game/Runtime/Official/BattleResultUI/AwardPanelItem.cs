using System;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
using UnityEngine;

namespace Zjcs.Official.BattleResultUI
{
    public interface IBattleAwardIconHost
    {
        ItemAwardIcon InstantiateAward(Transform parent, OfficialBattleAwardEntry data);
        ItemIcon GetIcon(int itemId, Transform parent);
        void RecycleIcon(ItemIcon icon);
    }
    public interface ICurrentBattleAwardIconHost
    {
        HomeAwardIcon InstantiateAward(Transform parent, AwardData data,
            Action<HomeAwardIcon, AwardData> initializeIcon, bool autoTransition, bool isSelf);
    }
public sealed class AwardPanelItem : MonoBehaviour, IOfficialBattleAwardListItem, IGameObjectPoolItem
{
    public Component Component => this;
    private ItemAwardIcon legacyAwardIcon;
    public void Init(IBattleAwardIconHost host, OfficialBattleAwardEntry data)
    {
        if (legacyAwardIcon == null) legacyAwardIcon = host.InstantiateAward(mAnchor, data);
        else legacyAwardIcon.Init(host, data);
    }

	[SerializeField]
	private Transform mAnchor;

	[SerializeField]
	private Animation mShowAnimation;

	private HomeAwardIcon mAwardIcon;

	private bool mIsActive;

	public ICurrentBattleAwardIconHost ItemIconManager { get; set; }

	public void Init(AwardData awardData, Action<HomeAwardIcon, AwardData> initItemIcon, bool isSelf = true)
	{
		if ((Object)(object)mAwardIcon == (Object)null)
		{
			mAwardIcon = ItemIconManager.InstantiateAward(mAnchor, awardData, initItemIcon, autoTransition: true, isSelf);
		}
		else
		{
			mAwardIcon.Init(awardData, initItemIcon, autoTransition: true, isSelf);
		}
	}

	private void OnDisable()
	{
        if (legacyAwardIcon != null) legacyAwardIcon.Clear();
		if ((Object)(object)mAwardIcon != (Object)null)
		{
			mAwardIcon.Clear();
		}
	}

	public void Show()
	{
		if (!mIsActive)
		{
			mIsActive = true;
			((Component)mAnchor).gameObject.SetActive(true);
			mShowAnimation.Play();
		}
	}

	public void Hide()
	{
		mIsActive = false;
		((Component)mAnchor).gameObject.SetActive(false);
	}

	public void OnGameObjectPoolReset()
	{
		mIsActive = false;
	}

	public void OnGameObjectPoolClear()
	{
	}
}
}
