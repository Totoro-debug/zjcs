// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
public interface IWorldToUIManager
{
	void RegisterUpdater(WorldToUIFollowerBatchUpdater updater);

	void UnregisterUpdater(WorldToUIFollowerBatchUpdater updater);

	WorldToUIFollowerBatchUpdater GetLastUpdater();

	void Recycle(WorldToUIFollowerAttachment attachment);

	void ShowAll();

	void HideAll();
}
}
