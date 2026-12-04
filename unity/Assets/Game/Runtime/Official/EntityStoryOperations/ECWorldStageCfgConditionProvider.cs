// Original current client body; see current-entity-story-operations source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;
using System;
using System.Collections.Generic;
using UnityEngine;


namespace Zjcs.Official.EntityStoryOperations
{
public class ECWorldStageCfgConditionProvider : IECWorldStageStateCfgBaseProvider
{
	[Serializable]
	public class ConditionStateCfg
	{
		public int MapEntityBehMatchId;

		public WorldStageStateCfg StageStateCfg;
	}

	[Serializable]
	public class ConditionStateCfgs
	{
		public ConditionStateCfg[] Configs;
	}

	private IEntityMapConditionContext mMapRootManagerProxy;

	[SerializeField]
	private List<ConditionStateCfgs> mConditionStateCfgsList;

	public WorldStageStateCfg GetStageStateCfg(IServiceProvider serviceProvider, ECWorldStageStateData worldStageComponet)
	{
		int state = worldStageComponet.State;
		if (worldStageComponet.State < 0)
		{
			return null;
		}
		int count = mConditionStateCfgsList.Count;
		int classId = WorldStageOperationServices.State(worldStageComponet).Entity.ClassId;
		ECViewEntityData entity = WorldStageOperationServices.State(worldStageComponet).Entity;
		if (count > 0 && state < count)
		{
			if (mMapRootManagerProxy == null)
			{
				mMapRootManagerProxy = (IEntityMapConditionContext)serviceProvider.GetService(typeof(IEntityMapConditionContext));
			}
			_ = mMapRootManagerProxy.CurrentMapClassId;
			mMapRootManagerProxy.ResolveLogicEntityId(WorldStageOperationServices.State(worldStageComponet).Entity.Id);
			IEntityBehaviorParser mapEntityBehMatchInfoParser = mMapRootManagerProxy.MapEntityBehMatchInfoParser;
			IEntityConditionParser conditionInfoParser = mMapRootManagerProxy.ConditionInfoParser;
			ConditionStateCfg[] configs = mConditionStateCfgsList[state].Configs;
			foreach (ConditionStateCfg conditionStateCfg in configs)
			{
				if (conditionStateCfg.MapEntityBehMatchId <= 0)
				{
					return conditionStateCfg.StageStateCfg;
				}
				MapEntityBehaviorMatchInfo mapEntityBehMatchInfo = mapEntityBehMatchInfoParser.Get(conditionStateCfg.MapEntityBehMatchId);
				if (mapEntityBehMatchInfo == null)
				{
					UnityEngine.Debug.LogError("Official playable diagnostic");
					continue;
				}
				string entityTag = mMapRootManagerProxy.GetEntityTag(entity);
				if (string.IsNullOrEmpty(entityTag) || !entityTag.Equals(mapEntityBehMatchInfo.Tag))
				{
					continue;
				}
				if (mapEntityBehMatchInfo.ConditionId < 0)
				{
					return conditionStateCfg.StageStateCfg;
				}
				IEntityMapCondition condition = conditionInfoParser.GetCondition(mapEntityBehMatchInfo.ConditionId);
				if (condition == null)
				{
					UnityEngine.Debug.LogError("Official playable diagnostic");
				}
				else if (condition.IsMet(mMapRootManagerProxy.MainPlayer))
				{
					return conditionStateCfg.StageStateCfg;
				}
			}
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return null;
		}
		return null;
	}

	public void Release()
	{
		foreach (ConditionStateCfgs mConditionStateCfgs in mConditionStateCfgsList)
		{
			ConditionStateCfg[] configs = mConditionStateCfgs.Configs;
			for (int i = 0; i < configs.Length; i++)
			{
				configs[i].StageStateCfg.InteractionOperation.InteractionOperation?.Release();
			}
		}
	}
}

}
