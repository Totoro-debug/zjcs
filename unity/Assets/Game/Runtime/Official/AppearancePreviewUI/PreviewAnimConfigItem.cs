// Fixed official source current source; generic appearance preview.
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
public class PreviewAnimConfigItem : MonoBehaviour
{
	[SerializeField]
	private MonoDictionary<Sex, List<string>> mSkinAnimConfigs;

	[SerializeField]
	private List<PreviewAnimData> mWeaponAnimConfigs;

	[field: SerializeField]
	public string AnimPathKey { get; private set; } = "{0}/{1}";

	public MonoDictionary<Sex, List<string>> GetSkinAnimConfigs()
	{
		return mSkinAnimConfigs;
	}

	public List<PreviewAnimData> GetWeaponAnimConfigs()
	{
		return mWeaponAnimConfigs;
	}
}
}
