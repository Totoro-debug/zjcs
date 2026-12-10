// Original current selection bodies; only character/grid identity boundaries differ.
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.StoryEntityMovement
{
public interface IStorySpawnGrid
{
    Pos2d Pos { get; }
    IEnumerable<Pos2d> RangeList { get; }
}
public interface IStorySpawnCharacter
{
    Pos2d GridPos { get; }
    IStorySpawnGrid OriginalGrid { get; }
    bool FlipX { get; }
}
public sealed class MapEntityAroundPlayerPosition
{
public static readonly List<Pos2d> sLeft_Search = new List<Pos2d>
	{
		Pos2d.Right,
		Pos2d.Left,
		Pos2d.Up,
		Pos2d.Down
	};

	public static readonly List<Pos2d> sRight_Search = new List<Pos2d>
	{
		Pos2d.Left,
		Pos2d.Right,
		Pos2d.Up,
		Pos2d.Down
	};


public bool GeneralEntityPosition(List<Pos2d> lstPos, IStorySpawnCharacter character, int range, IStorySpawnGrid thirdEntity, ref Pos2d outPos, ref Direction direction)
	{
		lstPos.Remove(character.GridPos);
		IStorySpawnGrid gridTransformComponent = null;
		if (thirdEntity != null)
		{
			gridTransformComponent = thirdEntity;
			foreach (Pos2d range2 in gridTransformComponent.RangeList)
			{
				lstPos.Remove(range2);
			}
		}
		if (lstPos.Count == 0)
		{
			return false;
		}
		Pos2d pos = character.OriginalGrid.Pos;
		Direction direction2 = (character.FlipX ? Direction.Left : Direction.Right);
		Pos2d pos2d = lstPos[0];
		int minX = int.MinValue;
		int minY = int.MinValue;
		int maxX = int.MaxValue;
		int maxY = int.MaxValue;
		if (gridTransformComponent != null)
		{
			minX = Mathf.Min(pos.X, gridTransformComponent.Pos.X);
			minY = Mathf.Min(pos.Y, gridTransformComponent.Pos.Y);
			maxX = Mathf.Max(pos.X, gridTransformComponent.Pos.X);
			maxY = Mathf.Max(pos.Y, gridTransformComponent.Pos.Y);
		}
		List<Pos2d> list = new List<Pos2d>();
		for (int num = lstPos.Count - 1; num >= 0; num--)
		{
			if (PosInRange(lstPos[num], minX, minY, maxX, maxY))
			{
				list.Insert(0, lstPos[num]);
				lstPos.Remove(lstPos[num]);
			}
		}
		Pos2d targetPos = Pos2d.Zero;
		List<Pos2d> searchDir = ((direction2 == Direction.Left) ? sLeft_Search : sRight_Search);
		if (!FindTargetPos(list, pos, searchDir, range, out targetPos) && !FindTargetPos(lstPos, pos, searchDir, range, out targetPos))
		{
			targetPos = pos2d;
		}
		outPos = targetPos;
		if (gridTransformComponent == null)
		{
			direction = direction2;
		}
		else if (outPos.X == gridTransformComponent.Pos.X)
		{
			direction = direction2;
		}
		else
		{
			direction = ((gridTransformComponent.Pos.X >= outPos.X) ? Direction.Right : Direction.Left);
		}
		return true;
	}

private bool FindTargetPos(List<Pos2d> lstPos, Pos2d charPos, List<Pos2d> searchDir, int range, out Pos2d targetPos)
	{
		targetPos = default;
		for (int i = 1; i <= range; i++)
		{
			foreach (Pos2d item in searchDir)
			{
				targetPos = item * i + charPos;
				if (lstPos.Contains(targetPos))
				{
					return true;
				}
			}
		}
		return false;
	}

private bool PosInRange(Pos2d pos, int minX, int minY, int maxX, int maxY)
	{
		if (pos.X >= minX && pos.Y >= minY && pos.X <= maxX)
		{
			return pos.Y <= maxY;
		}
		return false;
	}
}
}
