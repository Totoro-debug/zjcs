// Original current source story movement body; see current-island-story-movement source receipt.
using System;
using System.Collections.Generic;
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.World.NativeTerrain.Common;
using UnityEngine;

namespace Zjcs.Official.StoryEntityMovement
{
[Serializable]
public class MapEntityMoveBehaviour
{
	[Tooltip("优先使用持续时间。若持续时间小于0，则使用固定速度。")]
	public float Duration = -1f;
	[Tooltip("小于0，使用固定时间。等于0，使用地图普通移动速度")]
	public float Speed = 4f;

	public float WorldMoveTime { private get; set; }

	private MyEntity mMover;

	private MoveAgent mMoveAgent;

	private Action mMoveEnded;

	private bool CanMove(List<Pos2d> path)
	{
		if (path == null || path.Count == 0)
		{
			Debug.LogError("[Story] MapEntityMoveBehaviour. Path not configured.");
			return false;
		}
		if (Duration < 0f && Speed < 0f)
		{
			Debug.LogError("[Story] MapEntityMoveBehaviour. Both duration and speed are less than 0.");
			return false;
		}
		return true;
	}

	public bool TryMove(MyEntity entity, IMapMovementGround gridGround, List<Pos2d> path, Action moveEnded)
	{
		if ((Object)(object)entity == (Object)null || path == null)
		{
			return false;
		}
		if (!CanMove(path))
		{
			return false;
		}
		mMover = entity;
		mMoveAgent = ((Component)mMover).GetComponent<MoveAgent>();
		mMoveEnded = moveEnded;
		if ((Object)(object)mMoveAgent == (Object)null)
		{
			Debug.LogError("[Story] NPCMoveBehaviour. MoveAgent of entity is not exit.");
			return false;
		}
		float logicSpeed = CalcMoveSpeed(mMover, path, gridGround);
		mMoveAgent.OnStopMove += new Action<GameObject>(OnMoveStop);
		mMoveAgent.Move(path, logicSpeed, 0L);
		return true;
	}

	public void Stop(Pos2d stopPos)
	{
		if ((Object)(object)mMoveAgent != (Object)null)
		{
			mMoveAgent.StopByGrid(forceStop: true, stopPos);
		}
	}

	public void Clear()
	{
		if ((Object)(object)mMoveAgent != (Object)null)
		{
			mMoveAgent.OnStopMove -= new Action<GameObject>(OnMoveStop);
			mMoveAgent = null;
		}
		mMover = null;
		mMoveEnded = null;
	}

	public void Instant(MyEntity entity, List<Pos2d> path)
	{
		//IL_008b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0090: Unknown result type (might be due to invalid IL or missing references)
		//IL_009c: Unknown result type (might be due to invalid IL or missing references)
		if ((Object)(object)entity == (Object)null || path == null)
		{
			return;
		}
		Clear();
		if (!CanMove(path))
		{
			return;
		}
		mMover = entity;
		mMoveAgent = ((Component)mMover).GetComponent<MoveAgent>();
		if ((Object)(object)mMoveAgent == (Object)null)
		{
			Debug.LogError("[Story] NPCMoveBehaviour. MoveAgent of entity is not exit.");
		}
		else
		{
			Vector3 position = mMover.myGridTransform.GridToPosition(path[path.Count - 1]);
			mMover.myTransform.Position = position;
		}
	}

	private void OnMoveStop(GameObject mover)
	{
		mMoveEnded?.Invoke();
	}

	private float CalcMoveSpeed(MyEntity entity, List<Pos2d> path, IMapMovementGround gridGround)
	{
		//IL_0027: Unknown result type (might be due to invalid IL or missing references)
		if (Duration == 0f)
		{
			return 10000f;
		}
		if (Duration > 0f)
		{
			Pos2d startPos = gridGround.PosToGrid(entity.myTransform.Position);
			return CalcPathLength(startPos, path) / Duration;
		}
		if (Speed == 0f)
		{
			return 1f / WorldMoveTime;
		}
		if (Speed > 0f)
		{
			return Speed;
		}
		return 10000f;
	}

	private float CalcPathLength(Pos2d startPos, List<Pos2d> path)
	{
		if (path == null || path.Count == 0)
		{
			return 0f;
		}
		float num = 0f;
		Pos2d lp = startPos;
		foreach (Pos2d item in path)
		{
			num += Pos2d.RealDistance(lp, item) * 1f;
			lp = item;
		}
		return num;
	}
}

}
