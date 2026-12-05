// Fixed official source 911_156995; generic appearance preview.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;
using PlayerAnimationAppearance = Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using Profession = Zjcs.Official.ProfessionUI.Profession;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using Object = UnityEngine.Object;
namespace Zjcs.Official.AppearancePreviewUI
{
[Serializable]
public class PreviewAnimData
{
	public List<string> AnimNames;

	public List<AppearanceAnimData> AnimDatas;
}
}
