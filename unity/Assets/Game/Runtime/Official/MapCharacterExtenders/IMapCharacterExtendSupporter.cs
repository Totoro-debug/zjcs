namespace Zjcs.Official.MapCharacterExtenders
{
// Complete selected current source source with explicit existing-world boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
public interface IMapCharacterExtendSupporter
{
	void Active();

	void Deactive();
}

}
