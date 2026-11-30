namespace Zjcs.Official.DungeonSettlementUI
{
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using LanguageUtils = Zjcs.Official.ProfessionUI.ProfessionPropertyLanguage;
using UnityEngine;

public class NpcAdventureNodeRewardItem : MonoBehaviour
{
	[SerializeField]
	private MultiLanguageText mText;

	public MultiLanguageText Label => mText;

	public void Init(string key, LanguageUtils.PropValue propValue)
	{
		mText.SetKey(key, propValue);
	}
}

}
