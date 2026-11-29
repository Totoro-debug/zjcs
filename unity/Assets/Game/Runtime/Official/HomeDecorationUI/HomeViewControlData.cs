// Selected original decoration view; explicit existing camera/input services.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecorationUI
{

[Serializable]
public class HomeViewControlData
{
	public float ViewSizeMin;

	public float ViewSizeMax;

	public Vector3 ViewBoundExtendOffset;

	public bool Horizontal;

	public bool Vertical;

	public float ZoomFactor;

	public float ViewDistance => ViewSizeMax - ViewSizeMin;
}

}
