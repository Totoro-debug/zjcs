namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class SkillTagItem : UIBase
{
    public ISkillDetailWidgetBindings WidgetBindings {get;set;}
    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");

	[Serializable]
	public class SkillTagCfg
	{
		public List<ESkillTag> Tags;

		public Color BgColor;

		public Color TextColor;
	}

	public Image Bg;

	public MultiLanguageText Text;

	public List<SkillTagCfg> TagCfgs;

	private ESkillTag mSkillTag;

	private SkillTagCfg mCfg;

	public void Init(ESkillTag skillTag)
	{
		InitWrapper(() =>
		{
			mSkillTag = skillTag;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mCfg = TagCfgs.Find((SkillTagCfg item) => item.Tags.Contains(mSkillTag));
		if (mCfg == null)
		{
			Debug.LogError("[SkillTagItem] There is no corresponding skill label configured. SkillTag:"+mSkillTag);
		}
		else
		{
			RefreshText(mCfg);
			RefreshBg(mCfg);
		}
	}

	private void RefreshBg(SkillTagCfg cfg)
	{
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		((Graphic)Bg).color = cfg.BgColor;
	}

	private void RefreshText(SkillTagCfg cfg)
	{
		//IL_001f: Unknown result type (might be due to invalid IL or missing references)
		string skillTagKey = Bindings.SkillTagKey(mSkillTag);
		Text.SetKey(skillTagKey);
		Text.Color = cfg.TextColor;
	}
}

}
