// Complete current source, with scene/platform dependencies explicitly ported.
namespace Zjcs.Official.MapCharacterRegistry
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using ProfessionResourceOperationBag=Zjcs.Official.ProfessionUI.ProfessionResourceOperationBag;
using System.Collections.Generic;
using UnityEngine;

public class MapMyCharacterManager
{
	public readonly struct MyCharacterEnumrator
	{
		private readonly Dictionary<long, IMyMapController> mDict;

		public MyCharacterEnumrator(Dictionary<long, IMyMapController> dict) { mDict = dict; }

		public Dictionary<long, IMyMapController>.Enumerator GetEnumerator()
		{
			return mDict.GetEnumerator();
		}
	}

	private IMyMapController mMyMeMapController;

	private Dictionary<long, IMyMapController> mMyUiMapControllerDict = new Dictionary<long, IMyMapController>();

	public GAction<long, IMyMapController> OnMapCharacterAdd { get; set; } = new GAction<long, IMyMapController>();

	public GAction<long> OnMapCharacterRemove { get; set; } = new GAction<long>();

	public GAction<IMyMapController, IMyMapController> OnMeMapControllerUpdated { get; set; } = new GAction<IMyMapController, IMyMapController>();

	public bool MeMapControllerIniting { get; private set; }


	public IMyMapController MyMeUiCharacter
	{
		get
		{
			return mMyMeMapController;
		}
		private set
		{
			IMyMapController param = mMyMeMapController;
			mMyMeMapController = value;
			OnMeMapControllerUpdated.SafeInvoke(param, mMyMeMapController);
		}
	}

	public int CharacterCount => mMyUiMapControllerDict.Count;

	public void AddCharacter(long playerId, IMyMapController myMapCharacter)
	{
		if (playerId <= 0)
		{
			return;
		}
		if (mMyUiMapControllerDict.TryGetValue(playerId, out var value))
		{
			MyEntity myEntity = value.MyEntity;
			MyEntity myEntity2 = myMapCharacter.MyEntity;
			ECViewEntityData ecEntity = (((Object)(object)myEntity != (Object)null) ? myEntity.Entity : null);
			ECViewEntityData ecEntity2 = (((Object)(object)myEntity2 != (Object)null) ? myEntity2.Entity : null);
			UnityEngine.Debug.LogError($"AddCharacter failed, PlayerId 重复了 :{playerId}, preEntId:{ecEntity?.Id}, preEntClassId:{ecEntity?.ClassId}, curEntId:{ecEntity2?.Id}, curEntClassId:{ecEntity2?.ClassId}");
		}
		else
		{
			mMyUiMapControllerDict.Add(playerId, myMapCharacter);
			OnMapCharacterAdd?.Invoke(playerId, myMapCharacter);
		}
	}

	public void RemoveCharacter(long playerId)
	{
		if (mMyUiMapControllerDict.TryGetValue(playerId, out var value) && value == mMyMeMapController)
		{
			MyMeUiCharacter = null;
		}
		mMyUiMapControllerDict.Remove(playerId);
		OnMapCharacterRemove?.Invoke(playerId);
	}

	public bool TryGetCharacter(long playerId, out IMyMapController myMapController)
	{
		return mMyUiMapControllerDict.TryGetValue(playerId, out myMapController);
	}

	public MyCharacterEnumrator ForeachMyUiMapCtrl()
	{
		return new MyCharacterEnumrator(mMyUiMapControllerDict);
	}

	public void NotifyMeCharacterIniting(IMyMapController character)
	{
		MeMapControllerIniting = true;
	}

	public void NotifyMeCharacterInited(IMyMapController character)
	{
		MeMapControllerIniting = false;
		MyMeUiCharacter = character;
	}
}

}
