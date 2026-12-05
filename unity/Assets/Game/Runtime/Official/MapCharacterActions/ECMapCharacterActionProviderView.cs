using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StoryPlayables;
namespace Zjcs.Official.MapCharacterActions
{
using System;
using System.Collections.Generic;

[System.Serializable]
public class ECMapCharacterActionProviderView : ECViewBase
{
	public IMapCharacterActionFacts Facts { get; set; }

	private static readonly Dictionary<int, bool> sProviderActionClassIdDict = new Dictionary<int, bool>();

	private ActionAgentComponentData mActionAgent;

	private EcEntityIdentifier mActionEntityId = EcEntityIdentifier.sDefault;

	private IMapCharacterActionProvider mProvider;

	private IDisposable mProviderUpdatedDisposable;

	public IMapCharacterActionProvider Provider => mProvider;

	public event Action<ECMapCharacterActionProviderView, IMapCharacterActionProvider> OnMapCharacterActionProviderUpdated;

	protected override void Load()
	{
		base.Load();
		mActionAgent = GetComponent<ActionAgentComponentData>();
		if (mActionAgent != null)
		{
			mActionAgent.StartEvent += ActionAgent_OnStart;
			mActionAgent.EndEvent += ActionAgent_OnEnd;
			RefreshCurrentAction();
		}
	}

	protected override void Unload()
	{
		ClearProvider();
		if (mActionAgent != null)
		{
			mActionAgent.StartEvent -= ActionAgent_OnStart;
			mActionAgent.EndEvent -= ActionAgent_OnEnd;
			mActionAgent = null;
		}
		base.Unload();
	}

	private void ActionAgent_OnStart(ActionAgentComponentData actionAgent, ActionAgentActionData actionData)
	{
		object action = actionData.Original;
		TrySetProvider(action);
	}

	private void ActionAgent_OnEnd(ActionAgentComponentData actionAgent, ActionAgentActionData actionData)
	{
		object action = actionData.Original;
		if (!(Facts.EntityId(action) != mActionEntityId))
		{
			ClearProvider();
			FireProviderUpdated();
		}
	}

	private void RefreshCurrentAction()
	{
		if (mActionAgent == null)
		{
			return;
		}
		foreach (object value in Facts.ActionDatas(mActionAgent))
		{
			object entity = Facts.GetEntity(mEntity, Facts.RuntimeEntityId(value));
			if (entity != null)
			{
				object component = Facts.GetActionComponent(entity);
				if (TrySetProvider(component))
				{
					break;
				}
			}
		}
	}

	private bool TrySetProvider(object action)
	{
		if (action == null || !IsMapCharacterActionProvider(action))
		{
			return false;
		}
		IMapCharacterActionProvider component = Facts.GetProvider(action);
		if (component == null)
		{
			return false;
		}
		if (mProvider == component)
		{
			FireProviderUpdated();
			return true;
		}
		if (mProvider != null)
		{
			UnityEngine.Debug.LogError($"ECMapCharacterActionProviderView duplicate provider, ownerEntityId:{mEntity.Id}, currentActionEntityId:{mActionEntityId}, newActionEntityId:{Facts.EntityId(action)}");
			return true;
		}
		ClearProvider();
		mActionEntityId = Facts.EntityId(action);
		mProvider = component;
		mProviderUpdatedDisposable = mProvider.Subscribe(OnProviderDataUpdated);
		FireProviderUpdated();
		return true;
	}

	private bool IsMapCharacterActionProvider(object action)
	{
		int classId = Facts.ClassId(action);
		if (sProviderActionClassIdDict.TryGetValue(classId, out var value))
		{
			return value;
		}
		value = Facts.GetProvider(action) != null;
		sProviderActionClassIdDict[classId] = value;
		return value;
	}

	private void ClearProvider()
	{
		if (mProviderUpdatedDisposable != null)
		{
			mProviderUpdatedDisposable.Dispose();
			mProviderUpdatedDisposable = null;
		}
		mActionEntityId = EcEntityIdentifier.sDefault;
		mProvider = null;
	}

	private void OnProviderDataUpdated(IMapCharacterActionProvider provider)
	{
		FireProviderUpdated();
	}

	private void FireProviderUpdated()
	{
		OnMapCharacterActionProviderUpdated?.Invoke(this, mProvider);
	}
}

}
