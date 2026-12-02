using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
using Object=UnityEngine.Object;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13GridVisibility;
using Zjcs.Official.World.Map13Entities;
using Zjcs.Official.World.NativeLabelUI.Framework;
public class MiniMapOfflineMark : MiniMapMarkBase
{
	protected IMiniMapMarkDataQueries Queries { get; }

	public int LoEntityId;

	public int EntityClassId;

	public int State;

	private List<Pos2d> mBodyRange;


	public override MiniMapMarkDataType DataType => MiniMapMarkDataType.Offline;

	public override bool EntityActive
	{
		get
		{
			if (EntityExtendInfo == null)
			{
				return false;
			}
			return State == EntityExtendInfo.CompleteState;
		}
	}

	public override List<Pos2d> BodyRange => mBodyRange;

	public EntityMapUIDisplayInfo EntityMapUIDisplayInfo { get; private set; }

	public MiniMapMarkExtendInfo EntityExtendInfo { get; private set; }

	public MiniMapMarkLoEntityInfo EntityWrapInfo { get; private set; }

	public MiniMapOfflineMark(int mapClassId, int loEntId, int entClassId, int state, IMiniMapMarkDataQueries queries, Pos2d? localGridPosition = null)
	{
		Queries = queries;
		//IL_02c2: Unknown result type (might be due to invalid IL or missing references)
		MapClassId = mapClassId;
		LoEntityId = loEntId;
		EntityClassId = entClassId;
		State = state;
		EntityWrapInfo = Queries.GetContainerEntityInfo(MapClassId, LoEntityId);
		if (EntityWrapInfo == null)
		{
			UnityEngine.Debug.LogError(string.Concat(new object[] { "Map not exist this entity, MapClassId:", MapClassId, ", LoEntityId:", LoEntityId, ", MiniMapMarkDataType:", GetType().FullName }));
		}
		string areaTag = Queries.GetAreaTag(MapClassId, EntityWrapInfo.PosInfo.Area);
		MiniMapMarkMapInfo mapInfo = Queries.GetMapInfo(mapClassId);
		string entityTag = Queries.GetEntityTag(mapClassId, LoEntityId);
		EntityMapUIDisplayInfo = Queries.GetEntityMapUIDisplay(EntityClassId, mapInfo.MapGroupId, MapClassId, areaTag, entityTag);
		EntityExtendInfo = Queries.GetEntityExtend(EntityClassId);
		if (EntityExtendInfo == null)
		{
			UnityEngine.Debug.LogError(string.Concat(new object[] { "entity_extend_parameter.csv not exist EntityClassId[", EntityClassId, "], MiniMapMarkDataType:", GetType().FullName }));
		}
		IMiniMapMarkEntity commonPrefab = Queries.GetCommonPrefab(EntityWrapInfo.DefSpawnEntityInfo.ClassId);
		if (commonPrefab == null)
		{
			UnityEngine.Debug.LogError(string.Concat(new object[] { "Map not exist this entity, MapClassId:", MapClassId, ", LoEntityId:", LoEntityId, ", MiniMapMarkDataType:", GetType().FullName }));
		}
		Region = EntityWrapInfo.PosInfo.Region;
		IMiniMapMarkGrid gridTransform = commonPrefab.GridTransform;
		if (gridTransform != null)
		{
			GridPos = localGridPosition ?? EntityWrapInfo.PosInfo.Pos;
			LocalPosition = GetEntityMarkPos(gridTransform, GridPos);
			mBodyRange = gridTransform.GetBodyRange();
			return;
		}
		UnityEngine.Debug.LogError(string.Concat(new object[] { "This entity not exist MyGridTransform but need show in MiniMap, MapClassId:", MapClassId, ", LoEntityId:", LoEntityId, ", EntityClassId:", EntityWrapInfo.DefSpawnEntityInfo.ClassId, ", MiniMapMarkDataType:", GetType().FullName }));
	}

	public override int GetEntityState()
	{
		return State;
	}

	public override string GetMarkNameKey()
	{
		int area = Queries.GridToArea(MapClassId, GridPos);
		string entityTag = Queries.GetEntityTag(MapClassId, LoEntityId);
		return MiniMapMarkDataUtils.GetMapEntityNameKey(Queries, EntityClassId, MapClassId, area, entityTag);
	}

	public override MiniMapMarkTextKeyArg GetMarkDescTextArgKey()
	{
		return MiniMapMarkDataUtils.GetLoEntityDescTextKeyArg(Queries, MapClassId, LoEntityId);
	}

	public override string GetDialogIconPrefabPath()
	{
		if (!string.IsNullOrEmpty(EntityMapUIDisplayInfo?.DialogIconPrefab))
		{
			return EntityMapUIDisplayInfo?.DialogIconPrefab;
		}
		if (!string.IsNullOrEmpty(EntityExtendInfo?.DialogIconPrefab))
		{
			return EntityExtendInfo?.DialogIconPrefab;
		}
		return null;
	}

	public override void InitDialogIconHandler(IMapEntityDialogIconHandler[] handlers)
	{
		if (handlers != null && handlers.Length != 0)
		{
			for (int i = 0; i < handlers.Length; i++)
			{
				handlers[i].Init(new MapEntityDialogIconLiteEntityData
				{
					MapClassId = MapClassId,
					LoEntityId = LoEntityId,
					EntityClassId = EntityClassId,
					State = State
				});
			}
		}
	}

	public override bool InteractPossible()
	{
		return EntityExtendInfo.CompleteState == State;
	}

	public override void OnClick()
	{
	}

	protected Vector3 GetEntityMarkPos(IMiniMapMarkGrid gridTsf, Pos2d pos)
	{
		Vector3 offset = MiniMapMarkDataUtils.GetBodyCenterOffset(gridTsf);
		Vector2 center = gridTsf.Info.RealCenter;
		return Queries.MapGridToPos(MapClassId, pos) + new Vector3(center.x, center.y, 0f) + offset;
	}

	public static MiniMapOfflineMark Create(IServiceProvider serviceProvider, MiniMapMarkType type, int mapClassId, int loEntId, int entClassId, int state,
		Pos2d? localGridPosition = null)
	{
		return type switch
		{
			MiniMapMarkType.Entry => new MiniMapOfflineEntryMark(mapClassId, loEntId, entClassId, state, MiniMapMarkDataUtils.RequiredQueries(serviceProvider), localGridPosition),
			MiniMapMarkType.WayPoint => new MiniMapOfflineWayPointMark(mapClassId, loEntId, entClassId, state, MiniMapMarkDataUtils.RequiredQueries(serviceProvider), localGridPosition),
			_ => new MiniMapOfflineMark(mapClassId, loEntId, entClassId, state, MiniMapMarkDataUtils.RequiredQueries(serviceProvider), localGridPosition),
		};
	}
}

}
