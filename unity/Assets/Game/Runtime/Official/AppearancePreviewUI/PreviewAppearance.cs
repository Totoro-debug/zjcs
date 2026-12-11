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
public class PreviewAppearance : UIBase
{
    private IAppearancePreviewServices services;
    private IAppearancePreviewServices Services => services ?? throw new InvalidOperationException("Bind the original preview services.");
    public void Bind(IAppearancePreviewServices value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance preview.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum PreviewType
	{
		Skin,
		Weapon
	}

	[SerializeField]
	protected PlayerAnimationAppearance mPreviewAppearance;

	[SerializeField]
	protected SkeletonGraphicAnimSequence mAnimSequence;

	[SerializeField]
	protected Component mSkeletonGraphic;

	[SerializeField]
	private Button mChangeAnimBtn;

	[SerializeField]
	private PreviewAnimConfigItem mAnimConfigItem;

	private IAppearancePreviewPlayer mPlayer;

	protected int mCurAnimIndex = -1;

	private int mPreviewItemId;

	protected AppearanceData mAppearanceData;

	protected List<AppearanceAnimData> mPlayAnimDatas = new List<AppearanceAnimData>();

	protected Profession _Profession;

	protected virtual Profession mCurProfession
	{
		get
		{
			if (_Profession == Profession.None)
			{
				_Profession = mPlayer.GetSafeProfession();
			}
			return _Profession;
		}
	}

	public void Init(int previewItemIds)
	{
		InitWrapper(() =>
		{
			mPreviewItemId = previewItemIds;
		});
	}

	protected override void OnEnableAndInited()
	{


		base.OnEnableAndInited();
		mPlayer = Services.Player;
		ResetAnimIndex();
		mChangeAnimBtn.onClick.AddListener(OnChangeAnim);
		InitAppearanceData(Services.Player.AppearanceData);
		RefreshAppearance();
	}

	protected override void OnDisableAndInited()
	{


		mChangeAnimBtn.onClick.RemoveListener(OnChangeAnim);
		base.OnDisableAndInited();
	}

	private void OnChangeAnim()
	{
		PlayAnim(isNext: true);
	}

	private void ResetAnimIndex()
	{
		mCurAnimIndex = -1;
	}

	private AppearanceData GetInitAppearanceData(Sex sex, Profession profession)
	{
		if (!Services.Professions.Get(profession).DefaultSkins.TryGetValue(sex, out var value))
		{

        Debug.LogError("proBaseInfo.DefaultSkins is not exit ");
			return null;
		}
		AppearanceData appearanceData = new AppearanceData();
		List<EquipPos> equipPosByProfession = Services.GetEquipPosByProfession(profession);
		foreach (SkinType professionSkinType in Services.ProfessionSkinTypeList)
		{
			if (value.TryGetValue(professionSkinType, out var _) && equipPosByProfession.Contains(professionSkinType.ToEquipPos()))
			{
				SkinData skinData = new SkinData();
				skinData.Type = professionSkinType;
				appearanceData.SkinMap.Add(professionSkinType, skinData);
			}
		}
		return appearanceData;
	}

	protected virtual void InitAppearanceData(AppearanceData playerAppearance)
	{

		if (mPreviewItemId <= 0)
		{

        Debug.LogError("." + " 预览幻装为空！");
			return;
		}
		_Profession = GetProfessionByViewId();
		AppearanceData deepCopyAppearanceData = Services.CloneAppearance();
		IAppearancePreviewProfessions professionBaseInfoParser = Services.Professions;
		Profession professionsSerial = professionBaseInfoParser.GetProfessionsSerial(mPlayer.GetSafeProfession());
		Profession professionsSerial2 = professionBaseInfoParser.GetProfessionsSerial(mCurProfession);
		ProfessionAppearanceBaseInfo professionBaseInfo = professionBaseInfoParser.Get(mCurProfession);
		if (professionsSerial != professionsSerial2)
		{
			if (!professionBaseInfo.DefaultSkins.TryGetValue(mPlayer.Sex, out var value))
			{

        Debug.LogError("." + " 缺少默认皮肤. profession:" + " sex:");
				return;
			}
			deepCopyAppearanceData.AppendAppearanceDict.Remove(SkinType.pWeapon);
			deepCopyAppearanceData.AppendAppearanceWearTimeDict?.Remove(SkinType.pWeapon);
			deepCopyAppearanceData.SkinMap.Remove(SkinType.pWeapon);
			deepCopyAppearanceData.EquipSkinDict.Remove(EquipPos.Weapon);
			if (value.TryGetValue(SkinType.pWeapon, out var value2))
			{
				deepCopyAppearanceData.SkinMap[SkinType.pWeapon] = new SkinData
				{
					Type = SkinType.pWeapon,
					SkinId = value2
				};
				deepCopyAppearanceData.EquipSkinDict[EquipPos.Weapon] = value2;
			}
			deepCopyAppearanceData.AppendAppearanceDict.Remove(SkinType.sWeapon);
			deepCopyAppearanceData.AppendAppearanceWearTimeDict?.Remove(SkinType.sWeapon);
			deepCopyAppearanceData.SkinMap.Remove(SkinType.sWeapon);
			deepCopyAppearanceData.EquipSkinDict.Remove(EquipPos.SecondWeapon);
			if (value.TryGetValue(SkinType.sWeapon, out var value3))
			{
				deepCopyAppearanceData.SkinMap[SkinType.sWeapon] = new SkinData
				{
					Type = SkinType.sWeapon,
					SkinId = value3
				};
				deepCopyAppearanceData.EquipSkinDict[EquipPos.SecondWeapon] = value3;
			}
		}
		Func<int, ItemInfo> itemInfoParser = Services.GetItemInfo;
		ProfessionAppendAppearanceInfoParser appendAppearanceInfoParser = Services.Tables.AppendAppearanceInfoParser;
		SpineSkinInfoParser spineSkinInfoParser = Services.Tables.SpineSkinInfoParser;
		if (appendAppearanceInfoParser.TryGetSkinId(mPreviewItemId, mPlayer.Sex, out var skinId))
		{
			SpineSkinInfo spineSkinInfo = spineSkinInfoParser.Get(skinId);
			if (spineSkinInfo == null)
			{

        Debug.LogError("." + " SpineSkinInfoParser对应皮肤配置不存在！previewSkinId = ");
				return;
			}
			HashSet<SkinType> hashSet = new HashSet<SkinType>();
			foreach (int value6 in deepCopyAppearanceData.AppendAppearanceDict.Values)
			{
				if (!appendAppearanceInfoParser.TryGetSkinId(value6, mPlayer.Sex, out var skinId2))
				{

        Debug.LogError("." + " AppendAppearanceInfoParser对应皮肤配置不存在！appearanceId = " + ", sex = ");
					continue;
				}
				SpineSkinInfo spineSkinInfo2 = spineSkinInfoParser.Get(skinId2);
				if (spineSkinInfo2 == null)
				{

        Debug.LogError("." + " SpineSkinInfoParser对应皮肤配置不存在！wearSkinId = ");
				}
				else
				{
					if (!Services.IsFilterSkinInfo(spineSkinInfo2, spineSkinInfo))
					{
						continue;
					}
					hashSet.Add(spineSkinInfo2.SkinType);
					if (spineSkinInfo2.BindingIdList == null || spineSkinInfo2.BindingIdList.Count <= 0)
					{
						continue;
					}
					foreach (int bindingId in spineSkinInfo2.BindingIdList)
					{
						SpineSkinInfo spineSkinInfo3 = spineSkinInfoParser.Get(bindingId);
						if (spineSkinInfo3 == null)
						{

        Debug.LogError("." + " SpineSkinInfoParser对应皮肤配置不存在！bindingSkinId = ");
						}
						else
						{
							hashSet.Add(spineSkinInfo3.SkinType);
						}
					}
				}
			}
			foreach (SkinType item in hashSet)
			{
				deepCopyAppearanceData.AppendAppearanceDict.Remove(item);
			}
		}
		ItemInfo itemInfo = itemInfoParser(mPreviewItemId);
		if (itemInfo == null)
		{

        Debug.LogError("." + " ItemInfoParser对应道具配置不存在！itemId = ");
			mAppearanceData = deepCopyAppearanceData;
			return;
		}
		if (Services.IsHonorItemType(itemInfo.ItemType))
		{
			mAppearanceData = deepCopyAppearanceData;
			return;
		}
		if (!appendAppearanceInfoParser.TryGetSkinId(itemInfo.ClassId, mPlayer.Sex, out var skinId3))
		{
			mAppearanceData = deepCopyAppearanceData;
			return;
		}
		SkinType skinType = Services.ToSkinType(itemInfo.ItemType);
		if (!Services.Tables.CharacterSkinInfoParser.GetSkinInfo(mPlayer.Sex, mCurProfession).ContainsSkin(skinType, skinId3))
		{
			mAppearanceData = deepCopyAppearanceData;
			return;
		}
		deepCopyAppearanceData.AppendAppearanceDict.Remove(skinType);
		deepCopyAppearanceData.AppendAppearanceDict[skinType] = mPreviewItemId;
		if (skinType == SkinType.sWeapon || skinType == SkinType.pWeapon)
		{
			if (!deepCopyAppearanceData.SkinMap.TryGetValue(skinType, out var value4))
			{
				value4 = new SkinData();
				value4.Type = skinType;
				deepCopyAppearanceData.SkinMap.Add(skinType, value4);
			}
			value4.SkinId = skinId3;
			deepCopyAppearanceData.EquipSkinDict.Remove(skinType.ToEquipPos());
			deepCopyAppearanceData.EquipSkinDict[skinType.ToEquipPos()] = skinId3;
		}
		if (skinType != SkinType.body)
		{
			deepCopyAppearanceData.AppendAppearanceDict.TryGetValue(SkinType.body, out var value5);
			deepCopyAppearanceData.AppendAppearanceDict[SkinType.body] = GetAppearanceWithProfession(mCurProfession, value5);
		}
		mAppearanceData = deepCopyAppearanceData;
	}

	private Profession GetProfessionByViewId()
	{
		ItemInfo itemInfo = Services.GetItemInfo(mPreviewItemId);
		if (itemInfo == null)
		{
			return Profession.None;
		}
		if (Services.IsHonorItemType(itemInfo.ItemType))
		{
			return mPlayer.Profession;
		}
		Services.Tables.AppendAppearanceInfoParser.TryGetSkinId(itemInfo.ClassId, mPlayer.Sex, out var skinId);
		SkinType skinType = Services.ToSkinType(itemInfo.ItemType);
		if (mPlayer.Profession != Profession.None && CheckProfessionCanWear(skinId, skinType, mPlayer.Profession))
		{
			return mPlayer.Profession;
		}
		foreach (Profession value in Enum.GetValues(typeof(Profession)))
		{
			if (value != Profession.None && CheckProfessionCanWear(skinId, skinType, value))
			{
				return value;
			}
		}
		return Profession.None;
	}

	private bool CheckProfessionCanWear(int skinId, SkinType skinType, Profession profession)
	{
		return Services.Tables.CharacterSkinInfoParser.GetSkinInfo(mPlayer.Sex, profession)?.ContainsSkin(skinType, skinId) ?? false;
	}

	protected virtual void RefreshAppearance()
	{
		mPreviewAppearance.RefreshAppearance(Services.Player.Id, Services.Player.Sex, (int)mCurProfession, mAppearanceData);
		PlayAnim(isNext: false);
	}

	public virtual void PlayAnim(bool isNext)
	{
		bool flag = mCurAnimIndex == -1;
		if (isNext)
		{
			mCurAnimIndex++;
		}
		PreviewType previewType = GetPreviewType();
		Profession professionsSerial = Services.Professions.GetProfessionsSerial(mCurProfession);
		if (previewType == PreviewType.Skin)
		{
			if (mAnimConfigItem.GetSkinAnimConfigs().TryGetValue(mPlayer.Sex, out var value) && (mCurAnimIndex < 0 || mCurAnimIndex > value.Count - 1))
			{
				mCurAnimIndex = 0;
			}
			((Behaviour)mAnimSequence).enabled = false;
			Services.PlayAnimation(mSkeletonGraphic, value[mCurAnimIndex], loop: true);
			return;
		}
		mPlayAnimDatas.Clear();
		List<PreviewAnimData> weaponAnimConfigs = mAnimConfigItem.GetWeaponAnimConfigs();
		if (mCurAnimIndex < 0 || mCurAnimIndex > weaponAnimConfigs.Count - 1)
		{
			mCurAnimIndex = 0;
		}
		List<string> animNames = weaponAnimConfigs[mCurAnimIndex].AnimNames;
		List<AppearanceAnimData> animDatas = weaponAnimConfigs[mCurAnimIndex].AnimDatas;
		for (int i = 0; i < animNames.Count; i++)
		{
			if ((!flag && isNext) || i != 0)
			{
				AppearanceAnimData item = animDatas[i];
				item.AnimName = string.Format(mAnimConfigItem.AnimPathKey, Services.GetProfessionIdStr(professionsSerial), animNames[i]);
				mPlayAnimDatas.Add(item);
			}
		}
		((Behaviour)mAnimSequence).enabled = true;
		mAnimSequence.PlaySequence(mPlayAnimDatas);
	}

	protected virtual PreviewType GetPreviewType()
	{
		ItemType itemType = Services.GetItemInfo(mPreviewItemId).ItemType;
		if (itemType == ItemType.MainWeaponAppearance || itemType == ItemType.SecondWeaponAppearance)
		{
			return PreviewType.Weapon;
		}
		return PreviewType.Skin;
	}

	private bool CanUseAppearance()
	{
		AppendAppearanceInfo appendAppearanceInfo = Services.GetAppearanceInfo(mPreviewItemId);
		if (appendAppearanceInfo == null)
		{
			return false;
		}
		if (appendAppearanceInfo.IsUseSpine && (appendAppearanceInfo.SkinDict == null || !appendAppearanceInfo.SkinDict.ContainsKey(mPlayer.Sex)))
		{
			return false;
		}
		return true;
	}

	protected int GetAppearanceWithProfession(Profession profession, int curClotheId)
	{
		IAppearancePreviewProfessions professionBaseInfoParser = Services.Professions;
		if (!professionBaseInfoParser.BodyClotheIsProfessionAppearance(curClotheId))
		{
			return curClotheId;
		}
		bool flag = false;
		foreach (Profession item in professionBaseInfoParser.GetProfessionsByRank(1))
		{
			if (professionBaseInfoParser.TryGetAppendAppearanceRewardItemId(item, mPlayer.Sex, SkinType.body, out var result) && curClotheId == result)
			{
				flag = true;
				break;
			}
		}
		if (flag)
		{
			profession = professionBaseInfoParser.GetProfessionsSerial(profession);
		}
		if (professionBaseInfoParser.TryGetAppendAppearanceRewardItemId(profession, mPlayer.Sex, SkinType.body, out var result2))
		{
			return result2;
		}
		return curClotheId;
	}
}
}
