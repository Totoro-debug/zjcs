// Selected original native pickup item; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using Cysharp.Threading.Tasks;
using Spine;
using Spine.Unity;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Object=UnityEngine.Object;
using Random=UnityEngine.Random;
namespace Zjcs.Official.HomeRandomRewardItems
{
public class HomeRandomRewardSlotData : HomeEntityData
{
	[SerializeField]
	private Zjcs.Official.ProfessionUI.MonoDictionary<int, Transform> mSlotTransformDict;

	public Zjcs.Official.ProfessionUI.MonoDictionary<int, Transform> SlotTransformDict => mSlotTransformDict;
}
}
