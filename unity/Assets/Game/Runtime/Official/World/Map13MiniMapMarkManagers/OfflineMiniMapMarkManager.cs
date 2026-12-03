using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
using Object=UnityEngine.Object;
using EcEntityIdentifier=Zjcs.Official.StoryPlayables.EcEntityIdentifier;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13EntityEvents;
using Zjcs.Official.World.Map13EntityVisibilityViews;
using Zjcs.Official.World.Map13Entities;
using Zjcs.Official.EntityLifecycle;
public class OfflineMiniMapMarkManager : MonoBehaviour, IMiniMapMark, IMiniMapMarkSpawnSupporter
{
	public Zjcs.Official.World.NativeMap13Labels.GAction<MiniMapMarkUIBase> OnOfflineMapMarkAdded = new Zjcs.Official.World.NativeMap13Labels.GAction<MiniMapMarkUIBase>();

	public MiniMapManagedContext MiniMap;
	private MiniMapManagedContext MarkContext => MiniMap;

	public Transform EntitySlot;

	private Dictionary<Pos2d, MiniMapMarkUIBase> mPosMarkUiDict = new Dictionary<Pos2d, MiniMapMarkUIBase>();
	private readonly List<MiniMapMarkUIBase> loadedMarks = new List<MiniMapMarkUIBase>();
	private MiniMapMarkPoolHandler markPool;
	private int snapshotVersion;

	public IServiceProvider ServiceProvider { get; set; }

	public void Init(int mapClassId, PlayerOfflineMiniMapDataResponse data)
	{
		ReleaseMarks();
		IMiniMapMarkDataQueries entityExtendParameterInfoParser = MarkContext.MarkDataQueries;
		if (data.LiteEntityDataDict == null)
		{
			Debug.LogError("OfflineMiniMapMarkManager.Init 离线数据缺少实体字典, mapClassId:" + mapClassId);
			return;
		}
		markPool ??= new MiniMapMarkPoolHandler(EntitySlot, MarkContext);
		foreach (KeyValuePair<int, PlayerOfflineMiniMapLiteEntityData> item in data.LiteEntityDataDict)
		{
			MiniMapMarkLoEntityInfo containerEntityInfo = MarkContext.MarkDataQueries.GetContainerEntityInfo(mapClassId, item.Key);
			if (containerEntityInfo == null)
			{
				Debug.LogWarning("OfflineMiniMapMarkManager.Init 实体在mapinfowrap中不存在, mapClassId:" + mapClassId + " loEntityId:" + item.Key);
			}
			else
			{
				bool num = data.ActiveRegions != null && data.ActiveRegions.Contains(containerEntityInfo.PosInfo.Region);
				MiniMapMarkExtendInfo entityExtendParameterInfo = entityExtendParameterInfoParser.GetEntityExtend(data.UseLatestLocalEntityStates ? item.Value.EntityClassId : containerEntityInfo.DefSpawnEntityInfo.ClassId);
				if ((!data.UseLatestLocalEntityStates && num) || (item.Value.State != entityExtendParameterInfo.CompleteState && item.Value.State >= 0) || !entityExtendParameterInfo.MiniMapMarkHideInEnd)
				{
					CreateEntityIconObject(mapClassId, item.Key, item.Value.EntityClassId, item.Value.State,
						containerEntityInfo.PosInfo.Area, item.Value.LocalGridPosition);
				}
			}
		}
		// Local public entities already have latest states; skip default recreation.
		if (data.UseLatestLocalEntityStates || data.ActiveRegions == null)
		{
			return;
		}
		foreach (int activeRegion in data.ActiveRegions)
		{
			IEnumerable<MiniMapMarkLoEntityInfo> entityByMapRegion = MarkContext.ManagedQueries.GetEntityByMapRegion(mapClassId, activeRegion);
			if (entityByMapRegion == null)
			{
				continue;
			}
			foreach (MiniMapMarkLoEntityInfo item2 in entityByMapRegion)
			{
				MiniMapMarkExtendInfo entityExtendParameterInfo2 = entityExtendParameterInfoParser.GetEntityExtend(item2.DefSpawnEntityInfo.ClassId);
				if (entityExtendParameterInfo2.MiniMapMarkShowInPublic && entityExtendParameterInfo2.MiniMapMarkShowInOffline)
				{
					CreateEntityIconObject(mapClassId, item2.LoEntityId, item2.DefSpawnEntityInfo.ClassId, entityExtendParameterInfo2.CompleteState, item2.PosInfo.Area);
				}
			}
		}
	}

	private void OnDestroy()
	{
		ReleaseMarks();
		markPool?.Release();
	}

	private void ReleaseMarks()
	{
		snapshotVersion++;
		mPosMarkUiDict.Clear();
		foreach (var mark in loadedMarks)
			if (mark) markPool.Return(mark);
		loadedMarks.Clear();
	}

	void IMiniMapMarkSpawnSupporter.GetAllMarkUI(List<MiniMapMarkUIBase> result)
	{
		if (mPosMarkUiDict.Count <= 0)
		{
			return;
		}
		result.Clear();
		foreach (MiniMapMarkUIBase value in mPosMarkUiDict.Values)
		{
			result.Add(value);
		}
	}

	public bool TryGetMark(Pos2d pos, out MiniMapMarkUIBase data)
	{
		return mPosMarkUiDict.TryGetValue(pos, out data);
	}

	protected void CreateEntityIconObject(int mapClassId, int loEntId, int entClassId, int state, int area, Pos2d? localGridPosition = null)
	{
		MiniMapMarkMapInfo mapInfo = MarkContext.MarkDataQueries.GetMapInfo(mapClassId);
		string entityTag = MarkContext.MarkDataQueries.GetEntityTag(mapClassId, loEntId);
		string markPath = MiniMapManagedRules.GetMapEntityMiniMapMark(MarkContext, entClassId, mapInfo.MapGroupId, mapClassId, area, entityTag);
		if (!string.IsNullOrEmpty(markPath))
		{
			int version = snapshotVersion;
			markPool.BorrowAsync(markPath, EntitySlot, MarkContext.InstantiateMarkAsync, markUI =>
			{
				if (version != snapshotVersion)
				{
					markPool.Return(markUI);
					return;
				}
				MiniMapOfflineMark mark = MiniMapOfflineMark.Create(ServiceProvider, markUI.MarkType, mapClassId, loEntId, entClassId, state, localGridPosition);
				markUI.Init(MiniMap, mark);
				loadedMarks.Add(markUI);
				RegistMark(markUI);
			});
		}
	}

	private void RegistMark(MiniMapMarkUIBase markUI)
	{
		foreach (Pos2d item in markUI.BodyRange)
		{
			mPosMarkUiDict[markUI.GridPos + item] = markUI;
		}
		OnOfflineMapMarkAdded.Invoke(markUI);
	}
}

}
