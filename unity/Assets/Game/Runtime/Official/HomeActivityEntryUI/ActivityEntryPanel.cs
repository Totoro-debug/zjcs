// Verified original controller; explicit dependency and serialization ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ActivityBattleUI;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ShowRemainTimeInfo = Zjcs.Official.WorldUI.WorldShowRemainTimeInfo;
using ETimeSpanFormatType = Zjcs.Official.WorldUI.WorldTimeSpanFormatType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using NavigateResult = Zjcs.Official.HomeActivityEntryUI.HomeActivityNavigateResult;
using StateSwitcherBool = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;

namespace Zjcs.Official.HomeActivityEntryUI
{

public class ActivityEntryPanel : UIBase
{
	public IHomeActivityEntryServices Services { get; set; }
	public void Init() => InitWrapper(null);

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.RefreshProducts();
	}
}

}
