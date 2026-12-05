using Zjcs.Official.WorldUI;
using LanguageUtils = Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
using UnityEngine;

namespace Zjcs.Official.PayRebatePageUI
{
public class TopUpRebateItem : MonoBehaviour
{
	[SerializeField]
	private WorldMultiLanguageText mStarValueRangeText;

	[SerializeField]
	private WorldMultiLanguageText mRuleDescText;

	public void SetContent(string rangeKey, string ruleDescKey, string descArg)
	{
		mStarValueRangeText.SetKey(rangeKey);
		mRuleDescText.SetKey(ruleDescKey, descArg);
	}

	public void SetContent(LanguageUtils.TextKeyArgWrap rangeText, LanguageUtils.TextKeyArgWrap descText)
	{
		mStarValueRangeText.SetKey(rangeText.Key, rangeText.Args);
		mRuleDescText.SetKey(descText.Key, descText.Args);
	}
}
}
