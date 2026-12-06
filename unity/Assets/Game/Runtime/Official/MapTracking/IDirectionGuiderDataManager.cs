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
public interface IDirectionGuiderDataManager
{
	void AddData(DirectionGuiderDataType dataType, MapEntityGuiderData obj);

	void RemoveData(DirectionGuiderDataType dataType);

	bool TryGetData<T>(DirectionGuiderDataType dataType, out T obj) where T : MapEntityGuiderData;
}

}
