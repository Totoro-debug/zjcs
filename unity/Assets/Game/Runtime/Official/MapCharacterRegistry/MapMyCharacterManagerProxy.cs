// Complete current source, with scene/platform dependencies explicitly ported.
namespace Zjcs.Official.MapCharacterRegistry
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using ProfessionResourceOperationBag=Zjcs.Official.ProfessionUI.ProfessionResourceOperationBag;
using System;
using System.Collections.Generic;

public class MapMyCharacterManagerProxy : IMapMyCharacterManagerProxy, IDisposable
{
	private MapMyCharacterManager mManager;

	private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();

	public IMapCharacterContext Context { get; set; }

	public GAction<long, IMyMapController> OnMapCharacterAdd { get; set; } = new GAction<long, IMyMapController>();

	public GAction<long> OnMapCharacterRemove { get; set; } = new GAction<long>();

	public GAction<IMyMapController, IMyMapController> OnMeMapControllerUpdated { get; set; } = new GAction<IMyMapController, IMyMapController>();

	public bool MeMapControllerIniting => mManager?.MeMapControllerIniting ?? false;

	public IMyMapController MyMeUiCharacter => mManager?.MyMeUiCharacter;

	public int CharacterCount => mManager?.CharacterCount ?? 0;

	public void Dispose()
	{
		mDisposableBag.Dispose();
	}

	public void AddCharacter(long playerId, IMyMapController myMapCharacter)
	{
		mManager?.AddCharacter(playerId, myMapCharacter);
	}

	public void RemoveCharacter(long playerId)
	{
		mManager?.RemoveCharacter(playerId);
	}

	public bool TryGetCharacter(long playerId, out IMyMapController myMapController)
	{
		if (mManager == null)
		{
			myMapController = null;
			return false;
		}
		return mManager.TryGetCharacter(playerId, out myMapController);
	}

	public IEnumerable<KeyValuePair<long, IMyMapController>> ForeachMyUiMapCtrl()
	{
		if (mManager == null)
		{
			yield break;
		}
		foreach (KeyValuePair<long, IMyMapController> item in mManager.ForeachMyUiMapCtrl())
		{
			yield return item;
		}
	}

	public void NotifyMeCharacterIniting(IMyMapController character)
	{
		mManager?.NotifyMeCharacterIniting(character);
	}

	public void NotifyMeCharacterInited(IMyMapController character)
	{
		mManager?.NotifyMeCharacterInited(character);
	}

	public void SetMapMyCharacterManager(MapMyCharacterManager manager)
	{
		mDisposableBag.Dispose();
		mManager = manager;
		if (mManager != null)
		{
			mDisposableBag = new ProfessionResourceOperationBag();
			mDisposableBag.Add(mManager.OnMapCharacterAdd.Subscribe(FireOnMapCharacterAdd));
			mDisposableBag.Add(mManager.OnMapCharacterRemove.Subscribe(FireOnMapCharacterRemove));
			mDisposableBag.Add(mManager.OnMeMapControllerUpdated.Subscribe(FireOnMeMapControllerUpdated));
		}
	}

	private void FireOnMapCharacterAdd(long playerId, IMyMapController character)
	{
		OnMapCharacterAdd.SafeInvoke(playerId, character);
	}

	private void FireOnMapCharacterRemove(long playerId)
	{
		OnMapCharacterRemove.SafeInvoke(playerId);
	}

	private void FireOnMeMapControllerUpdated(IMyMapController preCtrl, IMyMapController curCtrl)
	{
		OnMeMapControllerUpdated.SafeInvoke(preCtrl, curCtrl);
	}
}

}
