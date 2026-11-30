namespace Zjcs.Official.ItemDetailUI
{
using System;
using System.Collections.Generic;
using SubRank=System.Int32;
using PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;
using PlayerPropItem=Zjcs.Official.ProfessionUI.ProfessionPlayerPropItem;
using PropUpgradeEffectAgent=Zjcs.Official.ProfessionUI.PropUpgradeEffectAgent;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using LanguageUtils=Zjcs.Official.ProfessionUI.ProfessionPropertyLanguage;
using IPetData=System.Object;
using Object=UnityEngine.Object;
using UnityEngine;

public class SkillPanelPropPanel : MonoBehaviour
{
    public ISkillDetailPropertyBindings PropertyBindings {get;set;}
    private ISkillDetailPropertyBindings Bindings => PropertyBindings ?? throw new InvalidOperationException("Bind current skill property calculations before initialization.");
    public SkillPanelPropPanel()
    {
        // The original field initializer is lowered to this constructor. Only
        // capture the explicit service boundary here; no Unity API is invoked.
        mCalcFunc=(skillId,rank,level,subRank)=>Bindings.CalcSkillViewProps(skillId,rank,level,subRank);
    }

	[SerializeField]
	public List<PlayerPropItem> mSkillPropItems = new List<PlayerPropItem>();

	[SerializeField]
	public PropUpgradeEffectAgent mUpgradeEffectAgent;

	[SerializeField]
	public MultiLanguageText mAddLevelLabel;

	[SerializeField]
	private int mValidDecimalPlaces = 4;

	private SubRank mOnwerSubRank;

	private Func<int, int, int, SubRank, List<SkillDetailViewPropItem>> mCalcFunc;

	private void Awake()
	{
		mUpgradeEffectAgent.AddPropItemRange(mSkillPropItems);
	}

	public void SetCalcFunc(Func<int, int, int, SubRank, List<SkillDetailViewPropItem>> func)
	{
		mCalcFunc = func;
	}

	public void Init(int skillId, int rank, bool instant = true, SubRank onwerSubRank = 0)
	{
		Init(skillId, rank, rank, 1, 1, instant, onwerSubRank);
	}

	public void Init(int skillId, int rank, int level, bool instant = true, SubRank onwerSubRank = 0)
	{
		Init(skillId, rank, rank, level, level, instant, onwerSubRank);
	}

	public void InitFromPetSkill(int skillId, IPetData petData, SubRank ownerSubRank, bool instant = true)
	{
		List<SkillDetailViewPropItem> props = Bindings.CalcPetSkillViewProps(petData, skillId, ownerSubRank);
		List<SkillDetailViewPropItem> previewProps = Bindings.CalcPetSkillViewProps(petData, skillId, ownerSubRank);
		SortPropShow(props, previewProps);
		ShowPropItem(props, previewProps, instant);
	}

	public void InitByRankUp(int skillId, int rank, int nextRank, int level, bool instant = true)
	{
		SubRank subRank = Bindings.MainPlayerSubRank;
		Init(skillId, rank, nextRank, level, level, instant, subRank);
	}

	public void InitByLevelUp(int skillId, int rank, int level, int nextLevel, bool instant = true)
	{
		SubRank subRank = Bindings.MainPlayerSubRank;
		Init(skillId, rank, rank, level, nextLevel, instant, subRank);
	}

	protected void Init(int skillId, int rank, int nextRank, int level, int nextLevel, bool instant = true, SubRank onwerSubRank = 0)
	{
		if ((Object)(object)mAddLevelLabel != (Object)null)
		{
			mAddLevelLabel.SetKey("+{0}", nextLevel - level);
		}
		mOnwerSubRank = onwerSubRank;
		SubRank subRank = ((onwerSubRank == 0) ? 1 : onwerSubRank);
		int decimalPlaces = -1;
		if (nextLevel != level || nextRank != rank)
		{
			decimalPlaces = mValidDecimalPlaces;
		}
		List<SkillDetailViewPropItem> props = Bindings.CalcSkillViewProps(skillId, rank, level, subRank, decimalPlaces);
		List<SkillDetailViewPropItem> previewProps = Bindings.CalcSkillViewProps(skillId, nextRank, nextLevel, subRank, decimalPlaces);
		SortPropShow(props, previewProps);
		ShowPropItem(props, previewProps, instant);
		if (onwerSubRank != 0)
		{
			int maxSkillSlotBaseLevel = Bindings.MaxSkillSlotBaseLevel(onwerSubRank);
			if (level > maxSkillSlotBaseLevel)
			{
				InitPropsBlessBtn(skillId, rank, maxSkillSlotBaseLevel, level - maxSkillSlotBaseLevel);
			}
		}
	}

	private void ShowPropItem(List<SkillDetailViewPropItem> props, List<SkillDetailViewPropItem> previewProps, bool instant = true)
	{
		int i;
		for (i = 0; i < props.Count && i < mSkillPropItems.Count; i++)
		{
			PlayerPropItem playerPropItem = mSkillPropItems[i];
			SkillDetailViewPropItem viewPropItem = props[i];
			SkillDetailViewPropItem viewPropItem2 = previewProps[i];
			((Component)playerPropItem).gameObject.SetActive(true);
			playerPropItem.Init(viewPropItem.PropName, viewPropItem.PropValue, viewPropItem2.PropValue, instant);
		}
		for (; i < mSkillPropItems.Count; i++)
		{
			((Component)mSkillPropItems[i]).gameObject.SetActive(false);
		}
	}

	private void InitPropsBlessBtn(int skillId, int rank, int baseLevel, int blessLevel)
	{
		if (blessLevel > 0 && mOnwerSubRank != 0)
		{
			List<SkillDetailViewPropItem> list = mCalcFunc(skillId, rank, baseLevel, mOnwerSubRank);
			List<SkillDetailViewPropItem> list2 = mCalcFunc(skillId, rank, baseLevel + blessLevel, mOnwerSubRank);
			SortPropShow(list, list2);
			for (int i = 0; i < list.Count && i < mSkillPropItems.Count; i++)
			{
				PlayerPropItem playerPropItem = mSkillPropItems[i];
				SkillDetailViewPropItem viewPropItem = list[i];
				playerPropItem.InitBlessPropBtn(blessValue: (list2[i] - viewPropItem).PropValue, serverRank: Bindings.PlanesRank, propName: viewPropItem.PropName, value: viewPropItem.PropValue, hasBlessLevel: blessLevel > 0);
			}
		}
	}

	private void SortPropShow(List<SkillDetailViewPropItem> props, List<SkillDetailViewPropItem> previewProps)
	{
		_ = Bindings;
		props.Sort(Compare);
		previewProps.Sort(Compare);
		int Compare(SkillDetailViewPropItem a, SkillDetailViewPropItem b)
		{
			int num = GetSortPropShowScore(b) - GetSortPropShowScore(a);
			if (num != 0)
			{
				return num;
			}
			return GetSortPropIndex(b) - GetSortPropIndex(a);
		}
	}

	private int GetSortPropShowScore(SkillDetailViewPropItem item)
	{
		if (item == null)
		{
			return 0;
		}
		LanguageUtils.PropValue propValue = item.PropValue.PropValue;
		if (propValue == null)
		{
			return 0;
		}
		PropType propType = propValue.PropType;
		return Bindings.SkillPanelShowOrder(propType);
	}

	private int GetSortPropIndex(SkillDetailViewPropItem item)
	{
		if (item == null)
		{
			return 0;
		}
		return (int)(item.PropValue.PropValue?.PropType ?? PropType.None);
	}

	public void PlayEffect(Action callback = null)
	{
		if ((Object)(object)mUpgradeEffectAgent != (Object)null)
		{
			mUpgradeEffectAgent.StartPlayEffect(callback);
		}
		else
		{
			callback?.Invoke();
		}
	}
}

}
