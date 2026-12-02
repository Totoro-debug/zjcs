// Selected official Map12 world-label implementation; see source receipt.
namespace Zjcs.Official.World.NativeMap12Labels
{
using Object = UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI;
using System;
using UnityEngine;

[Serializable]
public class MapRegionLimitStatusRefreshHelper
{
	public IMap12LabelServices Services { get; set; }

	[SerializeField]
	private MultiLanguageText mMultiLanguage;

	[SerializeField]
	private ShowRemainTimeInfo mRemainTimeInfoUI;

	[SerializeField]
	private StateSwitcher<MapRegionLimitType> mRegionLimitSwitcher;

	private MapRegionLimitType mRegionLimitType;

	private MapRegionInfo mMapRegionInfo;

	private readonly RegionLimitRefresh<MapRegionLimitType> refresh = new RegionLimitRefresh<MapRegionLimitType>();

	public Action<MapRegionLimitType> OnStatusUpdate { get; set; } = delegate { };

	public void Start(MapRegionInfo regionInfo)
	{
		if (regionInfo != null && regionInfo.ExistLimit())
		{
			mMapRegionInfo = regionInfo;
			RefreshStatus();
		}
	}

	public void Stop() => refresh.Stop();

	private void RefreshStatus()
	{
		refresh.Refresh(mMapRegionInfo.IsLimitedByType(Services.Player.Level), PublishLimit, CreateProvider);
	}

	private void PublishLimit(MapRegionLimitType limit)
	{
		mRegionLimitType = limit;
		OnStatusUpdate.Invoke(mRegionLimitType);
		mRegionLimitSwitcher.SetState(limit);
	}

	private (IDisposable Provider, Action Start) CreateProvider(MapRegionLimitType limit)
	{
		switch (limit)
		{
			case MapRegionLimitType.RegionUnlockTime:
				throw new InvalidOperationException("Map12 original region tables contain no timed limits.");
			case MapRegionLimitType.Level:
				var level = new MapRegionLimitStatusRefreshProviderForLevel { Services = Services };
				return (level, () => level.Init(mMapRegionInfo, mMultiLanguage, RefreshStatus));
			default:
				return default;
		}
	}
}

}
