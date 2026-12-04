// Complete current original class; see player-icon-status receipt.
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.TeamUI
{
public class PlayerIconStatus : UIBase, ITeamIconStatus
{
	public enum IconStatus
	{
		Normal,
		Die,
		Soul
	}

	public GameObject[] myContents;

	public FriendshipInfo myFriendshipInfo;

	public GameObject myOnlineGo;

	public GameObject myOfflineGo;

	public Slider myHpSlider;

	public SpriteSlider myHpSpriteSlider;

	public WorldMultiLanguageText myLiteStatusText;

	public TeamPlayerIcon myIcon;

	private Coroutine myHpSliderCoro;

	private IDisposable mLiteStatusInfoSubscriptionDisposable;

	private IPlayerIconLiteStatusInfo myInfo;

	public bool myInitFinished { get; set; }

	public IProfessionInfoTarget mTargetData { get; set; }

	public long PlayerId
	{
		get
		{
			if (mTargetData == null || mTargetData.TargetType != ActorTargetType.Player)
			{
				return 0L;
			}
			return mTargetData.TargetId;
		}
	}

    private IPlayerIconStatusServices services;
    public void Configure(IPlayerIconStatusServices value){services=value??throw new ArgumentNullException(nameof(value));}
    bool ITeamIconStatus.InitFinished=>myInitFinished;
    bool ITeamIconStatus.IsVisible=>PopupWindow.IsVisible;


	public void Init(IProfessionInfoTarget targetData)
	{
		InitWrapper(() =>
		{
			mTargetData = targetData;
			if ((Object)(object)myFriendshipInfo != (Object)null)
			{
				myFriendshipInfo.Init(services.GetFriendshipData(mTargetData));
			}
		});
	}

	public void SetFriendInfo(bool show)
	{
		if (!((Object)(object)myFriendshipInfo == (Object)null))
		{
			((Component)myFriendshipInfo).gameObject.SetActive(show);
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		GameObject[] array = myContents;
		for (int i = 0; i < array.Length; i++)
		{
			array[i].SetActive(true);
		}
		if ((Object)(object)myOnlineGo != (Object)null)
		{
			myOnlineGo.SetActive(false);
		}
		if ((Object)(object)myOfflineGo != (Object)null)
		{
			myOfflineGo.SetActive(false);
		}
		if ((Object)(object)myHpSlider != (Object)null)
		{
			myHpSlider.minValue = 0f;
			myHpSlider.maxValue = 1f;
			myHpSlider.value = 0f;
		}
		if ((Object)(object)myHpSpriteSlider != (Object)null)
		{
			myHpSpriteSlider.MinValue = 0f;
			myHpSpriteSlider.MaxValue = 1f;
			myHpSpriteSlider.Value = 0f;
		}
		if ((Object)(object)myLiteStatusText != (Object)null)
		{
			myLiteStatusText.SetKey("");
		}
		UpdateFriendshipStatus();
		if (mTargetData != null && mTargetData.TargetType == ActorTargetType.Player)
		{
			mLiteStatusInfoSubscriptionDisposable = services.Subscribe(mTargetData.TargetId, MyEventManager_OnCharacterLiteStatusUpdate);
		}
	}

	protected override void OnDisableAndInited()
	{
		GameObject[] array = myContents;
		for (int i = 0; i < array.Length; i++)
		{
			array[i].SetActive(false);
		}
		myInitFinished = false;
		UpdateFriendshipStatus();
		mLiteStatusInfoSubscriptionDisposable?.Dispose();
		mLiteStatusInfoSubscriptionDisposable = null;
		base.OnDisableAndInited();
	}

	public void UpdateFriendshipStatus()
	{
		if ((Object)(object)myFriendshipInfo != (Object)null)
		{
			((Component)myFriendshipInfo).gameObject.SetActive(services.IsFriend(PlayerId));
		}
	}

	private void MyEventManager_OnCharacterLiteStatusUpdate(IPlayerIconLiteStatusInfo info)
	{
		if (info.Id != PlayerId)
		{
			return;
		}
		myInfo = info;
		if ((Object)(object)myOnlineGo != (Object)null)
		{
			myOnlineGo.SetActive(myInfo.Online);
		}
		if ((Object)(object)myOfflineGo != (Object)null)
		{
			myOfflineGo.SetActive(!myInfo.Online);
		}
		if ((Object)(object)myHpSlider != (Object)null || (Object)(object)myHpSpriteSlider != (Object)null)
		{
			if (myHpSliderCoro != null)
			{
				((MonoBehaviour)this).StopCoroutine(myHpSliderCoro);
			}
			if (myInfo.IsHpRecovering())
			{
				myHpSliderCoro = ((MonoBehaviour)this).StartCoroutine(UpdateHpSlider());
			}
			else
			{
				SetHpSliderValue(myInfo.HpPercent);
			}
		}
		if ((Object)(object)myIcon != (Object)null)
		{
			myIcon.SetStatus((int)((myInfo.HpPercent <= 0f) ? IconStatus.Die : IconStatus.Normal));
		}
		myInitFinished = true;
	}

	private IEnumerator UpdateHpSlider()
	{
		float hp;
		do
		{
			hp = myInfo.HpPercent;
			SetHpSliderValue(hp);
			yield return 0;
		}
		while (hp < 1f);
		myHpSliderCoro = null;
	}

	private void SetHpSliderValue(float hp)
	{
		if ((Object)(object)myHpSlider != (Object)null)
		{
			myHpSlider.value = hp;
		}
		if ((Object)(object)myHpSpriteSlider != (Object)null)
		{
			myHpSpriteSlider.Value = hp;
		}
	}
}
}
