namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using Profession=System.Int32;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class ItemDetailDialogProfessionIcon : UIBase
{
    public ISkillDetailWidgetBindings WidgetBindings {get;set;}
    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");

	[Serializable]
	public class ProfessionIconCfg
	{
		public Profession Profession;

		public GameObject Obj;

		public Image Icon;
	}

	public List<ProfessionIconCfg> ProfessionIconCfgs;

	private Profession mProfession;

	private DisposableBag mDisposableBag;


	public void Init(Profession profession)
	{
		InitWrapper(() =>
		{
			mProfession = profession;
		});
	}

	protected override void OnEnableAndInited()
	{
		//IL_000c: Unknown result type (might be due to invalid IL or missing references)
		base.OnEnableAndInited();
		mDisposableBag = default;
		foreach (ProfessionIconCfg professionIconCfg in ProfessionIconCfgs)
		{
			if (mProfession != professionIconCfg.Profession && !Bindings.IsPreProfession(mProfession, professionIconCfg.Profession))
			{
				professionIconCfg.Obj.SetActive(false);
				continue;
			}
			professionIconCfg.Obj.SetActive(true);
			professionIconCfg.Icon.sprite = Disposable.AddTo<IProfessionAssetOperation<Sprite>>(Bindings.LoadSprite(Bindings.FirstProfessionIconPath(mProfession)), ref mDisposableBag).Result;
		}
	}

	protected override void OnDisableAndInited()
	{
		mDisposableBag.Dispose();
		base.OnDisableAndInited();
	}
}

}
