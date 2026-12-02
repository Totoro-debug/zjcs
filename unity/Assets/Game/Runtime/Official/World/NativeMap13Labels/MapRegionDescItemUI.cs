// Migrated official Map13 world-label call path; see source receipt.
namespace Zjcs.Official.World.NativeMap13Labels
{
using Object = UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using System;
using System.Collections.Generic;
using UnityEngine;

public class MapRegionDescItemUI : MonoBehaviour
{
	public IMap13LabelServices Services { get; set; }

	[Header("区域名字")]
	[SerializeField]
	private List<MultiLanguageText> mRegionNameTexts;

	[Header("区域探索度")]
	[SerializeField]
	private List<MultiLanguageText> mProgressTexts;

	[Header("区域等级")]
	[SerializeField]
	public MultiLanguageText mRegionLevelText;

	[Header("区域推荐战力")]
	[SerializeField]
	private MultiLanguageText mRegionCombatRatingText;

	[Header("区域强度表现")]
	[SerializeField]
	private MapRegionStrengthDisplayUI mRegionStrengthDisplayUI;

	[Header("区域名以外显示内容的节点")]
	[SerializeField]
	private GameObject mExtendSlot;

	[Header("区域强调类物件的挂载父节点，不缩放")]
	[SerializeField]
	private Transform mHighlightSlotWithoutScale;

	private int mMapClassId;

	private int mRegion = -1;

	private MapRegionInfo mRegionCfg;

	private bool mIsMember;











	public void Init(int mapClassId, int region)
	{
		mMapClassId = mapClassId;
		mRegion = region;
		mRegionCfg = Services.GetRegion(mMapClassId, mRegion);
		mRegionStrengthDisplayUI.Init(mRegionCfg);
		mIsMember = Services.IsTeamMember;
		Refresh(mRegionCfg);
		RefreshProgressText();
		RefreshExtendShow();

	}

	private void OnEnable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnWorldMapProgressUpdate += MyMap_OnProgressUpdate;
			Services.Player.OnMapStatusUpdate += MainPlayer_OnMapStatusUpdate;
		}
		RefreshProgressText();
	}

	private void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnMapStatusUpdate -= MainPlayer_OnMapStatusUpdate;
			Services.Player.OnWorldMapProgressUpdate -= MyMap_OnProgressUpdate;
		}
	}



	private void MyMap_OnProgressUpdate(int mapClassId, List<int> regionProgresses)
	{
		if (mapClassId == mMapClassId)
		{
			RefreshProgressText();
		}
	}

	private void MainPlayer_OnMapStatusUpdate(int mapClassId, int region, MapRegionStatus preStatus, MapRegionStatus status)
	{
		if (mMapClassId == mapClassId && mRegionCfg != null && mRegionCfg.Region == region)
		{
			RefreshExtendShow();
		}
	}





	private void Refresh(MapRegionInfo regionInfo) =>
		RegionDescriptionText.SetHeader(mRegionNameTexts, "region_" + regionInfo.ClassId + "_" + regionInfo.Region,
			mRegionLevelText, regionInfo.Level, mRegionCombatRatingText, () => CultureNumberArg.Compact(regionInfo.CombatRating));

	private void RefreshExtendShow() =>
		RegionDescriptionText.RefreshDetails(mExtendSlot, mIsMember,
			() => Services.Player.GetMapRegionStatus(mRegionCfg.ClassId, mRegionCfg.Region) == MapRegionStatus.Private);

	private void RefreshProgressText() =>
		RegionDescriptionText.RefreshProgress(mProgressTexts,
			() => Services.Data.CalcWorldMapRegionProgress(mMapClassId, mRegion,
				Services.Player.GetWorldMapRegionProgress(mMapClassId, mRegion)),
			() => Services.Player.RegionIsActived(mMapClassId, mRegion),
			() => Services.Player.OnWorldMapProgressUpdate -= MyMap_OnProgressUpdate);

}

}
