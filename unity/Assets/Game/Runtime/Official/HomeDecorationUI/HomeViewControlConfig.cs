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

public class HomeViewControlConfig : ScriptableObject
{
	public HomeViewControlData SkinViewControlData;

	public float FurnitureFocusDuration;

	public MonoDictionary<EFurniture, ViewData> FurnitureFocusDataDict = new MonoDictionary<EFurniture, ViewData>();

	public MonoDictionary<EFurniture, ViewData> FurniturePhotoDataDict = new MonoDictionary<EFurniture, ViewData>();

	public float ThemeFocusDuration;

	public MonoDictionary<HomeThemeType, ViewData> ThemeFocusDataDict = new MonoDictionary<HomeThemeType, ViewData>();

	public MonoDictionary<HomeThemeType, ViewData> ThemePhotoDataDict = new MonoDictionary<HomeThemeType, ViewData>();

	public float EnvironmentFocusDuration;

	public MonoDictionary<HomeEnvironmentType, ViewData> EnvironmentFocusDataDict = new MonoDictionary<HomeEnvironmentType, ViewData>();

	public MonoDictionary<HomeEnvironmentType, ViewData> EnvironmentPhotoDataDict = new MonoDictionary<HomeEnvironmentType, ViewData>();

	[Header("拜访")]
	public ViewData VisitorFocusData;

	public float VisitorFocusDuration;

	public float MyVisitorCreateDelayDuration;

	public float VisitorUnfocusWaitDuration;

	public bool TryGetFurnitureViewData(EFurniture furnitureType, ViewDataType dataType, out ViewData furnitureViewData)
	{
		foreach (KeyValuePair<EFurniture, ViewData> item in (dataType == ViewDataType.Focus) ? FurnitureFocusDataDict : FurniturePhotoDataDict)
		{
			if (item.Key == furnitureType)
			{
				furnitureViewData = item.Value;
				return true;
			}
		}
		furnitureViewData = null;
		return false;
	}

	public bool TryGetThemeViewData(HomeThemeType themeType, ViewDataType dataType, out ViewData viewData)
	{
		foreach (KeyValuePair<HomeThemeType, ViewData> item in (dataType == ViewDataType.Focus) ? ThemeFocusDataDict : ThemePhotoDataDict)
		{
			if (item.Key == themeType)
			{
				viewData = item.Value;
				return true;
			}
		}
		viewData = null;
		return false;
	}

	public bool TryGetEnvironmentViewData(HomeEnvironmentType environmentType, ViewDataType dataType, out ViewData viewData)
	{
		foreach (KeyValuePair<HomeEnvironmentType, ViewData> item in (dataType == ViewDataType.Focus) ? EnvironmentFocusDataDict : EnvironmentPhotoDataDict)
		{
			if (item.Key == environmentType)
			{
				viewData = item.Value;
				return true;
			}
		}
		viewData = null;
		return false;
	}
}

}
