using Zjcs.Official.WorldUI;
using System;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace Zjcs.Official.DungeonSettlementUI
{
public class DailyDungeonCostMoneyContent : MonoBehaviour
{
	public enum RewardType
	{
		Received,
		RemainCountReceive,
		CountLimit,
		PrivateMap
	}

	public Button ClickBtn;

	public WorldStateSwitcher<RewardType> FreeStateSwitcher;

	[SerializeField]
	private Button mAddCountBtn;

	[SerializeField]
	private WorldMultiLanguageText mRemainCountTipText;

	[SerializeField]
	private WorldStateSwitcher<bool> mAwardTimesSwitcher;

	private bool mIsReceiving;

	private DailyDungeonClaimBattleInfo mInfo;

	private DailyDungeonClaimResultInfo mResultData;


	public IDailyDungeonClaimHost Host { get; set; }

	public bool IsAlreadyGetReward { get; private set; }

	private void Awake()
	{
		//IL_0012: Unknown result type (might be due to invalid IL or missing references)
		//IL_001c: Expected Obj, but got Unknown
		//IL_002e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0038: Expected Obj, but got Unknown
		((UnityEvent)ClickBtn.onClick).AddListener((UnityAction)OnClickBtn);
		((UnityEvent)mAddCountBtn.onClick).AddListener((UnityAction)OnClickAddCountBtn);
	}

	private void OnEnable()
	{
		Host.BenefitsUpdated += OnPlayerBenefitUpdate;
		Host.NewDayEntered += OnEnterNewDay;
		Host.Player.OnUpdateDailyDungeonRemainCount += MainPlayer_OnUpdateDailyDungeonCount;
	}

	private void OnDisable()
	{
		Host.BenefitsUpdated -= OnPlayerBenefitUpdate;
		Host.NewDayEntered -= OnEnterNewDay;
		if (Host.Player != null)
		{
			Host.Player.OnUpdateDailyDungeonRemainCount -= MainPlayer_OnUpdateDailyDungeonCount;
		}
		mIsReceiving = false;
	}

	private void OnPlayerBenefitUpdate(object data)
	{
		if (data == null)
		{
			UnityEngine.Debug.LogError("Official dungeon claim diagnostic");
		}
		else if (mResultData != null)
		{
			Refresh();
		}
	}

	private void OnEnterNewDay(object _)
	{
		if (mResultData != null)
		{
			Refresh();
		}
	}

	private void MainPlayer_OnUpdateDailyDungeonCount(int count)
	{
		Refresh();
		if (count > 0)
		{
			TryReceiveReward();
		}
	}

	public void Init(DailyDungeonClaimBattleInfo info, DailyDungeonClaimResultInfo resultData)
	{
		mInfo = info;
		mResultData = resultData;
		mIsReceiving = false;
		Refresh();
	}

	private void OnClickBtn()
	{
		if (!CanReceiveReward())
		{
			return;
		}
		if (IsPrivateMap())
		{
			Host.ClaimPrivate(() =>
			{
				IsAlreadyGetReward = true;
				Refresh();
			});
		}
		else if (!TryReceiveReward())
		{
			Host.PopupBuyCountDialog();
		}
	}

	private void OnClickAddCountBtn()
	{
		Host.PopupBuyCountDialog();
	}

	private bool TryReceiveReward()
	{
		int dailyDungeonRemainCount = Host.Player.GetDailyDungeonRemainCount();
		if (dailyDungeonRemainCount <= 0)
		{
			return false;
		}
		int maxAwardTimes = GetMaxAwardTimes();
		DailyDungeonClaimTextArgs textArg = new DailyDungeonClaimTextArgs("ui_daily_dungeon_get_reward_confirm_dialog_remain_count_tip", maxAwardTimes, dailyDungeonRemainCount);
		DateTime dateTime = Host.Now;
		if (!Host.IsSameDay(mResultData.CreateTime, dateTime))
		{
			textArg = new DailyDungeonClaimTextArgs("ui_daily_dungeon_get_reward_confirm_dialog_cost_current_count_tip", maxAwardTimes, dailyDungeonRemainCount);
		}
		PopupConfirmDialog(textArg);
		return true;
	}

	private void TrySetBuyCountHint(IDailyDungeonClaimConfirmDialog dialog)
	{
		IDailyDungeonClaimPlayer mainPlayer = Host.Player;
		int todayDailyDungeonMaxTimes = mainPlayer.GetTodayDailyDungeonMaxTimes();
		int dailyDungeonRemainBuyCount = mainPlayer.GetDailyDungeonRemainBuyCount();
		int dailyDungeonRemainCount = mainPlayer.GetDailyDungeonRemainCount();
		if (todayDailyDungeonMaxTimes > dailyDungeonRemainCount && dailyDungeonRemainBuyCount > 0)
		{
			dialog.SetHintTextKey(new DailyDungeonClaimTextArgs("ui_daily_dungeon_get_reward_confirm_dialog_buy_count_tip", Math.Min(todayDailyDungeonMaxTimes, dailyDungeonRemainBuyCount + dailyDungeonRemainCount)));
		}
	}

	private void PopupConfirmDialog(DailyDungeonClaimTextArgs textArg)
	{
		Host.PopupConfirmDialog((IDailyDungeonClaimConfirmDialog go) =>
		{
			go.Init(textArg, () =>
			{
				if (!mIsReceiving)
				{
					mIsReceiving = true;
					int maxAwardTimes = GetMaxAwardTimes();
					Host.Claim(maxAwardTimes, (int err) =>
					{
						mIsReceiving = false;
						if (err == 0)
						{
							IsAlreadyGetReward = true;
							Refresh();
						}
					});
				}
			});
			TrySetBuyCountHint(go);
		});
	}

	private bool CanReceiveReward()
	{
		if (IsAlreadyGetReward)
		{
			Host.SystemMessage("ui_daily_dungeon_end_panel_got_reward_tip");
			return false;
		}
		if (!Host.Player.IsResultEnded)
		{
			UnityEngine.Debug.LogError("Official dungeon claim diagnostic");
			return false;
		}
		if (IsPrivateMap())
		{
			return true;
		}
		if (Host.Player.DailyDungeonCanReceiveReward(mInfo.DungeonBattleId))
		{
			return true;
		}
		Host.SystemMessage("ui_daily_dungeon_end_panel_get_reward_count_limit_tip");
		return false;
	}

	private void Refresh()
	{
		mAwardTimesSwitcher.SetState(state: false);
		if (IsAlreadyGetReward)
		{
			FreeStateSwitcher.SetState(RewardType.Received);
			return;
		}
		if (IsPrivateMap())
		{
			FreeStateSwitcher.SetState(RewardType.PrivateMap);
			return;
		}
		IDailyDungeonClaimPlayer mainPlayer = Host.Player;
		int dailyDungeonRemainCount = mainPlayer.GetDailyDungeonRemainCount();
		int dailyDungeonRemainBuyCount = mainPlayer.GetDailyDungeonRemainBuyCount();
		if (dailyDungeonRemainCount > 0 || dailyDungeonRemainBuyCount > 0)
		{
			int dailyDungeonDailyFreeCount = Host.DailyFreeCount;
			mRemainCountTipText.Format(dailyDungeonRemainCount, dailyDungeonDailyFreeCount);
			FreeStateSwitcher.SetState(RewardType.RemainCountReceive);
			mAwardTimesSwitcher.SetState(GetMaxAwardTimes() > 1);
		}
		else
		{
			FreeStateSwitcher.SetState(RewardType.CountLimit);
		}
	}

	private bool IsPrivateMap()
	{
		return mResultData.Difficulty == DailyDungeonDifficulty.PrivateMap;
	}

	private int GetMaxAwardTimes()
	{
		IDailyDungeonClaimPlayer mainPlayer = Host.Player;
		int todayDailyDungeonMaxTimes = mainPlayer.GetTodayDailyDungeonMaxTimes();
		int dailyDungeonRemainCount = mainPlayer.GetDailyDungeonRemainCount();
		return Math.Min(todayDailyDungeonMaxTimes, dailyDungeonRemainCount);
	}
}
}
