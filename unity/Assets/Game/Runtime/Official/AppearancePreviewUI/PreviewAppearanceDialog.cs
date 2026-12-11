// Fixed official source current source; generic appearance preview.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;
using PlayerAnimationAppearance = Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using Profession = Zjcs.Official.ProfessionUI.Profession;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using Object = UnityEngine.Object;
namespace Zjcs.Official.AppearancePreviewUI
{
public class PreviewAppearanceDialog : UIBase
{
    private IAppearancePreviewIcons services;
    private IAppearancePreviewIcons Services => services ?? throw new InvalidOperationException("Bind the original preview services.");
    public void Bind(IAppearancePreviewIcons value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance preview.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum PreviewType
	{
		HonorItem,
		Appearance
	}

	[SerializeField]
	private PreviewAppearance mPreviewAppearance;

	[SerializeField]
	private HonorTitleItemProvider mHonorTitleItemProvider;

	[SerializeField]
	private Transform mPreviewItemIconSlot;

	[SerializeField]
	private Button mChangeAnimBtn;

	[SerializeField]
	private WorldStateSwitcher<PreviewType> mPreviewStateSwitcher;

	private int mPreviewItemId;

	private PreviewType mPreviewType;

	private ItemIcon mItemIcon;


	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		InitContent();
	}

	protected override void OnDisableAndInited()
	{
		if (services != null && (Object)(object)mItemIcon != (Object)null)
		{
			services.RecycleIcon(mItemIcon);
		}
		mHonorTitleItemProvider.ClearTitleItem();
		base.OnDisableAndInited();
	}

	public void Init(int itemId, PreviewType previewType)
	{
		InitWrapper(() =>
		{
			mPreviewItemId = itemId;
			mPreviewType = previewType;
		});
	}

	private void InitContent()
	{
		mPreviewStateSwitcher.SetState(mPreviewType);
		mPreviewAppearance.Init(mPreviewItemId);
		if (mPreviewType == PreviewType.HonorItem)
		{
			ShowHonorItem();
		}
		if (mPreviewType == PreviewType.Appearance)
		{
			ShowAppearanceItem();
		}
	}

	private void ShowHonorItem()
	{
		mHonorTitleItemProvider.Init(mPreviewItemId);
	}

	private void ShowAppearanceItem()
	{
		mHonorTitleItemProvider.ClearTitleItem();
		mItemIcon = services.GetIcon(mPreviewItemId, mPreviewItemIconSlot);
		mItemIcon.SetClickPopupInfoDialog();
	}
}
}
