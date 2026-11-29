// Original window ownership and transition order; explicit local player ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{
using System;
using System.Collections.Generic;

using UnityEngine;
using UnityEngine.Events;

public class AchievementPanelWithTypes : MonoBehaviour
{
    private IAchievementTypePanelServices services;
    public void Configure(IAchievementTypePanelServices value)=>services=value??throw new ArgumentNullException(nameof(value));

	public AchievementPanelBase AchievementPanelBase;

	public WorldTabGroup ToggleGroup;

	private Func<int, AchievementPanelKey> mDataKeyFunc;

	private Dictionary<int, AchievementPanelKey> mDataKeyDict = new Dictionary<int, AchievementPanelKey>();

	private void Awake()
	{
		((UnityEvent<WorldTabItem, bool>)ToggleGroup.OnTabItemChanged).AddListener((UnityAction<WorldTabItem, bool>)OnToggleValueChanged);
		InitDataKeyDict();
	}

	private void OnEnable()
	{
		ToggleGroup.ResetTabItem(needNotify: true);
	}

	public void SetDataKeyFunc(Func<int, AchievementPanelKey> func)
	{
		mDataKeyFunc = func;
		ToggleGroup.ResetTabItem(needNotify: true);
	}

	private void OnToggleValueChanged(WorldTabItem toggle, bool value)
	{
		if (!value)
		{
			return;
		}
		int achievementType = ((Component)toggle).GetComponent<AchievementToggleType>().ParamItem.AchievementType;
		AchievementPanelKey value2;
		if (mDataKeyFunc != null)
		{
			AchievementPanelBase.InitDataKey(mDataKeyFunc(achievementType),services.Source);
		}
		else if (!mDataKeyDict.TryGetValue(achievementType, out value2))
		{
			UnityEngine.Debug.LogError("AchievementPanelWithTypes has no configured achievement key.");
		}
		else
		{
			AchievementPanelBase.InitDataKey(value2,services.Source);
		}
	}

	private void InitDataKeyDict()
	{
		mDataKeyDict.Clear();
		WorldTabItem[] allTabs = ToggleGroup.GetAllTabs();
		for (int i = 0; i < allTabs.Length; i++)
		{
			AchievementToggleType component = ((Component)allTabs[i]).GetComponent<AchievementToggleType>();
			int achievementType = component.ParamItem.AchievementType;
			if (((Component)component).gameObject.activeSelf && achievementType == 0)
			{
				UnityEngine.Debug.LogError("AchievementPanelWithTypes has no configured achievement key.");
			}
			else
			{
				AchievementPanelKey value = services.CreateKey(achievementType, component.ParamItem.JsonParam);
				mDataKeyDict.Add(achievementType, value);
			}
		}
	}
}

}
