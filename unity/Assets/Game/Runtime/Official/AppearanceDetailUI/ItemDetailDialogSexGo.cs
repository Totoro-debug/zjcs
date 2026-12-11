// Fixed official source current source; original appearance detail controller.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.AppearanceDetailUI
{
public class ItemDetailDialogSexGo : MonoBehaviour
{
    private IAppearanceItemDetailServices services;
    private IAppearanceItemDetailServices Services => services
        ?? throw new InvalidOperationException("Bind the original appearance detail services.");
    public void Bind(IAppearanceItemDetailServices value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance detail.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[Serializable]
	public class SexData
	{
		public Sex Sex;

		public GameObject SexGo;

		public WorldStateSwitcher<bool> ConflictStateSwitcher;
	}

	[SerializeField]
	private List<SexData> mSexDatas;


	public void Init(int itemId)
	{
		AppendAppearanceInfo appendAppearanceInfo = Services.GetAppearanceInfo(itemId);
		foreach (SexData mSexData in mSexDatas)
		{
			bool flag = appendAppearanceInfo.IsUseSpine && !appendAppearanceInfo.SkinDict.ContainsKey(mSexData.Sex);
			Services.SetUIGray(mSexData.SexGo, flag);
			mSexData.ConflictStateSwitcher.SetState(flag);
		}
	}
}
}
