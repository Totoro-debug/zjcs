namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using SkillInfo=Zjcs.Official.ItemDetailUI.SkillDetailWidgetInfo;
using UnityEngine;

public class SkillDetailDialogSkillTagGridLayout : UIBase
{
    public ISkillDetailWidgetBindings WidgetBindings {get;set;}
    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");

	[SerializeField]
	private SkillTagGo mSkillTagGo;

	private int mSkillId;

	private SkillInfo mSkillInfo;

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mSkillTagGo.Init(mSkillId);
	}

	public void Init(int skillId)
	{
		InitWrapper(() =>
		{
			mSkillId = skillId;
			mSkillInfo = Bindings.Skill(mSkillId);
			((Component)this).gameObject.SetActive(mSkillInfo.Tags.Count != 0);
		});
	}
}

}
