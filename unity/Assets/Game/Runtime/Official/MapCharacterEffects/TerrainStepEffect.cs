// Complete selected original client source; see current map-character-effects receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.World.NativeTerrain.Common;
using IMyEntityStartPostEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartPostEventReceiver;
using IMyEntityRemovePreEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemovePreEventReceiver;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
public class TerrainStepEffect : MonoBehaviour
{
	[SerializeField]
	private MonoDictionary<GroundType, int> mEffectKeys;

	[SerializeField]
	private int mSlideEffectKey = -1;

	[SerializeField]
	private bool mAutoTransform;

	private MovementSensor mMovingSensor;

	private MyPlayable mRunningLoopPlayable;

	private MyEntity mMyEntity;

	private ITerrainStepEffectOverride mEffectKeysOverride;

	public IProfessionImageResourceLoader ResourceLoader { get; set; }

	public TerrainStepEffectConfig Config { get; set; }

	public IMyPlayableManager MyPlayableManager { get; set; }

	public IMapMovementContainer MyContainerHandler { get; set; }

	public IMapCharacterSlideArea MapEntityLockForSlideAreaHandler { get; set; }

	public void SetEffectKeysOverride(ITerrainStepEffectOverride effectKeysOverride)
	{
		mEffectKeysOverride = effectKeysOverride;
		TryReplayEffect();
	}

	public void ClearEffectKeysOverride(ITerrainStepEffectOverride effectKeysOverride)
	{
		if (mEffectKeysOverride == effectKeysOverride)
		{
			mEffectKeysOverride = null;
			TryReplayEffect();
		}
	}

	private void Update()
	{
		if (mMovingSensor == null)
		{
			if (mAutoTransform)
			{
				mMovingSensor = new MovementSensor(((Component)this).transform, MyContainerHandler, mAutoTransform);
			}
			else
			{
				if ((Object)(object)(mMyEntity = ((Component)((Component)this).transform).GetComponentInParent<MyEntity>()) == (Object)null)
				{
					return;
				}
				mMovingSensor = new MovementSensor(((Component)mMyEntity).transform, MyContainerHandler, mAutoTransform);
			}
			mMovingSensor.BindStartMoving(OnStartMoving);
			mMovingSensor.BindStopMoving(OnStopMoving);
			mMovingSensor.BindStandingGroundChanged(OnStandingGroundChanged);
			mMovingSensor.BindMovingDirectionChanged(OnMovingDirectionChanged);
		}
		mMovingSensor.Update();
	}

	private void OnDisable()
	{
		StopEffect();
	}

	private void OnStandingGroundChanged(GroundType groundType)
	{
		PlayEffect(groundType, mMovingSensor.MovingDirection);
	}

	private void OnMovingDirectionChanged(Vector2 direction)
	{
		PlayEffect(mMovingSensor.StandingGroundType, direction);
	}

	private void OnStartMoving()
	{
		PlayEffect(mMovingSensor.StandingGroundType, mMovingSensor.MovingDirection);
	}

	private void OnStopMoving()
	{
		StopEffect();
	}

	private void PlayEffect(GroundType groundType, Vector2 dir)
	{
		StopEffect();
		if (mMovingSensor.IsMoving && MyContainerHandler.GridGround != null)
		{
			GameObject effect = GetEffect(groundType, dir);
			if (!((Object)(object)effect == (Object)null))
			{
				GameObject val = (mAutoTransform ? ((Component)((Component)this).transform).gameObject : ((Component)mMyEntity).gameObject);
				mRunningLoopPlayable = MyPlayableManager.Play(effect, val, val);
			}
		}
	}

	private GameObject GetEffect(GroundType groundType, Vector2 dir)
	{
		TerrainStepEffectConfig value = Config;
		if ((Object)(object)value == (Object)null)
		{
			return null;
		}
		if (mSlideEffectKey >= 0 && MyContainerHandler.GridGround != null && MapEntityLockForSlideAreaHandler.HaveLock)
		{
			Vector2 val = (Vector2)((Component)this).transform.localPosition;
			Pos2d pos = MyContainerHandler.GridGround.PosToGrid((Vector3)val);
			if (MapEntityLockForSlideAreaHandler.IsSlideArea(pos))
			{
				return value.GetEffect(ResourceLoader, mSlideEffectKey, dir);
			}
		}
		MonoDictionary<GroundType, int> monoDictionary = ((mEffectKeysOverride != null) ? mEffectKeysOverride.EffectKeys : mEffectKeys);
		if (monoDictionary == null)
		{
			return null;
		}
		if (!monoDictionary.TryGetValue(groundType, out var value2) && !monoDictionary.TryGetValue(GroundType.IgnoreKey, out value2))
		{
			return null;
		}
		return value.GetEffect(ResourceLoader, value2, dir);
	}

	private void TryReplayEffect()
	{
		if (mMovingSensor != null && mMovingSensor.IsMoving)
		{
			PlayEffect(mMovingSensor.StandingGroundType, mMovingSensor.MovingDirection);
		}
	}

	private void StopEffect()
	{
		if (!((Object)(object)mRunningLoopPlayable == (Object)null))
		{
			mRunningLoopPlayable.Stop();
			mRunningLoopPlayable = null;
		}
	}
}
}
