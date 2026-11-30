namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using SkillInfo=Zjcs.Official.ItemDetailUI.SkillDetailWidgetInfo;
using UnityEngine;

public class SkillTagGo : UIBase
{
    public ISkillDetailWidgetBindings WidgetBindings {get;set;}
    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");

	public SkillTagItem SkillTagItem;

	public Transform SkillTagSlot;

	private int mSkillId;

	private SkillInfo mSkillInfo;

	public void Init(int skillId)
	{
		InitWrapper(() =>
		{
			mSkillId = skillId;
			mSkillInfo = Bindings.Skill(mSkillId);
			if (mSkillInfo == null)
			{
				Debug.LogWarning("SkillDetailDialog Get skill info failed! SkillItemId:"+mSkillId);
			}
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Bindings.DestroyActiveChildren(SkillTagSlot);
		foreach (ESkillTag tag in mSkillInfo.Tags)
		{
			Bindings.InstantiateTag(((Component)SkillTagItem).gameObject, SkillTagSlot).Init(tag);
		}
	}
}

}
