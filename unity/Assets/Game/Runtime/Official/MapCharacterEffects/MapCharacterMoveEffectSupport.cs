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
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
[RequireComponent(typeof(IMyMapController))]
[DisallowMultipleComponent]
public class MapCharacterMoveEffectSupport : MonoBehaviour, IMoveEffectSupport, IMyEntityStartPostEventReceiver, IMyEntityRemovePreEventReceiver
{
	[SerializeReference]
	private IMoveEffectProvider[] mMoveEffectProviders;

	private MyPlayable mMyRunPlayable;

	private IMyMapController mMyMapCharacter;

	private IReadOnlyDictionary<MyMapCharacterStatusType, IMoveEffectProvider> mMoveEffectProviderMap;

	private MapMoveType mLastMoveType;

	private MyEntity mMyEntity;

	private IClientVisibilitySupporter mSubscribedSupporter;

	public IMyPlayableManager MyPlayableManager { get; set; }

	private void Awake()
	{
		mMyEntity = ((Component)this).GetComponent<MyEntity>();
		mMyMapCharacter = mMyEntity.GetECView<ECMapCharacterBaseView>();
		BuildProviderMap();
	}

	private void OnEnable()
	{
		if (!((Object)(object)mMyEntity == (Object)null))
		{
			mMyEntity.StartPostEvent += (IMyEntityStartPostEventReceiver)this;
			mMyEntity.RemovePreEvent += (IMyEntityRemovePreEventReceiver)this;
			SubscribeVisibility(mMyEntity.ClientVisibilitySupporter);
		}
	}

	private void OnDisable()
	{
		UnsubscribeVisibility();
		if (!((Object)(object)mMyEntity == (Object)null))
		{
			mMyEntity.StartPostEvent -= (IMyEntityStartPostEventReceiver)this;
			mMyEntity.RemovePreEvent -= (IMyEntityRemovePreEventReceiver)this;
		}
	}

	void IMyEntityStartPostEventReceiver.MyEntity_OnStartPost(MyEntity entity)
	{
		SubscribeVisibility(mMyEntity.ClientVisibilitySupporter);
	}

	void IMyEntityRemovePreEventReceiver.MyEntity_RemovePre(MyEntity entity)
	{
		UnsubscribeVisibility();
	}

	private void SubscribeVisibility(IClientVisibilitySupporter supporter)
	{
		if (supporter != null && mSubscribedSupporter != supporter)
		{
			UnsubscribeVisibility();
			mSubscribedSupporter = supporter;
			supporter.OnVisibleUpdate += OnHostVisibleUpdate;
		}
	}

	private void UnsubscribeVisibility()
	{
		if (mSubscribedSupporter != null)
		{
			mSubscribedSupporter.OnVisibleUpdate -= OnHostVisibleUpdate;
			mSubscribedSupporter = null;
		}
	}

	private void OnHostVisibleUpdate()
	{
		if (mSubscribedSupporter != null && mSubscribedSupporter.IsVisible)
		{
			ResetEffect();
		}
	}

	private void BuildProviderMap()
	{
		Dictionary<MyMapCharacterStatusType, IMoveEffectProvider> dictionary = new Dictionary<MyMapCharacterStatusType, IMoveEffectProvider>();
		if (mMoveEffectProviders != null)
		{
			IMoveEffectProvider[] array = mMoveEffectProviders;
			foreach (IMoveEffectProvider moveEffectProvider in array)
			{
				if (moveEffectProvider != null)
				{
					dictionary[moveEffectProvider.StatusType] = moveEffectProvider;
				}
			}
		}
		mMoveEffectProviderMap = dictionary;
	}

	public void PlayEffect(MapMoveType moveType)
	{
		mLastMoveType = moveType;
		StopEffect();
		mMyRunPlayable = MyPlayableManager.Play(GetMoveEffect(moveType), ((Component)this).gameObject, ((Component)this).gameObject);
	}

	public void ResetEffect()
	{
		if (!((Object)(object)mMyRunPlayable == (Object)null))
		{
			PlayEffect(mLastMoveType);
		}
	}

	public void StopEffect()
	{
		if ((Object)(object)mMyRunPlayable != (Object)null)
		{
			mMyRunPlayable.Stop();
		}
		mMyRunPlayable = null;
	}

	private GameObject GetMoveEffect(MapMoveType moveType)
	{
		MyMapCharacterStatusType statusType = mMyMapCharacter.GetStatusType();
		return GetMoveEffectSub(statusType, moveType);
	}

	private GameObject GetMoveEffectSub(MyMapCharacterStatusType statusType, MapMoveType moveType)
	{
		if (mMoveEffectProviderMap == null || !mMoveEffectProviderMap.TryGetValue(statusType, out var value) || value == null)
		{
			return null;
		}
		return value.GetEffect(moveType);
	}
}
}
