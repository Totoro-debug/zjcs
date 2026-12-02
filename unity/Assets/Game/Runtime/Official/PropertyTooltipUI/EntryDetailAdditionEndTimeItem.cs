// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {

public class EntryDetailAdditionEndTimeItem : EntryDetailAdditionBaseItem
{
	[SerializeField]
	private ShowRemainTimeInfo mShowRemainTimeInfo;

	private EntryDetailAdditionEndTimeInfo mEndTimeInfo;

	protected override void DoInit(EntryDetailAdditionBaseInfo info)
	{
		mEndTimeInfo = info as EntryDetailAdditionEndTimeInfo;
		if (mEndTimeInfo == null)
		{
			Debug.LogError((object)"EntryDetailAdditionEndTimeItem DoInit failed, info is not EntryDetailAdditionEndTimeInfo");
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mShowRemainTimeInfo.Init(mEndTimeInfo.EndTime);
	}
}

}
