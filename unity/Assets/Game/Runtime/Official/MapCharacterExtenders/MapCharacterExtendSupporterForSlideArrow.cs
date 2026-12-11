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
using System;
using System.Collections.Generic;
using UnityEngine;

[DisallowMultipleComponent]
public class MapCharacterExtendSupporterForSlideArrow : MonoBehaviour, IMapCharacterExtendSupporter, IGridTransformPosUpdatedEventReceiver
{
	[SerializeField]
	private MonoDictionary<Direction, GameObject> mDirGoDict;

	private ECGridTransformData mGridTransform;

	public IMapCharacterExtendMovement MapMeCharacterMoveHandler { get; set; }

	public IMapCharacterExtendPlayer MapMyCharacterManager { get; set; }

	public IMapCharacterSlideArea MapEntityLockForSlideAreaHandler { get; set; }

	private void Awake()
	{
		HideAllGo();
	}

	void IMapCharacterExtendSupporter.Active()
	{
		if (MapMyCharacterManager.MyMeUiCharacter != null)
		{
			mGridTransform = MapMyCharacterManager.MyMeUiCharacter.MyGridTransform.Component;
			mGridTransform.AddPosUpdatedReceiver(this);
			MapMeCharacterMoveHandler.OnMoveStatusUpdate += new Action<IMapCharacterExtendMovement>(OnMoveStatusUpdate);
			Refresh();
		}
	}

	void IMapCharacterExtendSupporter.Deactive()
	{
		MapMeCharacterMoveHandler.OnMoveStatusUpdate -= new Action<IMapCharacterExtendMovement>(OnMoveStatusUpdate);
		if (mGridTransform != null)
		{
			mGridTransform.RemovePosUpdatedReceiver(this);
			mGridTransform = null;
		}
		HideAllGo();
	}

	public void GridTransform_OnPosUpdated(ECGridTransformData gridTrans, Pos2d prePos)
	{
		Refresh();
	}

	private void OnMoveStatusUpdate(IMapCharacterExtendMovement handler)
	{
		Refresh();
	}

	private void Refresh()
	{
		if (mGridTransform == null || MapMyCharacterManager.MyMeUiCharacter == null)
		{
			return;
		}
		GridMoverComponentData gridMover = MapMyCharacterManager.MyMeUiCharacter.GridMover;
		Pos2d pos = mGridTransform.Pos;
		Direction direction = default;
		GameObject val = default;
		foreach (KeyValuePair<Direction, GameObject> item in mDirGoDict)
		{
			direction = item.Key; val = item.Value;
			Direction dir = direction;
			GameObject val2 = val;
			Pos2d pos2 = pos + Pos2d.DirectionGuider(dir);
			bool active = MapEntityLockForSlideAreaHandler.IsSlideArea(pos2) && MapCharacterExtendMovementFacts.CanStand(gridMover, pos2) && !MapMeCharacterMoveHandler.IsMoving;
			val2.SetActive(active);
		}
	}

	private void HideAllGo()
	{
		Direction direction = default;
		GameObject val = default;
		foreach (KeyValuePair<Direction, GameObject> item in mDirGoDict)
		{
			direction = item.Key; val = item.Value;
			val.SetActive(false);
		}
	}
}

}
