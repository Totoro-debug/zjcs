using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;
using UnityEngine;

public class DirectionGuiderDisplayManager : MapTrackingService, IDirectionGuiderDisplayManager
{
	private Dictionary<DirectionGuiderItemType, List<IDirectionGuiderItemProvider>> mProviderDict = new Dictionary<DirectionGuiderItemType, List<IDirectionGuiderItemProvider>>();

	private Dictionary<DirectionGuiderItemType, List<ADirectionGuiderItemUIBase>> mItemUIDict = new Dictionary<DirectionGuiderItemType, List<ADirectionGuiderItemUIBase>>();

	private Dictionary<DirectionGuiderTargetKey, IDirectionGuiderItemProvider> mOccupiedKeyDict = new Dictionary<DirectionGuiderTargetKey, IDirectionGuiderItemProvider>();

	private Dictionary<IDirectionGuiderItemProvider, DirectionGuiderTargetKey> mProviderKeyDict = new Dictionary<IDirectionGuiderItemProvider, DirectionGuiderTargetKey>();

	private IDirectionGuiderWayProvider mWayProvider;

	private Dictionary<string, GameObjectPool<ADirectionGuiderItemUIBase>> mItemUiPoolDict = new Dictionary<string, GameObjectPool<ADirectionGuiderItemUIBase>>();

	private Transform mItemUiPoolRoot;
	public System.Action<ADirectionGuiderItemUIBase> BindItem { get; set; }
	public System.Action<GameObject> PoolRootCreated { get; set; }

	public IDirectionGuiderWayProvider WayProvider => mWayProvider;
	public ITrackingCamera mCameraControlManager { get; set; }
	public GameObject MapRoot { get; set; }
	public DirectionGuiderDisplayConfig Config { get; set; }
	public System.Action<DirectionGuiderDisplayManager> Activated { get; set; }
	public System.Action<DirectionGuiderDisplayManager> Deactivated { get; set; }

	public void LateUpdate()
	{
		RefreshGuider();
	}

	private void RefreshGuider()
	{
		if (mWayProvider == null)
		{
			return;
		}
		foreach (KeyValuePair<DirectionGuiderItemType, List<ADirectionGuiderItemUIBase>> item in mItemUIDict)
		{
			foreach (ADirectionGuiderItemUIBase item2 in item.Value)
			{
				UpdateDirectionGuide(item2);
			}
		}
	}

	private void UpdateDirectionGuide(ADirectionGuiderItemUIBase itemUI)
	{
		IDirectionGuiderItemProvider provider = itemUI.Provider;
		Vector3 position = provider.GetPosition();
		DirectionGuiderDisplayConfig.ConfigData configData = GetConfigData(provider.ItemType);
		if ((Object)(object)itemUI == (Object)null)
		{
			return;
		}
		bool flag = IsInView(provider, position);
		if (flag && !configData.IsShowInMap)
		{
			itemUI.SetContentActive(value: false);
			itemUI.ShowStatus = ADirectionGuiderItemUIBase.UIShowStatus.None;
			return;
		}
		itemUI.SetContentActive(value: true);
		if (flag)
		{
			(Vector3, Vector3) tuple = CalcMapPositionAndAngles(provider, itemUI);
			((Component)itemUI.Button).transform.position = tuple.Item1;
			itemUI.BgIcon.localEulerAngles = tuple.Item2;
			((Component)itemUI).transform.SetParent(mWayProvider.MapSlot);
			itemUI.ShowStatus = ADirectionGuiderItemUIBase.UIShowStatus.Map;
		}
		else
		{
			(Vector3, Vector3) tuple2 = CalcUIPositionAndAngles(provider, itemUI);
			((Component)itemUI.Button).transform.localPosition = tuple2.Item1;
			itemUI.BgIcon.localEulerAngles = tuple2.Item2;
			((Component)itemUI).transform.SetParent(mWayProvider.UISlot);
			itemUI.ShowStatus = ADirectionGuiderItemUIBase.UIShowStatus.UI;
		}
	}

	private bool IsInView(Vector3 worldPos)
	{
		Vector2 val = (Vector2)(mWayProvider.Camera.WorldToViewportPoint(worldPos));
		if (val.x >= 0f && val.x <= 1f && val.y >= 0f && val.y <= 1f)
		{
			return true;
		}
		return false;
	}

	private bool IsInView(IDirectionGuiderItemProvider itemProvider, Vector3 worldPos)
	{
		if (itemProvider is IDirectionGuiderViewportSource directionGuiderViewportSource)
		{
			return directionGuiderViewportSource.IsAnyPointInViewport(mWayProvider.Camera);
		}
		return IsInView(worldPos);
	}

	private (Vector3 localPosition, Vector3 localAngles) CalcUIPositionAndAngles(IDirectionGuiderItemProvider provider, ADirectionGuiderItemUIBase itemUI)
	{
		Camera camera = mWayProvider.Camera;
		Vector3 position = provider.GetPosition();
		Vector2 val = (Vector2)(camera.WorldToViewportPoint(mCameraControlManager.GetViewPos()));
		Vector2 val2 = (Vector2)(camera.WorldToViewportPoint(position));
		float num = (float)(Math.Atan2(val.y - val2.y, val.x - val2.x) * 180.0 / Math.PI);
		Vector3 item = new Vector3(0f, 0f, num + 90f);
		(float width, float height) guiderWidthAndHeight = itemUI.GetGuiderWidthAndHeight();
		float item2 = guiderWidthAndHeight.width;
		float item3 = guiderWidthAndHeight.height;
		(float width, float height) safeAreaWidthAndHeight = mWayProvider.GetSafeAreaWidthAndHeight();
		float item4 = safeAreaWidthAndHeight.width;
		float item5 = safeAreaWidthAndHeight.height;
		Vector2 guiderPosition = DirectionGuiderUtils.GetGuiderPosition(val, val2, num);
		Vector2 val3 = new Vector2(Mathf.Clamp(guiderPosition.x, 0f, 1f), Mathf.Clamp(guiderPosition.y, 0f, 1f));
		float num2 = Mathf.Clamp(val3.x * item4, item2, item4 - item2);
		float num3 = Mathf.Clamp(val3.y * item5, item3, item5 - item3);
		return (localPosition: new Vector3(num2, num3, 0f), localAngles: item);
	}

	private (Vector3 position, Vector3 localAngles) CalcMapPositionAndAngles(IDirectionGuiderItemProvider provider, ADirectionGuiderItemUIBase itemUI)
	{
		Vector3 position = provider.GetPosition();
		return new ValueTuple<Vector3, Vector3>(item2: new Vector3(0f, 0f, 180f), item1: TrackingCanvas.WorldToUIPos(position, mWayProvider.Canvas, mWayProvider.Camera));
	}

	private void BorrowItemUI(IDirectionGuiderItemProvider item)
	{
		if (!mItemUIDict.TryGetValue(item.ItemType, out var value))
		{
			value = new List<ADirectionGuiderItemUIBase>();
			mItemUIDict.Add(item.ItemType, value);
		}
		if (GetConfigData(item.ItemType).IsShowAll || value.Count == 0)
		{
			ADirectionGuiderItemUIBase item2 = item.Borrow();
			value.Add(item2);
		}
	}

	private void ReturnItemUI(IDirectionGuiderItemProvider item)
	{
		item.Return();
		if (!mItemUIDict.TryGetValue(item.ItemType, out var value) || value.Count == 0)
		{
			return;
		}
		for (int i = 0; i < value.Count; i++)
		{
			if (value[i].Provider.Equals(item))
			{
				value.RemoveAt(i);
			}
		}
	}

	private void RefreshItemUI()
	{
		foreach (KeyValuePair<DirectionGuiderItemType, List<IDirectionGuiderItemProvider>> item in mProviderDict)
		{
			foreach (IDirectionGuiderItemProvider item2 in item.Value)
			{
				ReturnItemUI(item2);
			}
			foreach (IDirectionGuiderItemProvider item3 in item.Value)
			{
				BorrowItemUI(item3);
			}
		}
	}

	public void SetWayProvider(IDirectionGuiderWayProvider wayProvider)
	{
		mWayProvider = wayProvider;
		RefreshItemUI();
	}

	public void ClearWayProvider(int instanceId)
	{
		if (mWayProvider != null && mWayProvider.InstanceId == instanceId)
		{
			mWayProvider = null;
		}
	}

	public DirectionGuiderDisplayConfig.ConfigData GetConfigData(DirectionGuiderItemType guiderItemType)
	{
		if ((Object)(object)Config == (Object)null)
		{
			return null;
		}
		return Config.GetConfigData(guiderItemType);
	}

	public ADirectionGuiderItemUIBase GetDirectionGuiderItemUI(DirectionGuiderItemType type)
	{
		if (!mItemUIDict.TryGetValue(type, out var value) || value.Count == 0)
		{
			return null;
		}
		return value[0];
	}

	public void Add(IDirectionGuiderItemProvider item)
	{
		if (!CanAdd(item) || !TryOccupyTargetKey(item))
		{
			return;
		}
		DirectionGuiderDisplayConfig.ConfigData configData = GetConfigData(item.ItemType);
		if (!mProviderDict.TryGetValue(item.ItemType, out var value))
		{
			value = new List<IDirectionGuiderItemProvider>();
			mProviderDict.Add(item.ItemType, value);
		}
		if (value.Count != 0)
		{
			if (configData.ReplaceExist)
			{
				for (int num = value.Count - 1; num >= 0; num--)
				{
					IDirectionGuiderItemProvider item2 = value[num];
					Remove(item2);
				}
			}
			else if (!configData.IsExistMultiple)
			{
				UnityEngine.Debug.LogWarning("Official playable diagnostic");
				return;
			}
		}
		TryReplaceOthers(item);
		value.Add(item);
		if (mWayProvider != null)
		{
			BorrowItemUI(item);
			RefreshGuider();
		}
	}

	private bool CanAdd(IDirectionGuiderItemProvider item)
	{
		DirectionGuiderItemType itemType = item.ItemType;
		foreach (DirectionGuiderItemType item2 in Config.GetDiscardType(itemType))
		{
			if (mProviderDict.TryGetValue(item2, out var value) && (value?.Count ?? 0) > 0)
			{
				return false;
			}
		}
		return true;
	}

	private void TryReplaceOthers(IDirectionGuiderItemProvider item)
	{
		DirectionGuiderItemType itemType = item.ItemType;
		foreach (DirectionGuiderItemType item3 in Config.GetReplaceType(itemType))
		{
			if (mProviderDict.TryGetValue(item3, out var value))
			{
				for (int num = value.Count - 1; num >= 0; num--)
				{
					IDirectionGuiderItemProvider item2 = value[num];
					Remove(item2);
				}
			}
		}
	}

	private bool TryOccupyTargetKey(IDirectionGuiderItemProvider item)
	{
		if (!(item is IDirectionGuiderTargetKeyProvider directionGuiderTargetKeyProvider))
		{
			return true;
		}
		if (mProviderKeyDict.ContainsKey(item))
		{
			return true;
		}
		if (!directionGuiderTargetKeyProvider.TryGetTargetKey(out var key) || !key.IsValid)
		{
			return true;
		}
		if (mOccupiedKeyDict.ContainsKey(key))
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
			return false;
		}
		mOccupiedKeyDict[key] = item;
		mProviderKeyDict[item] = key;
		return true;
	}

	private void ReleaseTargetKey(IDirectionGuiderItemProvider item)
	{
		if (mProviderKeyDict.TryGetValue(item, out var value))
		{
			mProviderKeyDict.Remove(item);
			if (mOccupiedKeyDict.TryGetValue(value, out var value2) && value2 == item)
			{
				mOccupiedKeyDict.Remove(value);
			}
		}
	}

	public void Remove(IDirectionGuiderItemProvider item)
	{
		ReleaseTargetKey(item);
		if (!mProviderDict.TryGetValue(item.ItemType, out var value))
		{
			return;
		}
		value.Remove(item);
		ReturnItemUI(item);
		DirectionGuiderDisplayConfig.ConfigData configData = GetConfigData(item.ItemType);
		if (configData == null || configData.IsShowAll || value.Count == 0)
		{
			return;
		}
		IDirectionGuiderItemProvider nextShow = value[0].GetNextShow(value);
		if (nextShow == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			BorrowItemUI(nextShow);
		}
	}

	public T BorrowItemUI<T>(IDirectionGuiderItemProvider provider, ADirectionGuiderItemUIBase itemUiPrefab) where T : ADirectionGuiderItemUIBase
	{
		if (!mItemUiPoolDict.TryGetValue(itemUiPrefab.ItemKey, out var value))
		{
			value = new GameObjectPool<ADirectionGuiderItemUIBase>(mItemUiPoolRoot, itemUiPrefab);
			mItemUiPoolDict.Add(itemUiPrefab.ItemKey, value);
		}
		ADirectionGuiderItemUIBase aDirectionGuiderItemUIBase = value.Borrow(mWayProvider.UISlot);
		BindItem?.Invoke(aDirectionGuiderItemUIBase);
		aDirectionGuiderItemUIBase.Init(provider);
		return aDirectionGuiderItemUIBase as T;
	}

	public void ReturnItemUI(ADirectionGuiderItemUIBase itemUI)
	{
		if (!mItemUiPoolDict.TryGetValue(itemUI.ItemKey, out var value))
		{
			Object.Destroy((Object)(object)((Component)itemUI).gameObject);
		}
		else
		{
			value.Return(itemUI);
		}
	}

	protected override void Initialize()
	{
		base.Initialize();
		GameObject val = new GameObject("DirectionGuiderItemUIPoolRoot");
		val.transform.SetParent(MapRoot.transform);
		mItemUiPoolRoot = val.transform;
		PoolRootCreated?.Invoke(val);
	}

	protected override void Dispose()
	{
		if ((Object)(object)mItemUiPoolRoot != (Object)null)
		{
			foreach (KeyValuePair<string, GameObjectPool<ADirectionGuiderItemUIBase>> item in mItemUiPoolDict)
			{
				item.Value.Release();
				item.Value.Destory();
			}
			Object.Destroy((Object)(object)((Component)mItemUiPoolRoot).gameObject);
			mItemUiPoolRoot = null;
		}
		mItemUiPoolDict.Clear();
		base.Dispose();
	}

	protected override void OnActivate()
	{
		Activated?.Invoke(this);
	}

	protected override void OnDeactivate()
	{
		mOccupiedKeyDict.Clear();
		mProviderKeyDict.Clear();
		Deactivated?.Invoke(this);
	}
}

}
