
namespace Zjcs.Official.World.Map13MiniMap
{
using Zjcs.Official.World.NativeTerrain.Common;

public class PlayerOfflineMiniMapLiteEntityData
{
	public int EntityClassId;
	public int State;
	public Pos2d? LocalGridPosition;

	public ushort GetOpCode()
	{
		return 27371;
	}
}

}
