// Current original implementation; shared state and formula calls use explicit bindings.
using Object = UnityEngine.Object;
using System;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Official.World;
using WorldStageComponent = Zjcs.Official.EntityWorldStages.ECWorldStageStateData;
using StageBehStageComponent = Zjcs.Official.EntityStageMonsterViews.StageBehStageComponentData;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.EntityStageMonsterViews
{
[Serializable]
public class ECStageBehStageView : ECStageBehaviourBaseView
{
	[SerializeField]
	private MapMonsterLoader mMonsterLoader;

	[SerializeField]
	private AwardDialogType mAwardDialogType;

	[SerializeField]
	private float mShowDelayTime;

	private WorldStageComponent mWorldStage;

	private StageBehStageComponent mStageBehStage;

	protected override int mOrder => 1;

	public override float DelayTime => mShowDelayTime;

	public override AwardDialogType AwardDialogType => mAwardDialogType;

	protected override void Load()
	{
		base.Load();
		mWorldStage = GetComponent<WorldStageComponent>();
		mStageBehStage = GetComponent<StageBehStageComponent>();
		Init();
		if (((Object)(object)mMonsterLoader != (Object)null))
		{
			int monsterId = GetMonsterId();
			if (monsterId != 0)
			{
				mMonsterLoader.Load(monsterId);
			}
		}
	}

	public override int GetCurrentStageId()
	{
		int stateComponentIndex = mWorldStage.GetStateComponentIndex(StageComponentType.BehStage);
		if (stateComponentIndex < 0)
		{
			return -1;
		}
		return mStageBehStage.GetStageId(stateComponentIndex);
	}

	public override object GetMonsterList()
	{
		return mStageBehStage.GetMonsterList();
	}

	public override int GetMonsterId()
	{
		return ((IStageMonsterViewQueries)StageQueries).GetMainMonster(GetMonsterList());
	}

	protected override void Unload()
	{
		if (((Object)(object)mMonsterLoader != (Object)null))
		{
			mMonsterLoader.Release();
		}
		base.Unload();
	}
}

}
