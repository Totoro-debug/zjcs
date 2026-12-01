// Fixed official task panel; state and window operations remain explicit host services.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeTaskUI
{
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class TaskSubPanelForDelegateTask : BaseTaskSubPanel
{
	public Button RuleBtn;

	public MultiLanguageText TitleText;

	public MultiLanguageText TitleGrayText;

	[SerializeField]
	private WorldStateSwitcher<bool> mStateSwitcher;

	public TaskType TaskType => TaskType.Delegate;

	private void Awake()
	{
		((UnityEvent)RuleBtn.onClick).AddListener((UnityAction)OnRuleButtonClick);
	}

	public override void Show()
	{
		base.Show();
		RefreshTitle();
	}

	private void RefreshTitle()
	{
		int taskRemainCompleteCount = Services.DelegateRemainingCount;
		int delegateTaskInitCompleteCount = Services.DelegateInitialCount;
		TitleText.Format(taskRemainCompleteCount, delegateTaskInitCompleteCount);
		TitleGrayText.Format(taskRemainCompleteCount, delegateTaskInitCompleteCount);
		mStateSwitcher.SetState(taskRemainCompleteCount > 0);
	}

	private void OnRuleButtonClick()
	{
		Services.ShowRule("CommissionTaskRule");
	}
}
}
