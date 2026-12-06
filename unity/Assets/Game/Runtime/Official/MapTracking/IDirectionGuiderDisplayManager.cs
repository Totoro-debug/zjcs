using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
public interface IDirectionGuiderDisplayManager
{
	IDirectionGuiderWayProvider WayProvider { get; }

	void SetWayProvider(IDirectionGuiderWayProvider wayProvider);

	void ClearWayProvider(int instanceId);

	DirectionGuiderDisplayConfig.ConfigData GetConfigData(DirectionGuiderItemType guiderItemType);

	ADirectionGuiderItemUIBase GetDirectionGuiderItemUI(DirectionGuiderItemType type);

	void Add(IDirectionGuiderItemProvider item);

	void Remove(IDirectionGuiderItemProvider item);

	T BorrowItemUI<T>(IDirectionGuiderItemProvider provider, ADirectionGuiderItemUIBase itemUiPrefab) where T : ADirectionGuiderItemUIBase;

	void ReturnItemUI(ADirectionGuiderItemUIBase itemUI);
}

}
