namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using IGameObjectPoolItem=Zjcs.Official.ProfessionUI.IGameObjectPoolItem;
using UnityEngine;
using UnityEngine.UI;

public class SkillDetailDialogRangeUIItem : UIBase, IGameObjectPoolItem
{
	[SerializeField]
	private Image mBgImage;

	[SerializeField]
	private Image mImage;

	private Color mBgColor;

	private Color mColor;

	public void Init(Color bgColor, Color color)
	{
		//IL_000e: Unknown result type (might be due to invalid IL or missing references)
		//IL_000f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0015: Unknown result type (might be due to invalid IL or missing references)
		//IL_0016: Unknown result type (might be due to invalid IL or missing references)
		InitWrapper(() =>
		{
			//IL_0007: Unknown result type (might be due to invalid IL or missing references)
			//IL_000c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0018: Unknown result type (might be due to invalid IL or missing references)
			//IL_001d: Unknown result type (might be due to invalid IL or missing references)
			mBgColor = bgColor;
			mColor = color;
		});
	}

	protected override void OnEnableAndInited()
	{
		//IL_000d: Unknown result type (might be due to invalid IL or missing references)
		//IL_001e: Unknown result type (might be due to invalid IL or missing references)
		base.OnEnableAndInited();
		((Graphic)mBgImage).color = mBgColor;
		((Graphic)mImage).color = mColor;
	}

	protected override void OnDisableAndInited()
	{
		base.OnDisableAndInited();
	}

	public void OnGameObjectPoolReset()
	{
	}

	public void OnGameObjectPoolClear()
	{
	}
}

}
