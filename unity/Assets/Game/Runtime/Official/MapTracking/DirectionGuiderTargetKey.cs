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
using System;

public readonly struct DirectionGuiderTargetKey : IEquatable<DirectionGuiderTargetKey>
{
	public enum EKind
	{
		None,
		Entity,
		Pos
	}

	private readonly EKind mKind;

	private readonly EcEntityIdentifier mEntityId;

	private readonly Pos2d mPos;

	private readonly int mMapClassId;

	public bool IsValid => mKind != EKind.None;

	public static DirectionGuiderTargetKey None => new DirectionGuiderTargetKey(EKind.None, EcEntityIdentifier.sDefault, Pos2d.Zero, 0);

	private DirectionGuiderTargetKey(EKind kind, EcEntityIdentifier entityId, Pos2d pos, int mapClassId)
	{
		mKind = kind;
		mEntityId = entityId;
		mPos = pos;
		mMapClassId = mapClassId;
	}

	public static DirectionGuiderTargetKey FromEntity(EcEntityIdentifier entityId, int mapClassId)
	{
		if (entityId.IsInvalid())
		{
			return None;
		}
		return new DirectionGuiderTargetKey(EKind.Entity, entityId, Pos2d.Zero, mapClassId);
	}

	public static DirectionGuiderTargetKey FromPos(Pos2d pos, int mapClassId)
	{
		return new DirectionGuiderTargetKey(EKind.Pos, EcEntityIdentifier.sDefault, pos, mapClassId);
	}

	public bool Equals(DirectionGuiderTargetKey other)
	{
		if (mKind != other.mKind)
		{
			return false;
		}
		if (mMapClassId != other.mMapClassId)
		{
			return false;
		}
		return mKind switch
		{
			EKind.Entity => mEntityId == other.mEntityId, 
			EKind.Pos => mPos == other.mPos, 
			_ => false, 
		};
	}

	public override bool Equals(object obj)
	{
		if (obj is DirectionGuiderTargetKey other)
		{
			return Equals(other);
		}
		return false;
	}

	public override int GetHashCode()
	{
		return mKind switch
		{
			EKind.Entity => HashCode.Combine<int, int, EcEntityIdentifier>((int)mKind, mMapClassId, mEntityId), 
			EKind.Pos => HashCode.Combine<int, int, Pos2d>((int)mKind, mMapClassId, mPos), 
			_ => 0, 
		};
	}

	public override string ToString()
	{
		return mKind switch
		{
			EKind.Entity => $"[Entity:{mEntityId}, Map:{mMapClassId}]", 
			EKind.Pos => $"[Pos:{mPos}, Map:{mMapClassId}]", 
			_ => "[None]", 
		};
	}
}

}
