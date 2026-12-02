// Migrated official Map13 world-label call path; see source receipt.
namespace Zjcs.Official.World.NativeMap13Labels
{
using Object = UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using System;
using UnityEngine;

[Serializable]
public class MapRegionDescHelper
{
	public IMap13LabelServices Services { get; set; }

	public enum MapRegionDescType
	{
		None,
		Public,
		PrivateNoLimit,
		PrivateLimitIsMet,
		PrivateLimitNotMet
	}

	[SerializeField]
	private StateSwitcher<MapRegionDescType> mRegionStrengthDisplaySwitcher;

	[SerializeField]
	private MapRegionLimitStatusRefreshHelper mLimitStatusRefreshHelper;

	private readonly RegionDescription description = new RegionDescription();

	public void Init(MapRegionInfo region)
	{
		mLimitStatusRefreshHelper.Services = Services;
		var player = Services.Player;
		description.Start(region.ClassId, region.Region,
			() => player.RegionIsActived(region.ClassId, region.Region), region.ExistLimit,
			() => region.IsLimited(player.Level), state => mRegionStrengthDisplaySwitcher.SetState((MapRegionDescType)state),
			() => mLimitStatusRefreshHelper.Start(region), mLimitStatusRefreshHelper.Stop,
			() =>
			{
				player.OnMapStatusUpdate += OnMapStatusUpdate;
				player.OnPlanesRankUnlock += OnPlanesRankUnlock;
			},
			() =>
			{
				player.OnMapStatusUpdate -= OnMapStatusUpdate;
				player.OnPlanesRankUnlock -= OnPlanesRankUnlock;
			},
			() => mLimitStatusRefreshHelper.OnStatusUpdate += OnStatusUpdate, UnsubscribeLimit);
	}

	public void Release() => description.Release();

	private void UnsubscribeLimit() => mLimitStatusRefreshHelper.OnStatusUpdate -= OnStatusUpdate;
	private void OnStatusUpdate(MapRegionLimitType limit) => description.OnLimitChanged(UnsubscribeLimit);
	private void OnPlanesRankUnlock(Rank rank) => description.Refresh();
	private void OnMapStatusUpdate(int mapId, int region, MapRegionStatus previous, MapRegionStatus current) =>
		description.OnMapStatusChanged(mapId, region);
}

}
