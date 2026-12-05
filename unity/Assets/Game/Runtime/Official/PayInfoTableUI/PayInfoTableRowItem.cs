// Fixed-source original table controller; presentation/resource boundaries are explicit.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.PayInfoTableUI
{
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class PayInfoTableRowItem : MonoBehaviour
{
	[SerializeField]
	private WorldMultiLanguageText[] mTexts;

	[SerializeField]
	private Image mBg;

	public void Init(IEnumerable<ProfessionRuleTextKeyArg> texts, Color bgColor)
	{

		int num = 0;
		foreach (ProfessionRuleTextKeyArg text in texts)
		{
			mTexts[num++].SetKey(text.Key, text.Args);
		}
		if ((Object)(object)mBg != (Object)null)
		{
			((Graphic)mBg).color = bgColor;
		}
	}
}

}
