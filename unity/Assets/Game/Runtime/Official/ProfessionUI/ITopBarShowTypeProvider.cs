// Migrated from the fixed official source; dependency services are bound by the window host.
namespace Zjcs.Official.ProfessionUI
{
using Object = UnityEngine.Object;
using NoDrawingRayCast = Zjcs.Official.WorldUI.NoDrawingRayCast;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System.Collections.Generic;

public interface ITopBarShowTypeProvider
{
	List<PlayerItemType> GetShowTypes();
}

}
