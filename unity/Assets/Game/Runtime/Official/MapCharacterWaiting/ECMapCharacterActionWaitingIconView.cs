using System;
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.MapCharacterWaiting
{
using UnityEngine;

[System.Serializable]
public class ECMapCharacterActionWaitingIconView : ECViewBase
{
	public IMapCharacterWaitingScene Scene { get; set; }
	public IMapCharacterWaitingActions Actions { get; set; }

	[SerializeField]
	private Transform mSlot;

	[SerializeField]
	private AssetGuidProxy<GameObject> mWaitingIconPrefabGuidProxy;

	private IMapCharacter mMapCharacter;

	private IProfessionAssetOperation<GameObject> mPrefabHandle;

	private GameObject mInstance;

	private SpriteRenderer mIconSpriteRenderer;

	private Sprite mDefaultSprite;

	private IProfessionAssetOperation<Sprite> mSpriteHandle;

	private int mSpriteActionId;

	private bool mSubscribed;

	public IProfessionImageResourceLoader ResourceLoader { get; set; }

	public IMapCharacterActionWaitingState MapCharacterActionGroupHandle { get; set; }

	protected override void Load()
	{
		base.Load();
		mMapCharacter = GetComponent<IMapCharacter>();
		if (mMapCharacter == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else if (MapCharacterActionGroupHandle == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			MapCharacterActionGroupHandle.OnWaitingStartStateUpdated += RefreshWaitingIcon;
			mSubscribed = true;
			RefreshWaitingIcon();
		}
	}

	protected override void Unload()
	{
		if (mSubscribed)
		{
			MapCharacterActionGroupHandle.OnWaitingStartStateUpdated -= RefreshWaitingIcon;
			mSubscribed = false;
		}
		ClearWaitingIcon();
		mMapCharacter = null;
		base.Unload();
	}

	private void RefreshWaitingIcon()
	{
		long valueOrDefault = (mMapCharacter?.Character?.PlayerId).GetValueOrDefault();
		if (!MapCharacterActionGroupHandle.ShouldShowLeaderWaitingIcon(valueOrDefault))
		{
			ClearWaitingIcon();
			return;
		}
		MapCharacterActionGroupHandle.TryGetLeaderWaitingActionId(valueOrDefault, out var playerActionId);
		ShowWaitingIcon(playerActionId);
	}

	private void ShowWaitingIcon(int playerActionId)
	{
		if (!((Object)(object)mInstance == (Object)null) || CreateWaitingIconInstance())
		{
			ApplyActionSprite(playerActionId);
		}
	}

	private bool CreateWaitingIconInstance()
	{
		if ((Object)(object)mSlot == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return false;
		}
		if (mWaitingIconPrefabGuidProxy == null || !mWaitingIconPrefabGuidProxy.IsValid)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return false;
		}
		mPrefabHandle = ResourceLoader.LoadAssetByGuid<GameObject>(mWaitingIconPrefabGuidProxy.AssetGuid);
		if ((Object)(object)mPrefabHandle.Result == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			ClearWaitingIcon();
			return false;
		}
		mInstance = MapCharacterWaitingInstantiation.Instantiate(Scene, mPrefabHandle.Result, mSlot);
		if ((Object)(object)mInstance == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			ClearWaitingIcon();
			return false;
		}
		MapCharacterActionWaitingIconSprite componentInChildren = mInstance.GetComponentInChildren<MapCharacterActionWaitingIconSprite>(true);
		mIconSpriteRenderer = (((Object)(object)componentInChildren != (Object)null) ? componentInChildren.IconSpriteRenderer : null);
		if ((Object)(object)mIconSpriteRenderer == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return true;
		}
		mDefaultSprite = mIconSpriteRenderer.sprite;
		return true;
	}

	private void ApplyActionSprite(int playerActionId)
	{
		if (playerActionId == mSpriteActionId)
		{
			return;
		}
		mSpriteActionId = playerActionId;
		ReleaseSpriteHandle();
		if ((Object)(object)mIconSpriteRenderer == (Object)null)
		{
			return;
		}
		mIconSpriteRenderer.sprite = mDefaultSprite;
		if (!Actions.TryGetByMapCharActionId(playerActionId, out var info) || string.IsNullOrEmpty(info.SubResourcePath))
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
			return;
		}
		mSpriteHandle = ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + info.SubResourcePath);
		if ((Object)(object)mSpriteHandle.Result == (Object)null)
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
			ReleaseSpriteHandle();
		}
		else
		{
			mIconSpriteRenderer.sprite = mSpriteHandle.Result;
		}
	}

	private void ClearWaitingIcon()
	{
		if ((Object)(object)mInstance != (Object)null)
		{
			Object.Destroy((Object)(object)mInstance);
			mInstance = null;
		}
		if (mPrefabHandle != null)
		{
			mPrefabHandle.Dispose();
			mPrefabHandle = null;
		}
		ReleaseSpriteHandle();
		mIconSpriteRenderer = null;
		mDefaultSprite = null;
		mSpriteActionId = 0;
	}

	private void ReleaseSpriteHandle()
	{
		if (mSpriteHandle != null)
		{
			mSpriteHandle.Dispose();
			mSpriteHandle = null;
		}
	}
}

}
