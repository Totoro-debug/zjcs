// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using System.Collections.Generic;
using System.Linq;

public class WorldToUIManager : IWorldToUIManager
{
	private List<WorldToUIFollowerBatchUpdater> mUpdaterList = new List<WorldToUIFollowerBatchUpdater>();

	void IWorldToUIManager.RegisterUpdater(WorldToUIFollowerBatchUpdater updater)
	{
		mUpdaterList.Add(updater);
	}

	void IWorldToUIManager.UnregisterUpdater(WorldToUIFollowerBatchUpdater updater)
	{
		mUpdaterList.Remove(updater);
	}

	WorldToUIFollowerBatchUpdater IWorldToUIManager.GetLastUpdater()
	{
		return mUpdaterList.LastOrDefault();
	}

	void IWorldToUIManager.Recycle(WorldToUIFollowerAttachment attachment)
	{
		attachment.UnbindFollower();
	}

	void IWorldToUIManager.ShowAll()
	{
		foreach (WorldToUIFollowerBatchUpdater mUpdater in mUpdaterList)
		{
			mUpdater.Show();
		}
	}

	void IWorldToUIManager.HideAll()
	{
		foreach (WorldToUIFollowerBatchUpdater mUpdater in mUpdaterList)
		{
			mUpdater.Hide();
		}
	}
}
}
