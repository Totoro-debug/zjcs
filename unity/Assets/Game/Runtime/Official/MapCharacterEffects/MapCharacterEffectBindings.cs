using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.MapCharacterEffects
{
    // Queries from the actual owning map's original slide lock handler.
    public interface IMapCharacterSlideArea
    {
        bool HaveLock { get; }
        bool IsSlideArea(Pos2d position);
    }
}
