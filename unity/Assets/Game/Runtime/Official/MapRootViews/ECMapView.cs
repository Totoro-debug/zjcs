// Migrated complete selected official class; consumed state/services use explicit host boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using IMyEntityStartEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartEventReceiver;
using IMyEntityRemoveEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemoveEventReceiver;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityContainers;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.MapRootVisibility;
using Zjcs.Official.MapRootFog;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using System.Collections.Generic;
using UnityEngine;


namespace Zjcs.Official.MapRootViews
{
public class ECMapView : ECViewBase, IMyContainerAddEntityEventReceiver, IMyContainerRemoveEntityEventReceiver
{
	public readonly struct MapInputHookBroker : IDisposable
	{
		private readonly Dictionary<EcEntityIdentifier, IDisposable> mHookDict;

		private readonly Action mUpdataAction;

		private readonly EcEntityIdentifier mEntId;

		public MapInputHookBroker(Dictionary<EcEntityIdentifier, IDisposable> hookDict, Action updataAction, EcEntityIdentifier entId)
		{
			mHookDict = hookDict;
			mUpdataAction = updataAction;
			mEntId = entId;
			mHookDict.Add(mEntId, this);
			mUpdataAction();
		}

		void IDisposable.Dispose()
		{
			mHookDict.Remove(mEntId);
			mUpdataAction();
		}
	}

	[SerializeField]
	private MapInput mMapInput;

	private Dictionary<EcEntityIdentifier, object> mCharacterDict = new Dictionary<EcEntityIdentifier, object>();

	private Dictionary<EcEntityIdentifier, IDisposable> mHookMapInputDict = new Dictionary<EcEntityIdentifier, IDisposable>();

	private Action mUpdateMapInputHookStateAction;

	public IMapRootViewContext MapRootManagerProxy { get; set; }

	public IReadOnlyDictionary<EcEntityIdentifier, object> CharacterDict => mCharacterDict;

	protected override void Load()
	{
		base.Load();
		MyContainer myContainer = MapRootManagerProxy.MyContainer;
		myContainer.EntityAddEvent += (IMyContainerAddEntityEventReceiver)this;
		foreach (MyEntity myEntity in myContainer.MyEntityList)
		{
			((IMyContainerAddEntityEventReceiver)this).MyContainer_OnEntityAdd(myEntity);
		}
		myContainer.EntityRemoveEvent += (IMyContainerRemoveEntityEventReceiver)this;
	}

	protected override void Unload()
	{
		MyContainer myContainer = MapRootManagerProxy.MyContainer;
		if ((Object)(object)myContainer != (Object)null)
		{
			myContainer.EntityAddEvent -= (IMyContainerAddEntityEventReceiver)this;
			myContainer.EntityRemoveEvent -= (IMyContainerRemoveEntityEventReceiver)this;
		}
		mCharacterDict.Clear();
		mHookMapInputDict.Clear();
		UpdateMapInputState();
		base.Unload();
	}

	public IDisposable SubscribeHookMapInput(EcEntityIdentifier hookKey)
	{
		if (hookKey.IsInvalid())
		{
			return null;
		}
		if (mHookMapInputDict.ContainsKey(hookKey))
		{
			return null;
		}
		if (mUpdateMapInputHookStateAction == null)
		{
			mUpdateMapInputHookStateAction = UpdateMapInputState;
		}
		return new MapInputHookBroker(mHookMapInputDict, mUpdateMapInputHookStateAction, hookKey);
	}

	private void UpdateMapInputState()
	{
		((Behaviour)mMapInput).enabled = mHookMapInputDict.Count == 0;
	}

	void IMyContainerAddEntityEventReceiver.MyContainer_OnEntityAdd(MyEntity entity)
	{
		object eCView = MapRootManagerProxy.GetMapCharacterView(entity);
		if (eCView != null)
		{
			mCharacterDict[entity.Id] = eCView;
		}
	}

	void IMyContainerRemoveEntityEventReceiver.MyContainer_OnEntityRemove(MyEntity entity)
	{
		mCharacterDict.Remove(entity.Id);
	}
}

}
