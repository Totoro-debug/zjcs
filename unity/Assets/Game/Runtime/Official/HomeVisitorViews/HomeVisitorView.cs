// Selected official visitor view/data; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorMotion;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorViews
{
public abstract class HomeVisitorView : MonoBehaviour, IHomeVisitorMotionView
{
    public IHomeVisitorViewServices Services { get; set; }
    private IDisposable mClickSubscription;
	[Header("基础")]
	[SerializeField]
	private float mMoveSpeed = 1f;

	[SerializeField]
	private string mWalkAnimParam;

	[SerializeField]
	private string mIdleAnimParam;

	[SerializeField]
	private Transform mDirNode;

	[SerializeField]
	private SortingGroup mSortingGroup;

	[SerializeField]
	private int mDefaultSortingOrder;

	[SerializeField]
	private GameObject mGiftGo;

	[SerializeField]
	private SpriteRenderer mGiftIconRenderer;

	[Header("进入/离开")]
	[SerializeField]
	private float mAppearDuration;

	[SerializeField]
	private float mDisappearDuration;

	[SerializeField]
	private AssetGuidProxy<GameObject> mAppearPlayableProxy;

	[SerializeField]
	private AssetGuidProxy<GameObject> mDisappearPlayableProxy;

	private int mIndex;

	private IHomeVisitorAsset<Sprite> mGiftIconAssetHandle;

	private IHomeVisitorData mVisitorData;

	public float MoveSpeed => mMoveSpeed;

	public Vector3 Pos
	{
		get
		{
			return ((Component)this).transform.localPosition;
		}
	}

	public float AppearDuration => mAppearDuration;

	public float DisappearDuration => mDisappearDuration;

	protected abstract Animator Animator { get; }

	public int Index => mIndex;

	public virtual void Init(IHomeVisitorData visitorData)
	{
		mIndex = visitorData.Index;
		mVisitorData = visitorData;
		HideGift();
	}

	public abstract void CallWhenLoadComplete(Action action);

	protected virtual void Start()
	{
		mClickSubscription = Services.SubscribeGameObjectClick(OnGameObjectClick);
	}

	protected virtual void OnDestroy()
	{
		mClickSubscription?.Dispose();
        mClickSubscription = null;
		mGiftIconAssetHandle?.Release(tryUnloadAsset: true);
		mGiftIconAssetHandle = null;
		mVisitorData = null;
	}

	protected abstract bool IsClickThis(GameObject go);

	protected abstract void SetClickable(bool clickable);

	private void OnGameObjectClick(GameObject target)
	{
		if (Services.InMyHome && IsClickThis(target))
		{
			Services.PopupReceiveBlessingCard(mIndex);
		}
	}

	public void SetPos(Vector3 pos)
	{
		((Component)this).transform.localPosition = pos;
	}

	public void LookAt(Vector3 targetPos)
	{
		Vector3 localPosition = ((Component)this).transform.localPosition;
		Vector3 one = Vector3.one;
		if (targetPos.x < localPosition.x)
		{
			one.x *= -1f;
		}
		mDirNode.localScale = one;
	}

	public void SetSortingOrder(int sortingOrder)
	{
		mSortingGroup.sortingOrder = sortingOrder;
	}

	public void ResetSortingOrder()
	{
		SetSortingOrder(mDefaultSortingOrder);
	}

	public void SetAnimTrigger(string trigger)
	{
		if (!string.IsNullOrEmpty(trigger) && (Object)(object)Animator != (Object)null)
		{
			Animator.SetTrigger(trigger);
		}
	}

	public void SetWalkAnim()
	{
		if ((Object)(object)Animator != (Object)null)
		{
			Animator.SetBool(mWalkAnimParam, true);
			Animator.SetBool(mIdleAnimParam, false);
		}
	}

	public void SetIdleAnim()
	{
		if ((Object)(object)Animator != (Object)null)
		{
			Animator.SetBool(mWalkAnimParam, false);
			Animator.SetBool(mIdleAnimParam, true);
		}
	}

	private void SetEmptyAnim()
	{
		Animator.SetBool(mWalkAnimParam, false);
		Animator.SetBool(mIdleAnimParam, false);
	}

	public void PlayAppearEffect()
	{
		PlayAnimWithPlayable(mAppearPlayableProxy);
	}

	public void PlayDisappearEffect()
	{
		PlayAnimWithPlayable(mDisappearPlayableProxy);
		SetClickable(clickable: false);
	}

	private void PlayAnimWithPlayable(AssetGuidProxy<GameObject> proxy)
	{
		SetEmptyAnim();
		if (proxy.IsValid)
		{
			GameObject result = Services.LoadAssetByGuid<GameObject>(proxy.AssetGuid).Result;
			Services.Play(result, ((Component)Animator).gameObject, null);
		}
	}

	private void LoadGiftIcon(Dictionary<int, long> awardDict)
	{


		if (awardDict == null)
		{
			Debug.LogError("awardDict is null");
			return;
		}
		int quality = 0;
		foreach (int key in awardDict.Keys)
		{
			HomeVisitorItemInfo itemInfo = Services.GetItemInfo(key);
			if (itemInfo != null && itemInfo.Quality > quality)
			{
				quality = itemInfo.Quality;
			}
		}
		AssetGuidProxy<Sprite> giftIconAssetProxy = Services.Config.GetGiftIconAssetProxy(quality);
		if (giftIconAssetProxy == null)
		{
			Debug.LogError("GiftIcon config not found quality:" + (quality));
			return;
		}
		mGiftIconAssetHandle?.Release(tryUnloadAsset: true);
		mGiftIconAssetHandle = Services.LoadAssetByGuid<Sprite>(giftIconAssetProxy.AssetGuid);
		if (mGiftIconAssetHandle == null)
		{
			Debug.LogError("Load GiftIcon asset failed");
		}
		else
		{
			mGiftIconRenderer.sprite = mGiftIconAssetHandle.Result;
		}
	}

	protected void HideGift()
	{
		mGiftGo.SetActive(false);
	}

	protected void ShowGift()
	{
		if (mVisitorData != null)
		{
			LoadGiftIcon(mVisitorData.AwardDict);
			mGiftGo.SetActive(Services.InMyHome);
		}
	}
}
}
