using System.Collections.Generic;
using Zjcs.Official.PartnersUI;
using PlayerAnimationAppearance = Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using Zjcs.Official.ProfessionUI;
using UnityEngine;

namespace Zjcs.Official.PayRebatePageUI
{
public class FirstPayPreviewAppearance : UIBase
{
	private IFirstPayPreviewServices services;
	private IFirstPayPreviewServices Services => services ?? throw new System.InvalidOperationException("Bind the original first-pay preview player before initializing it.");
	public void Bind(IFirstPayPreviewServices value)
	{
		if (isActiveAndEnabled) throw new System.InvalidOperationException("Bind the inactive first-pay preview before activation.");
		services = value ?? throw new System.ArgumentNullException(nameof(value));
	}

	[SerializeField]
	private PlayerAnimationAppearance mPreviewAppearance;

	[SerializeField]
	private SkeletonGraphicAnimSequence mSkeletonGraphicAnimSequence;

	[SerializeField]
	private MonoDictionary<Profession, List<AppearanceAnimData>> mAnimConfig;

	private Profession mProfession;

	private int mAppendWeaponId;

	private AppearanceData mAppearanceData;

	public void Init(int appendWeaponId, Profession profession)
	{
		InitWrapper(() =>
		{
			mAppendWeaponId = appendWeaponId;
			mProfession = profession;
		});
	}

	public void ResetProfession(Profession profession)
	{
		if (profession != mProfession)
		{
			mProfession = profession;
			InitAppearanceData(Services.AppearanceData);
			RefreshAppearance();
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		IFirstPayPreviewServices mainPlayer = Services;
		mainPlayer.AppearanceSkinChanged += OnAppearanceSkinChange;
		mainPlayer.AppendAppearanceChanged += OnAppendAppearanceChange;
		InitAppearanceData(Services.AppearanceData);
		RefreshAppearance();
	}

	protected override void OnDisableAndInited()
	{
		base.OnDisableAndInited();
		IFirstPayPreviewServices mainPlayer = Services;
		if (mainPlayer != null)
		{
			mainPlayer.AppearanceSkinChanged -= OnAppearanceSkinChange;
			mainPlayer.AppendAppearanceChanged -= OnAppendAppearanceChange;
		}
	}

	private void InitAppearanceData(AppearanceData playerAppearance)
	{
		AppearanceData appearanceData = new AppearanceData
		{
			SkinMap = new Dictionary<SkinType, SkinData>(playerAppearance.SkinMap),
			DyeMap = new Dictionary<DyeType, SkinDyeData>(playerAppearance.DyeMap),
			AppendAppearanceDict = new Dictionary<SkinType, int>(playerAppearance.AppendAppearanceDict),
			EquipSkinDict = new Dictionary<EquipPos, int>(playerAppearance.EquipSkinDict),
			ModifyTimeStamp = playerAppearance.ModifyTimeStamp
		};
		appearanceData.SkinMap.Remove(SkinType.sWeapon);
		appearanceData.AppendAppearanceDict.Remove(SkinType.sWeapon);
		appearanceData.EquipSkinDict.Remove(EquipPos.SecondWeapon);
		appearanceData.AppendAppearanceDict[SkinType.pWeapon] = mAppendWeaponId;
		mAppearanceData = appearanceData;
	}

	private void RefreshAppearance()
	{
		mPreviewAppearance.RefreshAppearance(Services.PlayerId, Services.Sex, (int)mProfession, mAppearanceData);
		Profession professionsSerial = (Profession)Services.GetProfessionsSerial((int)mProfession);
		if (mAnimConfig.TryGetValue(professionsSerial, out var value))
		{
			mSkeletonGraphicAnimSequence.PlaySequence(value);
		}
	}

	private void OnAppearanceSkinChange(AppearanceData data)
	{
		InitAppearanceData(data);
		RefreshAppearance();
	}

	private void OnAppendAppearanceChange(SkinType skinType, PayRebateAppearanceUpdateType updateType, int itemId)
	{
		if (skinType != SkinType.pWeapon && skinType != SkinType.sWeapon)
		{
			mAppearanceData.ModifyTimeStamp = Services.GetTick();
			if (updateType == PayRebateAppearanceUpdateType.Wear)
			{
				mAppearanceData.AppendAppearanceDict[skinType] = itemId;
			}
			else
			{
				mAppearanceData.AppendAppearanceDict.Remove(skinType);
			}
			RefreshAppearance();
		}
	}
}
}
