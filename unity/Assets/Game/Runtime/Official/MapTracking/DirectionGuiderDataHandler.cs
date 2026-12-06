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

public class DirectionGuiderDataHandler : MapTrackingService, IDirectionGuiderDataHandler
{
	private Dictionary<DirectionGuiderDataType, IDirectionGuiderData> mDict = new Dictionary<DirectionGuiderDataType, IDirectionGuiderData>();

	private List<IDirectionGuiderData> mShowGuiderDatas = new List<IDirectionGuiderData>();
	public DirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public int MapClassId { get; set; }
	public Func<DirectionGuiderDataType, IDirectionGuiderData> CreateProvider { get; set; }

	protected override void Initialize() { DoInit(); }

	protected override void Dispose() { DirectionGuiderDataManager.Updated -= OnDirectionGuiderDataUpdate; HideContent(); }

	private void Instance_OnInited()
	{
		DoInit();
	}

	private void DoInit() { DirectionGuiderDataManager.Updated += OnDirectionGuiderDataUpdate; InitDict(); ShowContent(); }

	private void ShowContent()
	{
		mShowGuiderDatas.Clear();
		foreach (KeyValuePair<DirectionGuiderDataType, IDirectionGuiderData> item in mDict)
		{
			if (DirectionGuiderDataManager.TryGetData<MapEntityGuiderData>(item.Key, out var obj) && obj != null)
			{
				if (obj.MapClassId != MapClassId)
				{
					DirectionGuiderDataManager.RemoveData(item.Key);
					continue;
				}
				item.Value.Show(obj);
				mShowGuiderDatas.Add(item.Value);
			}
		}
	}

	private void HideContent()
	{
		foreach (IDirectionGuiderData mShowGuiderData in mShowGuiderDatas)
		{
			mShowGuiderData.Hide();
		}
	}

	private void OnDirectionGuiderDataUpdate(DirectionGuiderDataUpdateInfo updateInfo)
	{
		if (!DirectionGuiderDataManager.TryGetData<MapEntityGuiderData>(updateInfo.DirectionGuiderDataType, out var obj))
		{
			Hide(updateInfo.DirectionGuiderDataType);
		}
		else
		{
			Show(updateInfo.DirectionGuiderDataType, obj);
		}
	}

	private void InitDict()
	{
		mDict.Clear();
		mDict.Add(DirectionGuiderDataType.MapItemGuiderData, CreateProvider(DirectionGuiderDataType.MapItemGuiderData));
		mDict.Add(DirectionGuiderDataType.MapMonsterGuiderData, CreateProvider(DirectionGuiderDataType.MapMonsterGuiderData));
		mDict.Add(DirectionGuiderDataType.MapPosListGuiderData, CreateProvider(DirectionGuiderDataType.MapPosListGuiderData));
		mDict.Add(DirectionGuiderDataType.MapEntityInteractionGuiderData, CreateProvider(DirectionGuiderDataType.MapEntityInteractionGuiderData));
	}

	private void Show(DirectionGuiderDataType dataKey, MapEntityGuiderData data)
	{
		if (data.MapClassId != MapClassId)
		{
			return;
		}
		if (!mDict.TryGetValue(dataKey, out var value))
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			value.Show(data);
			mShowGuiderDatas.Add(value);
		}
	}

	private void Hide(DirectionGuiderDataType dataKey)
	{
		if (!mDict.TryGetValue(dataKey, out var value))
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			value.Hide();
			mShowGuiderDatas.Remove(value);
		}
	}
}

}
